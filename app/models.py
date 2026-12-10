"""
Database Models for VPN Manager
استفاده از SQLite با WAL mode برای همزمانی بهتر
"""

from datetime import datetime, timedelta
from typing import Optional, List
from enum import Enum
from pydantic import BaseModel, Field, validator
import ipaddress


# ==================== Enums ====================

class VPNProtocol(str, Enum):
    L2TP = "l2tp"
    OPENVPN = "openvpn"
    WIREGUARD = "wireguard"


class ServiceStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"


class UserStatus(str, Enum):
    ACTIVE = "active"
    DISABLED = "disabled"
    EXPIRED = "expired"
    QUOTA_EXCEEDED = "quota_exceeded"


class OutboundType(str, Enum):
    DIRECT = "direct"
    L2TP_CLIENT = "l2tp_client"
    OPENVPN_CLIENT = "openvpn_client"
    WIREGUARD_CLIENT = "wireguard_client"


# ==================== Inbound Models ====================

class InboundBase(BaseModel):
    protocol: VPNProtocol
    name: str = Field(..., min_length=3, max_length=64)
    port: int = Field(..., ge=1024, le=65535)
    subnet: str  # 10.10.0.0/24
    enabled: bool = True
    
    @validator('subnet')
    def validate_subnet(cls, v):
        try:
            ipaddress.ip_network(v, strict=False)
            return v
        except ValueError:
            raise ValueError(f"Invalid subnet: {v}")


class InboundCreate(InboundBase):
    # Additional config per protocol
    config: dict = {}  # Protocol-specific settings


class InboundResponse(InboundBase):
    id: int
    created_at: datetime
    updated_at: datetime
    
    # Status info
    service_status: ServiceStatus
    connected_users: int = 0
    
    class Config:
        from_attributes = True


# ==================== Outbound Models ====================

class OutboundBase(BaseModel):
    name: str = Field(..., min_length=3, max_length=64)
    type: OutboundType
    enabled: bool = True
    priority: int = Field(default=100, ge=1, le=1000)  # برای آینده (load balance)


class OutboundCreate(OutboundBase):
    config: dict = {}  # Type-specific config
    # مثال برای L2TP client:
    # {
    #   "server": "1.2.3.4",
    #   "username": "user",
    #   "password": "pass",
    #   "psk": "secret"  # optional for IPsec
    # }


class OutboundResponse(OutboundBase):
    id: int
    created_at: datetime
    updated_at: datetime
    
    # Status
    connection_status: ServiceStatus
    last_test_at: Optional[datetime] = None
    last_test_result: Optional[str] = None  # "OK" or error message
    
    # Stats
    interface_name: Optional[str] = None  # wg0, tun0, etc.
    public_ip: Optional[str] = None  # Detected exit IP
    
    class Config:
        from_attributes = True


# ==================== User Models ====================

class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=32, regex=r'^[a-zA-Z0-9_-]+$')
    password: str = Field(..., min_length=8, max_length=128)
    
    # Quota & Limits
    traffic_limit_gb: Optional[float] = None  # None = unlimited
    expiry_date: Optional[datetime] = None  # None = never expires
    
    # Speed limits (kbps)
    download_speed: Optional[int] = None  # None = unlimited
    upload_speed: Optional[int] = None
    
    # Routing
    outbound_id: Optional[int] = None  # None = direct
    
    # Metadata
    description: Optional[str] = Field(None, max_length=256)
    enabled: bool = True


class UserCreate(UserBase):
    inbound_id: int  # کاربر باید به یک inbound متصل شود


class UserUpdate(BaseModel):
    password: Optional[str] = Field(None, min_length=8, max_length=128)
    traffic_limit_gb: Optional[float] = None
    expiry_date: Optional[datetime] = None
    download_speed: Optional[int] = None
    upload_speed: Optional[int] = None
    outbound_id: Optional[int] = None
    description: Optional[str] = Field(None, max_length=256)
    enabled: Optional[bool] = None


class UserResponse(UserBase):
    id: int
    inbound_id: int
    created_at: datetime
    updated_at: datetime
    
    # Computed status
    status: UserStatus
    
    # Statistics
    traffic_used_gb: float = 0.0
    last_connected_at: Optional[datetime] = None
    total_connections: int = 0
    
    # Additional info
    assigned_ip: Optional[str] = None  # IP در subnet مربوط به inbound
    
    class Config:
        from_attributes = True


# ==================== Traffic Accounting Models ====================

class TrafficLog(BaseModel):
    """Log entry for traffic usage"""
    user_id: int
    timestamp: datetime
    bytes_in: int
    bytes_out: int
    total_bytes: int


class TrafficSummary(BaseModel):
    """Traffic summary for a user"""
    user_id: int
    total_gb: float
    limit_gb: Optional[float]
    percentage_used: Optional[float]
    days_until_expiry: Optional[int]


# ==================== System Status Models ====================

class ServiceStatusResponse(BaseModel):
    """Status of a system service"""
    name: str
    status: ServiceStatus
    uptime: Optional[str] = None
    message: Optional[str] = None


class SystemStatus(BaseModel):
    """Overall system status"""
    total_users: int
    active_users: int
    total_traffic_gb: float
    
    # Services
    services: List[ServiceStatusResponse]
    
    # Resources
    cpu_usage: Optional[float] = None
    memory_usage: Optional[float] = None
    disk_usage: Optional[float] = None


# ==================== Test Models ====================

class ConnectionTest(BaseModel):
    """Test outbound connection"""
    outbound_id: int
    test_type: str = "ping"  # ping, dns, http
    target: Optional[str] = "1.1.1.1"


class ConnectionTestResult(BaseModel):
    success: bool
    latency_ms: Optional[float] = None
    public_ip: Optional[str] = None
    error: Optional[str] = None
    tested_at: datetime


# ==================== Backup Models ====================

class BackupCreate(BaseModel):
    description: Optional[str] = None


class BackupResponse(BaseModel):
    id: str  # timestamp
    created_at: datetime
    description: Optional[str] = None
    size_bytes: int
    includes: List[str]  # ["iptables", "configs", "database"]


# ==================== Statistics Models ====================

class DashboardStats(BaseModel):
    """نمای کلی داشبورد"""
    
    # کاربران
    total_users: int
    active_users: int
    online_users: int
    expired_users: int
    
    # ترافیک (GB)
    total_traffic_today: float
    total_traffic_month: float
    total_traffic_all: float
    
    # سرویس‌ها
    total_inbounds: int
    active_inbounds: int
    total_outbounds: int
    active_outbounds: int
    
    # آخرین فعالیت‌ها
    recent_connections: List[dict]  # [{username, inbound, time, ip}]
    recent_errors: List[dict]  # [{service, error, time}]


class TrafficChart(BaseModel):
    """داده برای نمودار ترافیک"""
    labels: List[str]  # dates or times
    datasets: List[dict]  # [{label, data: [values]}]


# ==================== Config Models ====================

class SystemConfig(BaseModel):
    """تنظیمات سیستم"""
    
    # Network
    default_gateway: Optional[str] = None
    dns_servers: List[str] = ["1.1.1.1", "8.8.8.8"]
    
    # Quota accounting
    quota_check_interval: int = 60  # seconds
    quota_soft_limit_percent: int = 90  # هشدار در 90%
    
    # Security
    max_login_attempts: int = 5
    session_timeout: int = 3600  # seconds
    
    # UI
    language: str = "fa"
    timezone: str = "Asia/Tehran"
    
    # Features
    enable_traffic_shaping: bool = True
    enable_quota_enforcement: bool = True
    enable_auto_backup: bool = True
    
    # Advanced
    routing_table_number: int = 100
    iptables_chain_prefix: str = "VPN_"


# ==================== Response Wrappers ====================

class SuccessResponse(BaseModel):
    success: bool = True
    message: str
    data: Optional[dict] = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: str
    details: Optional[dict] = None


class ListResponse(BaseModel):
    items: List[dict]
    total: int
    page: int = 1
    page_size: int = 50


# ==================== Validation Helpers ====================

def validate_port_available(port: int, protocol: str = "tcp") -> bool:
    """Check if port is available"""
    import socket
    try:
        sock = socket.socket(socket.AF_INET, 
                            socket.SOCK_STREAM if protocol == "tcp" else socket.SOCK_DGRAM)
        sock.bind(("0.0.0.0", port))
        sock.close()
        return True
    except OSError:
        return False


def validate_subnet_conflict(subnet: str, existing_subnets: List[str]) -> bool:
    """Check if subnet conflicts with existing ones"""
    try:
        new_net = ipaddress.ip_network(subnet, strict=False)
        for existing in existing_subnets:
            existing_net = ipaddress.ip_network(existing, strict=False)
            if new_net.overlaps(existing_net):
                return False
        return True
    except ValueError:
        return False


def calculate_next_ip(subnet: str, used_ips: List[str]) -> str:
    """Find next available IP in subnet"""
    network = ipaddress.ip_network(subnet, strict=False)
    used_set = set(used_ips)
    
    # Start from .2 (skip .0=network, .1=gateway)
    for ip in list(network.hosts())[1:]:
        if str(ip) not in used_set:
            return str(ip)
    
    raise ValueError("No available IPs in subnet")
