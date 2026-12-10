"""
System Router

عملیات سیستمی - آمار، بکاپ، لاگ‌ها، سلامت سیستم
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timedelta
import logging
import os
import json
import subprocess

from app.config import settings
from app.db import get_db
from app.routers.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter()


# ============================================================================
# Pydantic Models
# ============================================================================

class SystemStats(BaseModel):
    """آمار کلی سیستم"""
    total_users: int
    active_users: int
    total_inbounds: int
    active_inbounds: int
    total_outbounds: int
    total_traffic_gb: float
    uptime_seconds: int


class BackupCreate(BaseModel):
    """درخواست ایجاد بکاپ"""
    include_database: bool = True
    include_configs: bool = True
    include_iptables: bool = True


class LogQuery(BaseModel):
    """جستجو در لاگ‌ها"""
    level: Optional[str] = None  # INFO, WARNING, ERROR
    limit: int = 100


# ============================================================================
# API Endpoints
# ============================================================================

@router.get("/stats", response_model=SystemStats)
async def get_system_stats(
    current_user: str = Depends(get_current_user)
):
    """دریافت آمار کلی سیستم"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Count users
        total_users = cursor.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        active_users = cursor.execute(
            "SELECT COUNT(*) FROM users WHERE enabled = 1"
        ).fetchone()[0]
        
        # Count inbounds
        total_inbounds = cursor.execute("SELECT COUNT(*) FROM inbounds").fetchone()[0]
        active_inbounds = cursor.execute(
            "SELECT COUNT(*) FROM inbounds WHERE enabled = 1"
        ).fetchone()[0]
        
        # Count outbounds
        total_outbounds = cursor.execute("SELECT COUNT(*) FROM outbounds").fetchone()[0]
        
        # Total traffic
        total_traffic = cursor.execute(
            "SELECT SUM(used_gb) FROM users"
        ).fetchone()[0] or 0
        
        # Uptime (placeholder)
        uptime = 0
        try:
            with open('/proc/uptime', 'r') as f:
                uptime = int(float(f.read().split()[0]))
        except:
            pass
        
        return {
            "total_users": total_users,
            "active_users": active_users,
            "total_inbounds": total_inbounds,
            "active_inbounds": active_inbounds,
            "total_outbounds": total_outbounds,
            "total_traffic_gb": round(total_traffic, 2),
            "uptime_seconds": uptime
        }


@router.post("/backup")
async def create_backup(
    backup_data: BackupCreate,
    current_user: str = Depends(get_current_user)
):
    """ایجاد بکاپ از سیستم"""
    try:
        backup_dir = "/opt/vpn-manager/backup"
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        
        backup_files = []
        
        if backup_data.include_database:
            db_backup = f"{backup_dir}/vpn_db_{timestamp}.db"
            subprocess.run(
                ["cp", settings.database_url.replace("sqlite:///", ""), db_backup],
                check=True
            )
            backup_files.append(db_backup)
        
        if backup_data.include_iptables:
            iptables_backup = f"{backup_dir}/iptables_{timestamp}.rules"
            subprocess.run(
                ["sudo", "/usr/local/bin/vpn-ctl", "backup-iptables", iptables_backup],
                check=True
            )
            backup_files.append(iptables_backup)
        
        logger.info(f"Created backup: {', '.join(backup_files)}")
        
        return {
            "message": "بکاپ با موفقیت ایجاد شد",
            "timestamp": timestamp,
            "files": backup_files
        }
        
    except Exception as e:
        logger.error(f"Backup failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"خطا در ایجاد بکاپ: {str(e)}"
        )


@router.get("/logs")
async def get_logs(
    level: Optional[str] = Query(None, regex="^(INFO|WARNING|ERROR|DEBUG)$"),
    limit: int = Query(100, ge=1, le=1000),
    current_user: str = Depends(get_current_user)
):
    """دریافت لاگ‌های سیستم"""
    try:
        log_file = "/opt/vpn-manager/app.log"
        
        if not os.path.exists(log_file):
            return {"logs": [], "total": 0}
        
        with open(log_file, 'r') as f:
            lines = f.readlines()
        
        # Filter by level if specified
        if level:
            lines = [l for l in lines if level in l]
        
        # Get last N lines
        lines = lines[-limit:]
        
        return {
            "logs": [l.strip() for l in lines],
            "total": len(lines),
            "level_filter": level
        }
        
    except Exception as e:
        logger.error(f"Failed to read logs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"خطا در خواندن لاگ‌ها: {str(e)}"
        )
