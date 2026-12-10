# معماری VPN Manager

## 🏗️ نمای کلی

VPN Manager یک سیستم مدیریت VPN چند لایه است که از معماری **separation of privileges** استفاده می‌کند.

```
┌─────────────────────────────────────────────────────┐
│                   Web Browser                       │
│                 (Persian UI)                        │
└──────────────────────┬──────────────────────────────┘
                       │ HTTP (8080)
                       ▼
┌─────────────────────────────────────────────────────┐
│              FastAPI Application                    │
│         (runs as unprivileged 'vpnmgr')            │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────┐ │
│  │   Routers   │  │   Services   │  │  Models   │ │
│  │  (REST API) │──│ (Business    │──│ (Pydantic)│ │
│  │             │  │  Logic)      │  │           │ │
│  └─────────────┘  └──────────────┘  └───────────┘ │
│         │                  │                        │
│         ▼                  ▼                        │
│  ┌─────────────┐    ┌──────────────┐              │
│  │  Database   │    │   vpn-ctl    │              │
│  │   (SQLite)  │    │   wrapper    │              │
│  └─────────────┘    └──────┬───────┘              │
└────────────────────────────┼────────────────────────┘
                             │ sudo
                             ▼
┌─────────────────────────────────────────────────────┐
│          System Level (runs as root)                │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────┐ │
│  │ iptables │  │ ip route │  │  VPN Services    │ │
│  │  rules   │  │  policy  │  │ (xl2tpd/openvpn/ │ │
│  │          │  │  routing │  │  wireguard)      │ │
│  └──────────┘  └──────────┘  └──────────────────┘ │
└─────────────────────────────────────────────────────┘
                       │
                       ▼
                 ┌──────────┐
                 │  Linux   │
                 │  Kernel  │
                 └──────────┘
```

---

## 🔐 معماری امنیتی

### Privilege Separation

**مشکل**: اگر وب‌اپلیکیشن با دسترسی root اجرا شود، هر آسیب‌پذیری می‌تواند کل سیستم را به خطر بیندازد.

**راه‌حل**: جداسازی سطوح دسترسی

```
┌─────────────────────────────────────────┐
│  Web App (unprivileged user 'vpnmgr')  │
│  - Cannot modify iptables               │
│  - Cannot edit system configs           │
│  - Cannot restart services              │
│  - CAN read database                    │
│  - CAN write logs                       │
└──────────────┬──────────────────────────┘
               │
               │ Calls: sudo vpn-ctl <command> <args>
               ▼
┌─────────────────────────────────────────┐
│  vpn-ctl Wrapper (bash script)          │
│  - Validates all inputs with regex      │
│  - Whitelist of allowed commands        │
│  - Logs all operations                  │
│  - Returns structured JSON              │
└──────────────┬──────────────────────────┘
               │
               │ Executes validated commands
               ▼
┌─────────────────────────────────────────┐
│  System Commands (root)                 │
│  - iptables, ip, wg, systemctl          │
│  - File modifications                   │
│  - Service restarts                     │
└─────────────────────────────────────────┘
```

### Sudoers Configuration

فایل `/etc/sudoers.d/vpn-manager`:
```
vpnmgr ALL=(root) NOPASSWD: /usr/local/bin/vpn-ctl
```

تنها این یک دستور با sudo اجرا می‌شود، و خود vpn-ctl مسئول validation است.

---

## 📊 ساختار دیتابیس

### ERD (Entity Relationship Diagram)

```
┌────────────────┐
│     users      │
├────────────────┤
│ id (PK)        │
│ username       │◄─────────┐
│ password_hash  │          │
│ quota_gb       │          │
│ used_gb        │          │
│ expire_date    │          │
│ outbound_id FK │───┐      │
│ enabled        │   │      │
│ created_at     │   │      │
└────────────────┘   │      │
                     │      │
┌────────────────┐   │      │
│   outbounds    │◄──┘      │
├────────────────┤          │
│ id (PK)        │          │
│ name           │          │
│ type           │          │
│ config (JSON)  │          │
│ enabled        │          │
└────────────────┘          │
                            │
┌────────────────┐          │
│   inbounds     │          │
├────────────────┤          │
│ id (PK)        │          │
│ type           │          │
│ port           │          │
│ config (JSON)  │          │
│ enabled        │          │
└────────────────┘          │
                            │
┌────────────────┐          │
│     peers      │          │
├────────────────┤          │
│ id (PK)        │          │
│ user_id (FK)   │──────────┘
│ inbound_id FK  │
│ ip_address     │
│ config (JSON)  │
│ last_seen      │
└────────────────┘
         │
         ▼
┌────────────────┐
│ traffic_logs   │
├────────────────┤
│ id (PK)        │
│ user_id (FK)   │
│ bytes_in       │
│ bytes_out      │
│ timestamp      │
└────────────────┘
```

### جداول

#### 1. users
ذخیره کاربران VPN
- **quota_gb**: کوتای ماهانه (GB)
- **used_gb**: مصرف فعلی
- **outbound_id**: تونل خروجی اختصاص داده شده
- **enabled**: فعال/غیرفعال

#### 2. inbounds
ورودی‌های VPN (سرورهای L2TP/OpenVPN/WireGuard)
- **type**: l2tp, openvpn, wireguard
- **config**: تنظیمات JSON (پورت، subnet، کلیدها)

#### 3. outbounds
تونل‌های خروجی (برای routing ترافیک)
- **type**: l2tp, openvpn, wireguard, direct
- **config**: اطلاعات اتصال

#### 4. peers
اتصالات فعلی کاربران
- رابط بین user و inbound
- ذخیره IP تخصیص داده شده

#### 5. traffic_logs
لاگ ترافیک (برای آمارگیری)

---

## 🔀 مسیریابی و Traffic Flow

### جریان ترافیک

```
Client Device
      │
      │ VPN connection (L2TP/OpenVPN/WireGuard)
      ▼
┌─────────────────────────────────────────┐
│  VPN Server (Inbound)                   │
│  ┌────────────────────────────────────┐ │
│  │ Interface: wg0 / tun0 / ppp0       │ │
│  │ IP: 10.X.Y.Z                       │ │
│  └────────────────────────────────────┘ │
└──────────────┬──────────────────────────┘
               │
               │ iptables POSTROUTING
               │ Mark packet with fwmark
               ▼
┌─────────────────────────────────────────┐
│  iptables Mangle Table                  │
│  -A POSTROUTING -s 10.X.Y.Z/32          │
│     -j MARK --set-mark 0x100            │
└──────────────┬──────────────────────────┘
               │
               │ Routing decision
               ▼
┌─────────────────────────────────────────┐
│  Policy Routing (ip rule)               │
│  from 10.X.Y.Z lookup 100               │
│  fwmark 0x100 lookup 100                │
└──────────────┬──────────────────────────┘
               │
               │ Table 100 lookup
               ▼
┌─────────────────────────────────────────┐
│  Routing Table 100                      │
│  default via <outbound_tunnel>          │
│  or                                     │
│  default via <direct_gateway>           │
└──────────────┬──────────────────────────┘
               │
               ▼
         [Internet]
```

### مثال کامل

فرض کنید:
- کاربر `user1` با IP `10.30.1.5` (WireGuard)
- Outbound: تونل WireGuard به سرور خارجی

```bash
# 1. Mark packet
iptables -t mangle -A POSTROUTING -s 10.30.1.5/32 -j MARK --set-mark 0x101

# 2. Policy routing
ip rule add from 10.30.1.5 table 100 pref 1000
ip rule add fwmark 0x101 table 100 pref 1001

# 3. Route via outbound
ip route add default dev wg_out table 100

# 4. NAT (if needed)
iptables -t nat -A POSTROUTING -o wg_out -j MASQUERADE
```

---

## ⚙️ Modules و Services

### 1. Database Layer (`app/db.py`)

```python
class Database:
    def __init__(self, db_path)
    def get_connection() -> Context Manager
    def execute_transaction(func)
    
    # CRUD operations
    def create_user(...)
    def get_user(...)
    def update_user(...)
    def delete_user(...)
```

**ویژگی‌ها**:
- SQLite با WAL mode (concurrency)
- Context manager برای transaction safety
- خودکار rollback در صورت خطا

### 2. Routing Manager (`app/services/routing.py`)

```python
class RoutingManager:
    def apply_user_policy(user_id, ip, fwmark, outbound)
    def remove_user_policy(user_id, ip)
    def set_speed_limit(ip, download_kbps, upload_kbps)
    def get_traffic_stats(ip) -> (bytes_in, bytes_out)
    def backup_iptables() -> backup_id
    def restore_iptables(backup_id)
```

**مسئولیت‌ها**:
- مدیریت iptables rules
- Policy routing (ip rule/route)
- محدودیت سرعت (tc qdisc)
- آمارگیری ترافیک

### 3. VPN Services

#### L2TP Service (`app/services/l2tp.py`)
```python
class L2TPService:
    def create_instance(port, subnet)
    def add_user(username, password)
    def remove_user(username)
    def get_connected_users() -> List[User]
```

#### OpenVPN Service (`app/services/openvpn.py`)
```python
class OpenVPNService:
    def create_instance(port, subnet, cipher)
    def generate_client_config(username) -> str
    def add_user(username)
    def get_connected_clients() -> List[Client]
```

#### WireGuard Service (`app/services/wireguard.py`)
```python
class WireGuardService:
    def create_interface(port, subnet)
    def generate_keypair() -> (private, public)
    def add_peer(public_key, allowed_ip)
    def remove_peer(public_key)
    def get_peer_traffic(public_key) -> (rx, tx)
```

### 4. Quota Enforcer (`app/services/accounting.py`)

```python
class QuotaEnforcer:
    def run_daemon()  # Runs every 60 seconds
    def check_once()  # One-shot check
    
    # For each user:
    # 1. Query iptables counters
    # 2. Update database
    # 3. Check quota limit
    # 4. Disable if exceeded
    # 5. Check expiration
```

---

## 🔄 Lifecycle و State Management

### کاربر جدید (User Creation Flow)

```
1. API Request: POST /api/users
        │
        ▼
2. Validate input (Pydantic model)
        │
        ▼
3. Database: INSERT INTO users
        │
        ▼
4. Create peer in inbound
   (depends on inbound type)
        │
        ▼
5. Apply routing policy
   - iptables rules
   - ip rule/route
        │
        ▼
6. Return client config
   (for download)
```

### اتصال کاربر (User Connection Flow)

```
1. Client connects to VPN server
        │
        ▼
2. Authentication (chap/openvpn/wireguard)
        │
        ▼
3. IP assignment (from subnet pool)
        │
        ▼
4. Interface up (ppp0/tun0/wg peer)
        │
        ▼
5. iptables marks traffic
        │
        ▼
6. Policy routing routes via outbound
        │
        ▼
7. Traffic flows to Internet
        │
        ▼
8. Quota enforcer logs traffic (every 1 min)
```

### غیرفعال‌سازی کاربر (User Disable Flow)

```
Quota Enforcer (runs every 60s)
        │
        ▼
Check: user.used_gb >= user.quota_gb?
        │
        ├─ No ──► Continue
        │
        └─ Yes ──► 1. Database: UPDATE users SET enabled=0
                   │
                   ▼
                   2. Remove iptables rules
                   │
                   ▼
                   3. Disconnect active session
                   │
                   ▼
                   4. Send notification (future)
```

---

## 📡 API Architecture

### RESTful Design

```
/api/
├── auth/
│   ├── POST /login
│   └── POST /logout
├── users/
│   ├── GET    /users          # List all
│   ├── POST   /users          # Create
│   ├── GET    /users/{id}     # Get one
│   ├── PUT    /users/{id}     # Update
│   ├── DELETE /users/{id}     # Delete
│   └── GET    /users/connected # Active users
├── inbounds/
│   ├── GET    /inbounds
│   ├── POST   /inbounds       # Create L2TP/OpenVPN/WG
│   ├── PUT    /inbounds/{id}
│   └── DELETE /inbounds/{id}
├── outbounds/
│   ├── GET    /outbounds
│   ├── POST   /outbounds      # Add tunnel
│   ├── PUT    /outbounds/{id}
│   └── DELETE /outbounds/{id}
└── system/
    ├── GET /health            # System status
    ├── GET /stats             # Overall stats
    ├── POST /backup           # Create backup
    └── POST /restore          # Restore backup
```

---

## 🎯 Design Decisions

### چرا SQLite؟
- ✅ کم‌حجم و بدون نیاز به سرور جداگانه
- ✅ WAL mode: خواندن و نوشتن همزمان
- ✅ کافی برای 100-500 کاربر
- ❌ برای 1000+ کاربر، Postgres توصیه می‌شود

### چرا FastAPI؟
- ✅ Async native (بهتر از Flask)
- ✅ Pydantic validation خودکار
- ✅ OpenAPI/Swagger docs خودکار
- ✅ Type hints و IDE support عالی

### چرا Vanilla JS؟
- ✅ بدون build step
- ✅ سریع‌تر load می‌شود
- ✅ ساده‌تر برای customization
- ❌ برای UI پیچیده‌تر، React/Vue بهتر است

### چرا Bash برای vpn-ctl؟
- ✅ System commands را راحت‌تر صدا می‌زند
- ✅ Error handling ساده
- ✅ کم‌حجم و سریع
- ❌ برای logic پیچیده، Python بهتر است

---

## 🚦 Performance Considerations

### پروتکل‌ها

| پروتکل | Throughput | CPU Usage | Latency |
|--------|-----------|-----------|---------|
| WireGuard | **1+ Gbps** | کم | کم |
| OpenVPN (cipher none) | 200-300 Mbps | زیاد | متوسط |
| L2TP | ~100 Mbps | متوسط | متوسط |

### بهینه‌سازی‌ها

1. **WireGuard**: از kernel module استفاده می‌کند (سریع‌ترین)
2. **OpenVPN**: cipher none (بدون رمزنگاری = سریع‌تر)
3. **L2TP**: بدون IPsec (کمتر secure، سریع‌تر)
4. **SQLite WAL**: چند خواندن همزمان بدون block

### محدودیت‌ها

- **Quota check interval**: 1 دقیقه (نه real-time)
- **Concurrent users**: ~200-300 (با 2GB RAM)
- **iptables rules**: linear scan (برای 1000+ کاربر، ipset بهتر است)

---

## 🔮 آینده و Roadmap

### Phase 3 (در حال توسعه)
- [ ] API routers کامل
- [ ] Web UI فارسی
- [ ] Authentication & JWT

### Phase 4 (آینده)
- [ ] Real-time traffic monitoring
- [ ] Speed limiting per user
- [ ] Multi-admin support
- [ ] Telegram bot notifications
- [ ] Let's Encrypt integration
- [ ] Backup scheduling

### Phase 5 (بلندمدت)
- [ ] High availability (multi-server)
- [ ] Load balancing
- [ ] CDN integration
- [ ] Mobile app (React Native)

---

## 📚 منابع و مراجع

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [WireGuard Protocol](https://www.wireguard.com/)
- [iptables Tutorial](https://www.netfilter.org/documentation/)
- [Linux Policy Routing](https://tldp.org/HOWTO/Adv-Routing-HOWTO/)
- [SQLite WAL Mode](https://www.sqlite.org/wal.html)

---

این معماری برای سرور با 100-500 کاربر طراحی شده است. برای scale بیشتر، تغییرات در دیتابیس و routing لازم است.
