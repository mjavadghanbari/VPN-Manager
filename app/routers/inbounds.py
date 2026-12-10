"""
Inbounds Router

مدیریت Inbound Protocols - WireGuard, OpenVPN, L2TP
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
import logging
import json

from app.config import settings
from app.db import get_db
from app.models import Inbound, InboundType
from app.routers.auth import get_current_user
from app.services.wireguard import WireGuardService
from app.services.openvpn import OpenVPNService
from app.services.l2tp import L2TPService

logger = logging.getLogger(__name__)

router = APIRouter()


# ============================================================================
# Pydantic Models
# ============================================================================

class InboundCreate(BaseModel):
    """مدل ایجاد Inbound جدید"""
    name: str = Field(..., min_length=3, max_length=64)
    type: InboundType
    port: int = Field(..., ge=1, le=65535)
    subnet: str = Field(..., regex=r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}/\d{1,2}$')
    config: Optional[dict] = {}
    enabled: bool = True
    
    @validator('subnet')
    def validate_subnet(cls, v):
        """اعتبارسنجی فرمت subnet"""
        parts = v.split('/')
        if len(parts) != 2:
            raise ValueError('فرمت subnet نامعتبر است')
        
        ip_parts = parts[0].split('.')
        if len(ip_parts) != 4:
            raise ValueError('فرمت IP نامعتبر است')
        
        for part in ip_parts:
            num = int(part)
            if num < 0 or num > 255:
                raise ValueError('اعداد IP باید بین 0 تا 255 باشند')
        
        prefix = int(parts[1])
        if prefix < 8 or prefix > 32:
            raise ValueError('Prefix باید بین 8 تا 32 باشد')
        
        return v


class InboundUpdate(BaseModel):
    """مدل به‌روزرسانی Inbound"""
    name: Optional[str] = Field(None, min_length=3, max_length=64)
    port: Optional[int] = Field(None, ge=1, le=65535)
    config: Optional[dict] = None
    enabled: Optional[bool] = None


class InboundResponse(BaseModel):
    """مدل پاسخ Inbound"""
    id: int
    name: str
    type: str
    port: int
    subnet: str
    config: dict
    enabled: bool
    created_at: str
    
    class Config:
        from_attributes = True


class InboundDetailResponse(InboundResponse):
    """مدل پاسخ جزئیات کامل Inbound"""
    users_count: int
    connected_users: int
    status: str  # running, stopped, error


class PeerInfo(BaseModel):
    """اطلاعات یک peer متصل"""
    username: str
    ip_address: str
    connected_since: Optional[str]
    bytes_sent: int
    bytes_received: int
    last_handshake: Optional[str]


# ============================================================================
# Helper Functions
# ============================================================================

def get_vpn_service(inbound_type: InboundType):
    """دریافت سرویس VPN مناسب"""
    if inbound_type == InboundType.WIREGUARD:
        return WireGuardService()
    elif inbound_type == InboundType.OPENVPN:
        return OpenVPNService()
    elif inbound_type == InboundType.L2TP:
        return L2TPService()
    else:
        raise ValueError(f"Unknown inbound type: {inbound_type}")


def get_inbound_status(inbound: Inbound) -> str:
    """بررسی وضعیت یک Inbound"""
    if not inbound.enabled:
        return "disabled"
    
    try:
        vpn_service = get_vpn_service(inbound.type)
        is_running = vpn_service.is_service_running()
        return "running" if is_running else "stopped"
    except Exception as e:
        logger.error(f"Error checking inbound status: {e}")
        return "error"


def count_connected_peers(inbound_id: int) -> int:
    """شمارش peer های متصل"""
    # TODO: پیاده‌سازی واقعی چک اتصال
    return 0


# ============================================================================
# API Endpoints
# ============================================================================

@router.get("", response_model=dict)
async def list_inbounds(
    current_user: str = Depends(get_current_user)
):
    """
    دریافت لیست Inbound ها
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM inbounds ORDER BY created_at DESC")
        rows = cursor.fetchall()
        
        inbounds = []
        for row in rows:
            inbound = Inbound.from_db_row(row)
            
            # Count users
            users_count = cursor.execute(
                "SELECT COUNT(*) FROM users WHERE inbound_id = ?",
                (inbound.id,)
            ).fetchone()[0]
            
            # Get status
            status_str = get_inbound_status(inbound)
            
            inbounds.append({
                "id": inbound.id,
                "name": inbound.name,
                "type": inbound.type.value,
                "port": inbound.port,
                "subnet": inbound.subnet,
                "enabled": inbound.enabled,
                "users_count": users_count,
                "status": status_str,
                "created_at": inbound.created_at.isoformat()
            })
        
        return {
            "inbounds": inbounds,
            "total": len(inbounds)
        }


@router.post("", response_model=InboundResponse, status_code=status.HTTP_201_CREATED)
async def create_inbound(
    inbound_data: InboundCreate,
    current_user: str = Depends(get_current_user)
):
    """
    ایجاد Inbound جدید
    
    **نمونه درخواست WireGuard:**
    ```json
    {
        "name": "WireGuard Main",
        "type": "wireguard",
        "port": 51820,
        "subnet": "10.10.0.0/24",
        "config": {
            "private_key": "auto",
            "mtu": 1420
        },
        "enabled": true
    }
    ```
    
    **نمونه درخواست OpenVPN:**
    ```json
    {
        "name": "OpenVPN TCP",
        "type": "openvpn",
        "port": 1194,
        "subnet": "10.20.0.0/24",
        "config": {
            "protocol": "tcp",
            "cipher": "none"
        },
        "enabled": true
    }
    ```
    
    **نمونه درخواست L2TP:**
    ```json
    {
        "name": "L2TP/IPsec",
        "type": "l2tp",
        "port": 1701,
        "subnet": "10.30.0.0/24",
        "config": {
            "psk": "shared_secret_key"
        },
        "enabled": true
    }
    ```
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check if name exists
        existing = cursor.execute(
            "SELECT id FROM inbounds WHERE name = ?",
            (inbound_data.name,)
        ).fetchone()
        
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Inbound با نام {inbound_data.name} قبلاً وجود دارد"
            )
        
        # Check if port is in use
        port_check = cursor.execute(
            "SELECT id, name FROM inbounds WHERE port = ? AND type = ?",
            (inbound_data.port, inbound_data.type.value)
        ).fetchone()
        
        if port_check:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"پورت {inbound_data.port} توسط {port_check[1]} استفاده می‌شود"
            )
        
        try:
            # Setup VPN service
            vpn_service = get_vpn_service(inbound_data.type)
            
            # Create inbound configuration
            setup_result = vpn_service.setup_inbound(
                port=inbound_data.port,
                subnet=inbound_data.subnet,
                config=inbound_data.config
            )
            
            if not setup_result.get('success'):
                raise Exception(setup_result.get('error', 'Unknown error'))
            
            # Insert to database
            config_json = json.dumps(inbound_data.config) if inbound_data.config else '{}'
            
            cursor.execute("""
                INSERT INTO inbounds (
                    name, type, port, subnet, config, enabled, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                inbound_data.name,
                inbound_data.type.value,
                inbound_data.port,
                inbound_data.subnet,
                config_json,
                inbound_data.enabled,
                datetime.utcnow().isoformat()
            ))
            
            inbound_id = cursor.lastrowid
            conn.commit()
            
            logger.info(f"Created inbound {inbound_data.name} (type: {inbound_data.type.value}, port: {inbound_data.port})")
            
            # Start service if enabled
            if inbound_data.enabled:
                vpn_service.start_service()
            
            # Get created inbound
            row = cursor.execute(
                "SELECT * FROM inbounds WHERE id = ?",
                (inbound_id,)
            ).fetchone()
            
            inbound = Inbound.from_db_row(row)
            
            return {
                "id": inbound.id,
                "name": inbound.name,
                "type": inbound.type.value,
                "port": inbound.port,
                "subnet": inbound.subnet,
                "config": inbound.config,
                "enabled": inbound.enabled,
                "created_at": inbound.created_at.isoformat()
            }
            
        except HTTPException:
            raise
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to create inbound {inbound_data.name}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در ایجاد Inbound: {str(e)}"
            )


@router.get("/{inbound_id}", response_model=InboundDetailResponse)
async def get_inbound(
    inbound_id: int,
    current_user: str = Depends(get_current_user)
):
    """
    دریافت اطلاعات کامل یک Inbound
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        row = cursor.execute(
            "SELECT * FROM inbounds WHERE id = ?",
            (inbound_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Inbound با شناسه {inbound_id} یافت نشد"
            )
        
        inbound = Inbound.from_db_row(row)
        
        # Count users
        users_count = cursor.execute(
            "SELECT COUNT(*) FROM users WHERE inbound_id = ?",
            (inbound_id,)
        ).fetchone()[0]
        
        # Get status
        status_str = get_inbound_status(inbound)
        
        # Count connected
        connected_users = count_connected_peers(inbound_id)
        
        return {
            "id": inbound.id,
            "name": inbound.name,
            "type": inbound.type.value,
            "port": inbound.port,
            "subnet": inbound.subnet,
            "config": inbound.config,
            "enabled": inbound.enabled,
            "created_at": inbound.created_at.isoformat(),
            "users_count": users_count,
            "connected_users": connected_users,
            "status": status_str
        }


@router.put("/{inbound_id}", response_model=InboundResponse)
async def update_inbound(
    inbound_id: int,
    inbound_data: InboundUpdate,
    current_user: str = Depends(get_current_user)
):
    """
    به‌روزرسانی Inbound
    
    **توجه:** تغییر port یا config نیازمند restart سرویس است
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check inbound exists
        row = cursor.execute(
            "SELECT * FROM inbounds WHERE id = ?",
            (inbound_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Inbound با شناسه {inbound_id} یافت نشد"
            )
        
        inbound = Inbound.from_db_row(row)
        
        try:
            # Build update query
            updates = []
            params = []
            needs_restart = False
            
            if inbound_data.name is not None:
                # Check name uniqueness
                existing = cursor.execute(
                    "SELECT id FROM inbounds WHERE name = ? AND id != ?",
                    (inbound_data.name, inbound_id)
                ).fetchone()
                
                if existing:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Inbound با نام {inbound_data.name} قبلاً وجود دارد"
                    )
                
                updates.append("name = ?")
                params.append(inbound_data.name)
            
            if inbound_data.port is not None:
                # Check port uniqueness
                port_check = cursor.execute(
                    "SELECT id FROM inbounds WHERE port = ? AND type = ? AND id != ?",
                    (inbound_data.port, inbound.type.value, inbound_id)
                ).fetchone()
                
                if port_check:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"پورت {inbound_data.port} قبلاً استفاده شده است"
                    )
                
                updates.append("port = ?")
                params.append(inbound_data.port)
                needs_restart = True
            
            if inbound_data.config is not None:
                updates.append("config = ?")
                params.append(json.dumps(inbound_data.config))
                needs_restart = True
            
            if inbound_data.enabled is not None:
                updates.append("enabled = ?")
                params.append(inbound_data.enabled)
                
                # Start/stop service
                vpn_service = get_vpn_service(inbound.type)
                
                if inbound_data.enabled and not inbound.enabled:
                    # Enable
                    vpn_service.start_service()
                    logger.info(f"Started inbound service: {inbound.name}")
                elif not inbound_data.enabled and inbound.enabled:
                    # Disable
                    vpn_service.stop_service()
                    logger.info(f"Stopped inbound service: {inbound.name}")
            
            if updates:
                query = f"UPDATE inbounds SET {', '.join(updates)} WHERE id = ?"
                params.append(inbound_id)
                cursor.execute(query, params)
                conn.commit()
                
                # Restart if needed
                if needs_restart and inbound.enabled:
                    vpn_service = get_vpn_service(inbound.type)
                    vpn_service.restart_service()
                    logger.info(f"Restarted inbound service: {inbound.name}")
                
                logger.info(f"Updated inbound {inbound.name} (ID: {inbound_id})")
            
            # Get updated inbound
            updated_row = cursor.execute(
                "SELECT * FROM inbounds WHERE id = ?",
                (inbound_id,)
            ).fetchone()
            
            updated_inbound = Inbound.from_db_row(updated_row)
            
            return {
                "id": updated_inbound.id,
                "name": updated_inbound.name,
                "type": updated_inbound.type.value,
                "port": updated_inbound.port,
                "subnet": updated_inbound.subnet,
                "config": updated_inbound.config,
                "enabled": updated_inbound.enabled,
                "created_at": updated_inbound.created_at.isoformat()
            }
            
        except HTTPException:
            raise
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to update inbound {inbound_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در به‌روزرسانی Inbound: {str(e)}"
            )


@router.delete("/{inbound_id}")
async def delete_inbound(
    inbound_id: int,
    force: bool = False,
    current_user: str = Depends(get_current_user)
):
    """
    حذف Inbound
    
    **پارامترها:**
    - force: اگر true باشد، حتی با وجود کاربران وابسته حذف می‌شود
    
    **توجه:** حذف Inbound تمام کاربران وابسته را غیرفعال می‌کند
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check inbound exists
        row = cursor.execute(
            "SELECT * FROM inbounds WHERE id = ?",
            (inbound_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Inbound با شناسه {inbound_id} یافت نشد"
            )
        
        inbound = Inbound.from_db_row(row)
        
        # Check for dependent users
        users_count = cursor.execute(
            "SELECT COUNT(*) FROM users WHERE inbound_id = ?",
            (inbound_id,)
        ).fetchone()[0]
        
        if users_count > 0 and not force:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"این Inbound دارای {users_count} کاربر است. برای حذف اجباری از پارامتر force=true استفاده کنید"
            )
        
        try:
            # Stop service
            vpn_service = get_vpn_service(inbound.type)
            vpn_service.stop_service()
            
            # Remove configuration
            vpn_service.remove_inbound()
            
            # Update users (set inbound_id to NULL)
            if users_count > 0:
                cursor.execute(
                    "UPDATE users SET inbound_id = NULL, enabled = 0 WHERE inbound_id = ?",
                    (inbound_id,)
                )
                logger.warning(f"Disabled {users_count} users due to inbound deletion")
            
            # Delete inbound
            cursor.execute("DELETE FROM inbounds WHERE id = ?", (inbound_id,))
            conn.commit()
            
            logger.info(f"Deleted inbound {inbound.name} (ID: {inbound_id})")
            
            return {
                "message": "Inbound با موفقیت حذف شد",
                "deleted_id": inbound_id,
                "name": inbound.name,
                "affected_users": users_count
            }
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to delete inbound {inbound_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در حذف Inbound: {str(e)}"
            )


@router.post("/{inbound_id}/restart")
async def restart_inbound(
    inbound_id: int,
    current_user: str = Depends(get_current_user)
):
    """
    راه‌اندازی مجدد سرویس Inbound
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check inbound exists
        row = cursor.execute(
            "SELECT * FROM inbounds WHERE id = ?",
            (inbound_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Inbound با شناسه {inbound_id} یافت نشد"
            )
        
        inbound = Inbound.from_db_row(row)
        
        if not inbound.enabled:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inbound غیرفعال است. ابتدا آن را فعال کنید"
            )
        
        try:
            vpn_service = get_vpn_service(inbound.type)
            vpn_service.restart_service()
            
            logger.info(f"Restarted inbound {inbound.name} (ID: {inbound_id})")
            
            return {
                "message": "سرویس با موفقیت راه‌اندازی مجدد شد",
                "inbound_id": inbound_id,
                "name": inbound.name
            }
            
        except Exception as e:
            logger.error(f"Failed to restart inbound {inbound_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در راه‌اندازی مجدد: {str(e)}"
            )


@router.get("/{inbound_id}/peers", response_model=dict)
async def get_inbound_peers(
    inbound_id: int,
    current_user: str = Depends(get_current_user)
):
    """
    دریافت لیست peer های متصل به یک Inbound
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check inbound exists
        row = cursor.execute(
            "SELECT * FROM inbounds WHERE id = ?",
            (inbound_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Inbound با شناسه {inbound_id} یافت نشد"
            )
        
        inbound = Inbound.from_db_row(row)
        
        try:
            vpn_service = get_vpn_service(inbound.type)
            peers = vpn_service.get_connected_peers()
            
            return {
                "inbound_id": inbound_id,
                "name": inbound.name,
                "type": inbound.type.value,
                "peers": peers,
                "total_connected": len(peers)
            }
            
        except Exception as e:
            logger.error(f"Failed to get peers for inbound {inbound_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در دریافت اطلاعات peer ها: {str(e)}"
            )
