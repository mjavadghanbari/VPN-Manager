"""
Users Router

مدیریت کاربران VPN - CRUD operations، quota، و اتصالات
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, date
import logging
import subprocess

from app.config import settings
from app.db import get_db
from app.models import VPNUser, InboundType
from app.routers.auth import get_current_user
from app.services.routing import RoutingService
from app.services.accounting import AccountingService
from app.services.wireguard import WireGuardService
from app.services.openvpn import OpenVPNService
from app.services.l2tp import L2TPService

logger = logging.getLogger(__name__)

router = APIRouter()


# ============================================================================
# Pydantic Models
# ============================================================================

class UserCreate(BaseModel):
    """مدل ایجاد کاربر جدید"""
    username: str = Field(..., min_length=3, max_length=32, regex=r'^[a-zA-Z0-9_-]+$')
    password: str = Field(..., min_length=8, max_length=64)
    quota_gb: Optional[int] = Field(50, ge=1, le=10000)
    expire_date: Optional[date] = None
    outbound_id: Optional[int] = None
    inbound_type: Optional[InboundType] = InboundType.WIREGUARD
    max_speed_mbps: Optional[int] = Field(None, ge=1, le=10000)
    enabled: bool = True
    
    @validator('expire_date')
    def validate_expire_date(cls, v):
        if v and v < date.today():
            raise ValueError('تاریخ انقضا نباید در گذشته باشد')
        return v


class UserUpdate(BaseModel):
    """مدل به‌روزرسانی کاربر"""
    password: Optional[str] = Field(None, min_length=8, max_length=64)
    quota_gb: Optional[int] = Field(None, ge=1, le=10000)
    expire_date: Optional[date] = None
    outbound_id: Optional[int] = None
    max_speed_mbps: Optional[int] = Field(None, ge=1, le=10000)
    enabled: Optional[bool] = None


class UserResponse(BaseModel):
    """مدل پاسخ اطلاعات کاربر"""
    id: int
    username: str
    quota_gb: int
    used_gb: float
    expire_date: Optional[str]
    enabled: bool
    outbound_id: Optional[int]
    max_speed_mbps: Optional[int]
    created_at: str
    last_connection: Optional[str]
    
    class Config:
        from_attributes = True


class UserDetailResponse(UserResponse):
    """مدل پاسخ جزئیات کامل کاربر"""
    inbound_type: Optional[str]
    inbound_id: Optional[int]
    traffic_stats: Optional[dict]
    connection_status: str  # connected, disconnected, disabled, expired


class UserCreateResponse(UserResponse):
    """مدل پاسخ ایجاد کاربر (شامل config)"""
    config: Optional[dict]


class ConnectedUser(BaseModel):
    """اطلاعات کاربر متصل"""
    id: int
    username: str
    ip_address: Optional[str]
    protocol: str
    connected_since: Optional[str]
    bytes_sent: int
    bytes_received: int


# ============================================================================
# Helper Functions
# ============================================================================

def get_vpn_service(inbound_type: InboundType):
    """
    دریافت سرویس VPN مناسب بر اساس نوع inbound
    """
    if inbound_type == InboundType.WIREGUARD:
        return WireGuardService()
    elif inbound_type == InboundType.OPENVPN:
        return OpenVPNService()
    elif inbound_type == InboundType.L2TP:
        return L2TPService()
    else:
        raise ValueError(f"Unknown inbound type: {inbound_type}")


def get_user_traffic_stats(user_id: int) -> dict:
    """
    محاسبه آمار ترافیک کاربر
    """
    accounting = AccountingService()
    
    try:
        # آمار امروز، این هفته، این ماه
        today = accounting.get_user_traffic_period(user_id, 'today')
        this_week = accounting.get_user_traffic_period(user_id, 'week')
        this_month = accounting.get_user_traffic_period(user_id, 'month')
        
        return {
            "today_gb": round(today / (1024**3), 2),
            "this_week_gb": round(this_week / (1024**3), 2),
            "this_month_gb": round(this_month / (1024**3), 2)
        }
    except Exception as e:
        logger.error(f"Error getting traffic stats for user {user_id}: {e}")
        return {
            "today_gb": 0,
            "this_week_gb": 0,
            "this_month_gb": 0
        }


def get_connection_status(user: VPNUser) -> str:
    """
    تعیین وضعیت اتصال کاربر
    """
    if not user.enabled:
        return "disabled"
    
    if user.expire_date and user.expire_date < date.today():
        return "expired"
    
    if user.used_gb >= user.quota_gb:
        return "quota_exceeded"
    
    # بررسی اتصال فعال
    # TODO: پیاده‌سازی چک اتصال واقعی
    return "disconnected"


# ============================================================================
# API Endpoints
# ============================================================================

@router.get("", response_model=dict)
async def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    enabled: Optional[bool] = None,
    search: Optional[str] = None,
    current_user: str = Depends(get_current_user)
):
    """
    دریافت لیست کاربران
    
    **پارامترها:**
    - skip: تعداد رکورد برای رد شدن (pagination)
    - limit: حداکثر تعداد رکورد
    - enabled: فیلتر بر اساس فعال/غیرفعال
    - search: جستجو در نام کاربری
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Build query
        query = "SELECT * FROM users WHERE 1=1"
        params = []
        
        if enabled is not None:
            query += " AND enabled = ?"
            params.append(enabled)
        
        if search:
            query += " AND username LIKE ?"
            params.append(f"%{search}%")
        
        # Count total
        count_query = query.replace("SELECT *", "SELECT COUNT(*)")
        total = cursor.execute(count_query, params).fetchone()[0]
        
        # Get paginated results
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, skip])
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        users = []
        for row in rows:
            user = VPNUser.from_db_row(row)
            users.append({
                "id": user.id,
                "username": user.username,
                "quota_gb": user.quota_gb,
                "used_gb": round(user.used_gb, 2),
                "expire_date": user.expire_date.isoformat() if user.expire_date else None,
                "enabled": user.enabled,
                "outbound_id": user.outbound_id,
                "created_at": user.created_at.isoformat(),
                "last_connection": user.last_connection.isoformat() if user.last_connection else None
            })
        
        return {
            "users": users,
            "total": total,
            "skip": skip,
            "limit": limit
        }


@router.post("", response_model=UserCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    user_data: UserCreate,
    current_user: str = Depends(get_current_user)
):
    """
    ایجاد کاربر VPN جدید
    
    **نمونه درخواست:**
    ```json
    {
        "username": "john",
        "password": "secure123",
        "quota_gb": 100,
        "expire_date": "2027-12-31",
        "inbound_type": "wireguard",
        "outbound_id": 1,
        "enabled": true
    }
    ```
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check if username exists
        existing = cursor.execute(
            "SELECT id FROM users WHERE username = ?",
            (user_data.username,)
        ).fetchone()
        
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"کاربر با نام {user_data.username} قبلاً وجود دارد"
            )
        
        # Validate outbound exists if provided
        if user_data.outbound_id:
            outbound = cursor.execute(
                "SELECT id FROM outbounds WHERE id = ? AND enabled = 1",
                (user_data.outbound_id,)
            ).fetchone()
            
            if not outbound:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Outbound با شناسه {user_data.outbound_id} یافت نشد"
                )
        
        try:
            # Create user in database
            cursor.execute("""
                INSERT INTO users (
                    username, quota_gb, used_gb, expire_date,
                    outbound_id, max_speed_mbps, enabled, created_at
                ) VALUES (?, ?, 0, ?, ?, ?, ?, ?)
            """, (
                user_data.username,
                user_data.quota_gb,
                user_data.expire_date.isoformat() if user_data.expire_date else None,
                user_data.outbound_id,
                user_data.max_speed_mbps,
                user_data.enabled,
                datetime.utcnow().isoformat()
            ))
            
            user_id = cursor.lastrowid
            conn.commit()
            
            logger.info(f"Created user {user_data.username} with ID {user_id}")
            
            # Setup VPN service
            vpn_service = get_vpn_service(user_data.inbound_type)
            config = vpn_service.add_user(user_data.username, user_data.password)
            
            # Get inbound_id
            inbound_id = vpn_service.get_inbound_id(user_data.username)
            if inbound_id:
                cursor.execute(
                    "UPDATE users SET inbound_id = ? WHERE id = ?",
                    (inbound_id, user_id)
                )
                conn.commit()
            
            # Setup routing if outbound specified
            if user_data.outbound_id:
                routing = RoutingService()
                routing.apply_user_routing(user_id, user_data.username, user_data.outbound_id)
            
            # Setup traffic accounting
            accounting = AccountingService()
            accounting.setup_user_accounting(user_id, user_data.username)
            
            # Get created user
            user = VPNUser.from_db_row(
                cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            )
            
            return {
                "id": user.id,
                "username": user.username,
                "quota_gb": user.quota_gb,
                "used_gb": 0,
                "expire_date": user.expire_date.isoformat() if user.expire_date else None,
                "enabled": user.enabled,
                "outbound_id": user.outbound_id,
                "max_speed_mbps": user.max_speed_mbps,
                "created_at": user.created_at.isoformat(),
                "last_connection": None,
                "config": config
            }
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to create user {user_data.username}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در ایجاد کاربر: {str(e)}"
            )


@router.get("/{user_id}", response_model=UserDetailResponse)
async def get_user(
    user_id: int,
    current_user: str = Depends(get_current_user)
):
    """
    دریافت اطلاعات کامل یک کاربر
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        row = cursor.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"کاربر با شناسه {user_id} یافت نشد"
            )
        
        user = VPNUser.from_db_row(row)
        
        # Get inbound type
        inbound_type = None
        if user.inbound_id:
            inbound = cursor.execute(
                "SELECT type FROM inbounds WHERE id = ?",
                (user.inbound_id,)
            ).fetchone()
            if inbound:
                inbound_type = inbound[0]
        
        # Get traffic stats
        traffic_stats = get_user_traffic_stats(user_id)
        
        # Get connection status
        conn_status = get_connection_status(user)
        
        return {
            "id": user.id,
            "username": user.username,
            "quota_gb": user.quota_gb,
            "used_gb": round(user.used_gb, 2),
            "expire_date": user.expire_date.isoformat() if user.expire_date else None,
            "enabled": user.enabled,
            "outbound_id": user.outbound_id,
            "max_speed_mbps": user.max_speed_mbps,
            "created_at": user.created_at.isoformat(),
            "last_connection": user.last_connection.isoformat() if user.last_connection else None,
            "inbound_type": inbound_type,
            "inbound_id": user.inbound_id,
            "traffic_stats": traffic_stats,
            "connection_status": conn_status
        }


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    current_user: str = Depends(get_current_user)
):
    """
    به‌روزرسانی اطلاعات کاربر
    
    فقط فیلدهایی که ارسال می‌شوند به‌روز می‌شوند
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check user exists
        row = cursor.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"کاربر با شناسه {user_id} یافت نشد"
            )
        
        user = VPNUser.from_db_row(row)
        
        try:
            # Build update query
            updates = []
            params = []
            
            if user_data.quota_gb is not None:
                updates.append("quota_gb = ?")
                params.append(user_data.quota_gb)
            
            if user_data.expire_date is not None:
                updates.append("expire_date = ?")
                params.append(user_data.expire_date.isoformat())
            
            if user_data.outbound_id is not None:
                # Validate outbound exists
                outbound = cursor.execute(
                    "SELECT id FROM outbounds WHERE id = ?",
                    (user_data.outbound_id,)
                ).fetchone()
                
                if not outbound:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Outbound با شناسه {user_data.outbound_id} یافت نشد"
                    )
                
                updates.append("outbound_id = ?")
                params.append(user_data.outbound_id)
                
                # Update routing
                routing = RoutingService()
                routing.apply_user_routing(user_id, user.username, user_data.outbound_id)
            
            if user_data.max_speed_mbps is not None:
                updates.append("max_speed_mbps = ?")
                params.append(user_data.max_speed_mbps)
            
            if user_data.enabled is not None:
                updates.append("enabled = ?")
                params.append(user_data.enabled)
                
                # Enable/disable VPN access
                if user_data.enabled != user.enabled:
                    accounting = AccountingService()
                    if user_data.enabled:
                        accounting.enable_user(user_id, user.username)
                    else:
                        accounting.disable_user(user_id, user.username)
            
            if user_data.password:
                # Update password in VPN service
                if user.inbound_id:
                    inbound_type_row = cursor.execute(
                        "SELECT type FROM inbounds WHERE id = ?",
                        (user.inbound_id,)
                    ).fetchone()
                    
                    if inbound_type_row:
                        vpn_service = get_vpn_service(InboundType(inbound_type_row[0]))
                        vpn_service.update_user_password(user.username, user_data.password)
            
            if updates:
                query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"
                params.append(user_id)
                cursor.execute(query, params)
                conn.commit()
                
                logger.info(f"Updated user {user.username} (ID: {user_id})")
            
            # Get updated user
            updated_row = cursor.execute(
                "SELECT * FROM users WHERE id = ?",
                (user_id,)
            ).fetchone()
            
            updated_user = VPNUser.from_db_row(updated_row)
            
            return {
                "id": updated_user.id,
                "username": updated_user.username,
                "quota_gb": updated_user.quota_gb,
                "used_gb": round(updated_user.used_gb, 2),
                "expire_date": updated_user.expire_date.isoformat() if updated_user.expire_date else None,
                "enabled": updated_user.enabled,
                "outbound_id": updated_user.outbound_id,
                "max_speed_mbps": updated_user.max_speed_mbps,
                "created_at": updated_user.created_at.isoformat(),
                "last_connection": updated_user.last_connection.isoformat() if updated_user.last_connection else None
            }
            
        except HTTPException:
            raise
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to update user {user_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در به‌روزرسانی کاربر: {str(e)}"
            )


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    current_user: str = Depends(get_current_user)
):
    """
    حذف کاربر
    
    این عملیات کاربر را از database، VPN service، و routing حذف می‌کند
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Get user info
        row = cursor.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"کاربر با شناسه {user_id} یافت نشد"
            )
        
        user = VPNUser.from_db_row(row)
        
        try:
            # Remove from VPN service
            if user.inbound_id:
                inbound_type_row = cursor.execute(
                    "SELECT type FROM inbounds WHERE id = ?",
                    (user.inbound_id,)
                ).fetchone()
                
                if inbound_type_row:
                    vpn_service = get_vpn_service(InboundType(inbound_type_row[0]))
                    vpn_service.remove_user(user.username)
            
            # Remove routing
            routing = RoutingService()
            routing.remove_user_routing(user_id, user.username)
            
            # Remove accounting
            accounting = AccountingService()
            accounting.remove_user_accounting(user_id, user.username)
            
            # Delete from database
            cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()
            
            logger.info(f"Deleted user {user.username} (ID: {user_id})")
            
            return {
                "message": "کاربر با موفقیت حذف شد",
                "deleted_id": user_id,
                "username": user.username
            }
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to delete user {user_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در حذف کاربر: {str(e)}"
            )


@router.post("/{user_id}/reset-quota")
async def reset_user_quota(
    user_id: int,
    current_user: str = Depends(get_current_user)
):
    """
    ریست کردن کوتای مصرفی کاربر
    """
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check user exists
        user_row = cursor.execute(
            "SELECT username FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
        
        if not user_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"کاربر با شناسه {user_id} یافت نشد"
            )
        
        try:
            # Reset used_gb
            cursor.execute(
                "UPDATE users SET used_gb = 0 WHERE id = ?",
                (user_id,)
            )
            conn.commit()
            
            # Re-enable if was disabled due to quota
            accounting = AccountingService()
            accounting.enable_user(user_id, user_row[0])
            
            logger.info(f"Reset quota for user ID {user_id}")
            
            return {
                "message": "کوتا با موفقیت ریست شد",
                "user_id": user_id,
                "used_gb": 0
            }
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to reset quota for user {user_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در ریست کوتا: {str(e)}"
            )


@router.get("/connected/list", response_model=dict)
async def list_connected_users(
    current_user: str = Depends(get_current_user)
):
    """
    لیست کاربران متصل (فعال)
    
    این endpoint کاربرانی که در حال حاضر به VPN متصل هستند را نمایش می‌دهد
    """
    # TODO: پیاده‌سازی واقعی چک اتصال برای هر پروتکل
    
    connected_users = []
    
    # این یک نمونه ساده است - باید از لاگ‌ها یا API های VPN خوانده شود
    return {
        "connected_users": connected_users,
        "total_connected": len(connected_users),
        "note": "این قابلیت در نسخه بعدی پیاده‌سازی می‌شود"
    }
