"""
Application Configuration
تنظیمات برنامه
"""

from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    """Application settings"""
    
    # App info
    app_name: str = "VPN Manager"
    app_version: str = "0.2.0"
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8080
    reload: bool = False
    
    # Database
    database_url: str = "/opt/vpn-manager/data/vpn.db"
    
    # Security
    secret_key: str = "CHANGE_THIS_IN_PRODUCTION_PLEASE"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24 hours
    
    # Paths
    vpn_ctl_path: str = "/usr/local/bin/vpn-ctl"
    config_dir: Path = Path("/etc")
    data_dir: Path = Path("/opt/vpn-manager/data")
    backup_dir: Path = Path("/opt/vpn-manager/backup")
    log_dir: Path = Path("/var/log/vpn-manager")
    
    # VPN Settings
    l2tp_base_subnet: str = "10.10"
    openvpn_base_subnet: str = "10.20"
    wireguard_base_subnet: str = "10.30"
    
    # Routing
    routing_table_id: int = 100
    base_fwmark: int = 0x100
    
    # Accounting
    quota_check_interval: int = 60  # seconds
    
    # Logging
    log_level: str = "INFO"
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Global settings instance
settings = Settings()
