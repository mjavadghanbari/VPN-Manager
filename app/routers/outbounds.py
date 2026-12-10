"""
Outbounds Router

مدیریت Outbound Routes - مسیریابی خروجی و تست اتصال
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field, validator, IPvAnyAddress
from typing import Optional, List
from datetime import datetime
import logging
import json

from app.config import settings
from app.db import get_db
from app.models import Outbound
from app.routers.auth import get_current_user
from app.services.routing import RoutingService

logger = logging.getLogger(__name__)

router = APIRouter()


# ============================================================================
# Pydantic Models
# ============================================================================

class OutboundCreate(BaseModel):
    """مدل ایجاد Outbound جدید"""
    name: str = Field(..., min_length=3, max_length=64)
    gateway: str = Field(..., regex=r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$')
    interface: str = Field(..., min_length=2, max_length=16)
    priority: int = Field(100, ge=1, le=1000)
    enabled: bool = True
    
    @validator('gateway')
    def validate_gateway(cls, v):
        """اعتبارسنجی IP gateway"""
        parts = v.split('.')
        for part in parts:
            num = int(part)
            if num < 0 or num > 255:
                raise ValueError('IP نامعتبر است')
        return v


class OutboundUpdate(BaseModel):
    """مدل به‌روزرسانی Outbound"""
    name: Optional[str] = Field(None, min_length=3, max_length=64)
    gateway: Optional[str] = Field(None, regex=r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$')
    interface: Optional[str] = Field(None, min_length=2, max_length=16)
    priority: Optional[int] = Field(None, ge=1, le=1000)
    enabled: Optional[bool] = None


class OutboundResponse(BaseModel):
    """مدل پاسخ Outbound"""
    id: int
    name: str
    gateway: str
    interface: str
    priority: int
    enabled: bool
    created_at: str
    
    class Config:
        from_attributes = True


class OutboundDetailResponse(OutboundResponse):
    """مدل پاسخ جزئیات کامل Outbound"""
    users_count: int
    status: str  # online, offline, checking
    last_check: Optional[str]


class ConnectivityTest(BaseModel):
    """نتیجه تست اتصال"""
    success: bool
    latency_ms: Optional[float]
    error: Optional[str]


# ============================================================================
# API Endpoints
# ============================================================================

@router.get("", response_model=dict)
async def list_outbounds(
    current_user: str = Depends(get_current_user)
):
    """
    دریافت لیست Outbound ها
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM outbounds ORDER BY priority ASC, created_at DESC")
        rows = cursor.fetchall()
        
        outbounds = []
        for row in rows:
            outbound = Outbound.from_db_row(row)
            
            # Count users
            users_count = cursor.execute(
                "SELECT COUNT(*) FROM users WHERE outbound_id = ?",
                (outbound.id,)
            ).fetchone()[0]
            
            outbounds.append({
                "id": outbound.id,
                "name": outbound.name,
                "gateway": outbound.gateway,
                "interface": outbound.interface,
                "priority": outbound.priority,
                "enabled": outbound.enabled,
                "users_count": users_count,
                "created_at": outbound.created_at.isoformat()
            })
        
        return {
            "outbounds": outbounds,
            "total": len(outbounds)
        }


@router.post("", response_model=OutboundResponse, status_code=status.HTTP_201_CREATED)
async def create_outbound(
    outbound_data: OutboundCreate,
    current_user: str = Depends(get_current_user)
):
    """
    ایجاد Outbound جدید
    
    **نمونه درخواست:**
    ```json
    {
        "name": "Main ISP",
        "gateway": "192.168.1.1",
        "interface": "eth0",
        "priority": 100,
        "enabled": true
    }
    ```
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check name uniqueness
        existing = cursor.execute(
            "SELECT id FROM outbounds WHERE name = ?",
            (outbound_data.name,)
        ).fetchone()
        
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Outbound با نام {outbound_data.name} قبلاً وجود دارد"
            )
        
        try:
            # Setup routing
            routing = RoutingService()
            setup_result = routing.setup_outbound(
                gateway=outbound_data.gateway,
                interface=outbound_data.interface
            )
            
            if not setup_result.get('success'):
                raise Exception(setup_result.get('error', 'خطا در راه‌اندازی مسیر'))
            
            # Insert to database
            cursor.execute("""
                INSERT INTO outbounds (
                    name, gateway, interface, priority, enabled, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                outbound_data.name,
                outbound_data.gateway,
                outbound_data.interface,
                outbound_data.priority,
                outbound_data.enabled,
                datetime.utcnow().isoformat()
            ))
            
            outbound_id = cursor.lastrowid
            conn.commit()
            
            logger.info(f"Created outbound {outbound_data.name} (gateway: {outbound_data.gateway})")
            
            # Get created outbound
            row = cursor.execute(
                "SELECT * FROM outbounds WHERE id = ?",
                (outbound_id,)
            ).fetchone()
            
            outbound = Outbound.from_db_row(row)
            
            return {
                "id": outbound.id,
                "name": outbound.name,
                "gateway": outbound.gateway,
                "interface": outbound.interface,
                "priority": outbound.priority,
                "enabled": outbound.enabled,
                "created_at": outbound.created_at.isoformat()
            }
            
        except HTTPException:
            raise
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to create outbound: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در ایجاد Outbound: {str(e)}"
            )


@router.get("/{outbound_id}", response_model=OutboundDetailResponse)
async def get_outbound(
    outbound_id: int,
    current_user: str = Depends(get_current_user)
):
    """دریافت اطلاعات کامل یک Outbound"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        row = cursor.execute(
            "SELECT * FROM outbounds WHERE id = ?",
            (outbound_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Outbound با شناسه {outbound_id} یافت نشد"
            )
        
        outbound = Outbound.from_db_row(row)
        
        # Count users
        users_count = cursor.execute(
            "SELECT COUNT(*) FROM users WHERE outbound_id = ?",
            (outbound_id,)
        ).fetchone()[0]
        
        return {
            "id": outbound.id,
            "name": outbound.name,
            "gateway": outbound.gateway,
            "interface": outbound.interface,
            "priority": outbound.priority,
            "enabled": outbound.enabled,
            "created_at": outbound.created_at.isoformat(),
            "users_count": users_count,
            "status": "online" if outbound.enabled else "offline",
            "last_check": None
        }


@router.put("/{outbound_id}", response_model=OutboundResponse)
async def update_outbound(
    outbound_id: int,
    outbound_data: OutboundUpdate,
    current_user: str = Depends(get_current_user)
):
    """به‌روزرسانی Outbound"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        row = cursor.execute(
            "SELECT * FROM outbounds WHERE id = ?",
            (outbound_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Outbound با شناسه {outbound_id} یافت نشد"
            )
        
        outbound = Outbound.from_db_row(row)
        
        try:
            updates = []
            params = []
            needs_route_update = False
            
            if outbound_data.name is not None:
                existing = cursor.execute(
                    "SELECT id FROM outbounds WHERE name = ? AND id != ?",
                    (outbound_data.name, outbound_id)
                ).fetchone()
                
                if existing:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Outbound با نام {outbound_data.name} قبلاً وجود دارد"
                    )
                
                updates.append("name = ?")
                params.append(outbound_data.name)
            
            if outbound_data.gateway is not None:
                updates.append("gateway = ?")
                params.append(outbound_data.gateway)
                needs_route_update = True
            
            if outbound_data.interface is not None:
                updates.append("interface = ?")
                params.append(outbound_data.interface)
                needs_route_update = True
            
            if outbound_data.priority is not None:
                updates.append("priority = ?")
                params.append(outbound_data.priority)
            
            if outbound_data.enabled is not None:
                updates.append("enabled = ?")
                params.append(outbound_data.enabled)
                needs_route_update = True
            
            if updates:
                query = f"UPDATE outbounds SET {', '.join(updates)} WHERE id = ?"
                params.append(outbound_id)
                cursor.execute(query, params)
                conn.commit()
                
                # Update routing if needed
                if needs_route_update:
                    routing = RoutingService()
                    
                    # Get all users using this outbound
                    users = cursor.execute(
                        "SELECT id, username FROM users WHERE outbound_id = ?",
                        (outbound_id,)
                    ).fetchall()
                    
                    for user_id, username in users:
                        routing.apply_user_routing(user_id, username, outbound_id)
                    
                    logger.info(f"Updated routing for {len(users)} users")
                
                logger.info(f"Updated outbound {outbound.name} (ID: {outbound_id})")
            
            # Get updated outbound
            updated_row = cursor.execute(
                "SELECT * FROM outbounds WHERE id = ?",
                (outbound_id,)
            ).fetchone()
            
            updated_outbound = Outbound.from_db_row(updated_row)
            
            return {
                "id": updated_outbound.id,
                "name": updated_outbound.name,
                "gateway": updated_outbound.gateway,
                "interface": updated_outbound.interface,
                "priority": updated_outbound.priority,
                "enabled": updated_outbound.enabled,
                "created_at": updated_outbound.created_at.isoformat()
            }
            
        except HTTPException:
            raise
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to update outbound {outbound_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در به‌روزرسانی: {str(e)}"
            )


@router.delete("/{outbound_id}")
async def delete_outbound(
    outbound_id: int,
    force: bool = False,
    current_user: str = Depends(get_current_user)
):
    """حذف Outbound"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        row = cursor.execute(
            "SELECT * FROM outbounds WHERE id = ?",
            (outbound_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Outbound با شناسه {outbound_id} یافت نشد"
            )
        
        outbound = Outbound.from_db_row(row)
        
        users_count = cursor.execute(
            "SELECT COUNT(*) FROM users WHERE outbound_id = ?",
            (outbound_id,)
        ).fetchone()[0]
        
        if users_count > 0 and not force:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"این Outbound دارای {users_count} کاربر است. از force=true استفاده کنید"
            )
        
        try:
            # Remove routing for all users
            routing = RoutingService()
            users = cursor.execute(
                "SELECT id, username FROM users WHERE outbound_id = ?",
                (outbound_id,)
            ).fetchall()
            
            for user_id, username in users:
                routing.remove_user_routing(user_id, username)
            
            # Update users (set outbound_id to NULL)
            cursor.execute(
                "UPDATE users SET outbound_id = NULL WHERE outbound_id = ?",
                (outbound_id,)
            )
            
            # Delete outbound
            cursor.execute("DELETE FROM outbounds WHERE id = ?", (outbound_id,))
            conn.commit()
            
            logger.info(f"Deleted outbound {outbound.name} (ID: {outbound_id})")
            
            return {
                "message": "Outbound با موفقیت حذف شد",
                "deleted_id": outbound_id,
                "name": outbound.name,
                "affected_users": users_count
            }
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to delete outbound {outbound_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در حذف: {str(e)}"
            )


@router.post("/{outbound_id}/test", response_model=dict)
async def test_outbound_connectivity(
    outbound_id: int,
    target: str = "8.8.8.8",
    current_user: str = Depends(get_current_user)
):
    """تست اتصال Outbound"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        row = cursor.execute(
            "SELECT * FROM outbounds WHERE id = ?",
            (outbound_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Outbound با شناسه {outbound_id} یافت نشد"
            )
        
        outbound = Outbound.from_db_row(row)
        
        try:
            routing = RoutingService()
            test_result = routing.test_outbound_connectivity(
                outbound.gateway,
                outbound.interface,
                target
            )
            
            return {
                "outbound_id": outbound_id,
                "name": outbound.name,
                "target": target,
                "success": test_result.get('success', False),
                "latency_ms": test_result.get('latency_ms'),
                "error": test_result.get('error')
            }
            
        except Exception as e:
            logger.error(f"Failed to test outbound {outbound_id}: {e}")
            return {
                "outbound_id": outbound_id,
                "name": outbound.name,
                "target": target,
                "success": False,
                "latency_ms": None,
                "error": str(e)
            }
