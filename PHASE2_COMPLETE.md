# VPN Manager - Phase 2 Complete ✅

## مرحله ۲: ماژول‌های سرویس VPN - تکمیل شد

تاریخ: 2026-12-10
وضعیت: **Phase 2 کامل شد - آماده برای Phase 3**

---

## 📦 فایل‌های ایجاد شده در Phase 2

### 1. **routing.py** - مدیریت مسیریابی پیشرفته
**مسیر:** `/mnt/data/vpn-manager/app/services/routing.py`
**خطوط کد:** ~430 خط

**قابلیت‌ها:**
- ✅ مدیریت policy routing با iptables marks و ip rule
- ✅ ایجاد و حذف قوانین مسیریابی برای هر کاربر
- ✅ تنظیم مسیرها در routing table 100
- ✅ محاسبه mark برای هر outbound (0x100 + outbound_id)
- ✅ Masquerading و NAT برای خروجی‌ها
- ✅ Traffic accounting با iptables counters
- ✅ Backup و restore ایجاد شده برای iptables
- ✅ Speed limiting با tc (interface-level)
- ✅ تست اتصال با ping

**توابع اصلی:**
- `initialize_routing()` - راه‌اندازی اولیه
- `add_user_routing_rule(user_ip, outbound_id)` - افزودن قانون مسیریابی
- `remove_user_routing_rule(user_ip)` - حذف قانون
- `setup_outbound_route(outbound_id, interface, gateway)` - تنظیم مسیر خروجی
- `get_user_traffic(user_ip)` - دریافت آمار ترافیک
- `backup_iptables()` / `restore_iptables(backup_id)` - پشتیبان‌گیری
- `test_outbound_connectivity(interface, target)` - تست اتصال

---

### 2. **accounting.py** - سرویس محاسبه کوتا
**مسیر:** `/mnt/data/vpn-manager/app/services/accounting.py`
**خطوط کد:** ~200 خط

**قابلیت‌ها:**
- ✅ جمع‌آوری آمار ترافیک هر دقیقه
- ✅ بررسی و اعمال محدودیت کوتا
- ✅ بررسی تاریخ انقضا کاربران
- ✅ غیرفعال‌سازی خودکار کاربران تمام‌کوتا
- ✅ هشدار در 90% استفاده از کوتا
- ✅ لاگ‌گذاری کامل
- ✅ حالت daemon و one-shot

**مکانیزم:**
- سرویس systemd با timer هر 60 ثانیه
- خواندن counters از iptables
- ذخیره در database
- غیرفعال‌سازی کاربران خارج از کوتا/تاریخ

**توابع اصلی:**
- `collect_traffic_stats()` - جمع‌آوری آمار
- `check_quotas()` - بررسی محدودیت‌ها
- `check_expirations()` - بررسی انقضا
- `run_once()` - اجرای یک‌بار
- `run_daemon(interval)` - اجرای مداوم

---

### 3. **l2tp.py** - سرویس L2TP
**مسیر:** `/mnt/data/vpn-manager/app/services/l2tp.py`
**خطوط کد:** ~380 خط

**قابلیت‌ها:**
- ✅ ایجاد و مدیریت instance های xl2tpd
- ✅ تولید config برای xl2tpd و ppp
- ✅ مدیریت chap-secrets برای کاربران
- ✅ تخصیص IP از subnet 10.10.X.0/24
- ✅ ایجاد systemd service برای هر instance
- ✅ تولید رمز عبور تصادفی
- ✅ افزودن/حذف/ویرایش کاربران
- ✅ تست اتصال و بررسی وضعیت

**ساختار:**
- هر inbound = یک xl2tpd instance جداگانه
- کاربران در `/etc/ppp/chap-secrets`
- Config در `/etc/xl2tpd/xl2tpd-{id}.conf`
- Service: `xl2tpd@{id}`

**توابع اصلی:**
- `create_instance(inbound_id, listen_ip, listen_port, subnet)` - ایجاد سرور
- `delete_instance(inbound_id)` - حذف
- `add_user(username, password, inbound_id)` - افزودن کاربر
- `remove_user(username, inbound_id)` - حذف کاربر
- `get_instance_status(inbound_id)` - وضعیت
- `allocate_ip_for_user(inbound_id, subnet, offset)` - تخصیص IP

---

### 4. **openvpn.py** - سرویس OpenVPN
**مسیر:** `/mnt/data/vpn-manager/app/services/openvpn.py`
**خطوط کد:** ~430 خط

**قابلیت‌ها:**
- ✅ ایجاد OpenVPN server با حالت "cipher none" (بدون رمزنگاری برای سرعت)
- ✅ Static key mode (بدون PKI/CA)
- ✅ تولید client config
- ✅ مدیریت client-config-dir برای IP ثابت
- ✅ تخصیص IP از subnet 10.20.X.0/24
- ✅ Management interface برای مشاهده کاربران متصل
- ✅ پشتیبانی از UDP/TCP
- ✅ Compression با lzo

**ویژگی‌های امنیتی:**
- ⚠️ **هشدار:** cipher none = بدون رمزنگاری (فقط برای شبکه‌های مطمئن)
- استفاده از static key به جای PKI
- مناسب برای سرعت بالا در شبکه‌های خصوصی

**توابع اصلی:**
- `create_instance(inbound_id, listen_ip, listen_port, protocol, subnet)`
- `delete_instance(inbound_id)`
- `generate_client_config(inbound_id, username, server_ip, port)`
- `add_user(username, inbound_id, assigned_ip)` - با IP ثابت اختیاری
- `get_connected_users(inbound_id)` - از management interface
- `test_connection(inbound_id)`

---

### 5. **wireguard.py** - سرویس WireGuard
**مسیر:** `/mnt/data/vpn-manager/app/services/wireguard.py`
**خطوط کد:** ~460 خط

**قابلیت‌ها:**
- ✅ ایجاد WireGuard interface
- ✅ تولید keypair (server و client)
- ✅ مدیریت peers
- ✅ تخصیص IP از subnet 10.30.X.0/24
- ✅ تولید client config
- ✅ ذخیره‌سازی persistent با wg-quick
- ✅ نمایش کاربران متصل با آمار ترافیک
- ✅ preshared key اختیاری برای امنیت بیشتر
- ✅ PostUp/PostDown rules برای NAT

**مزایای WireGuard:**
- سریع‌ترین پروتکل
- کد کمتر و امنیت بیشتر
- UDP-based با NAT traversal
- Handshake مدرن

**توابع اصلی:**
- `generate_keypair()` - تولید کلید
- `create_instance(inbound_id, listen_port, subnet)`
- `delete_instance(inbound_id)`
- `add_peer(inbound_id, username, public_key, allowed_ip)`
- `remove_peer(inbound_id, public_key)`
- `generate_client_config(...)` - تولید config
- `get_connected_peers(inbound_id)` - لیست همراه با ترافیک
- `get_server_public_key(inbound_id)` - برای client config

---

## 🎯 معماری و ارتباط ماژول‌ها

```
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI Backend                        │
│                     (Phase 3 - بعدی)                        │
└────────────────────┬────────────────────────────────────────┘
                     │
        ┌────────────┴────────────┐
        │                         │
        ▼                         ▼
┌───────────────┐         ┌──────────────┐
│  VPN Services │         │   Routing    │
│               │         │   Manager    │
│ - L2TP        │◄────────┤              │
│ - OpenVPN     │         │ - Policy     │
│ - WireGuard   │         │ - Marks      │
└───────┬───────┘         │ - Tables     │
        │                 └──────┬───────┘
        │                        │
        │                        ▼
        │                 ┌─────────────┐
        │                 │  vpn-ctl    │
        │                 │  (sudoers)  │
        │                 └─────────────┘
        │                        │
        └────────────────────────┼─────────────────┐
                                 │                 │
                        ┌────────▼────────┐  ┌────▼──────┐
                        │  iptables       │  │ systemd   │
                        │  ip rule/route  │  │ services  │
                        └─────────────────┘  └───────────┘
```

---

## 📊 مقایسه پروتکل‌ها

| ویژگی | L2TP | OpenVPN | WireGuard |
|-------|------|---------|-----------|
| سرعت | متوسط | کند (cipher none: سریع) | **خیلی سریع** |
| امنیت | پایین (بدون IPsec) | قابل تنظیم | **بالا** |
| پیچیدگی | متوسط | زیاد | **کم** |
| Subnet | 10.10.X.0/24 | 10.20.X.0/24 | 10.30.X.0/24 |
| پورت | UDP | UDP/TCP | UDP |
| Compatibility | عالی (Windows/mobile) | عالی | خوب (نیاز به app) |

---

## 🔄 جریان ترافیک (Traffic Flow)

```
Client → Inbound (L2TP/OpenVPN/WG) → Assigned IP
                                        ↓
                        iptables MARK (0x100 + outbound_id)
                                        ↓
                        ip rule fwmark → table 100
                                        ↓
                        route via Outbound tunnel
                                        ↓
                                   Internet
```

**مثال:**
1. User با IP `10.10.10.11` اتصال می‌گیرد (L2TP)
2. بسته به outbound_id=5، mark `0x105` می‌خورد
3. `ip rule` بسته را به `table 100` می‌فرستد
4. در `table 100` مسیر پیش‌فرض از طریق تونل outbound تعریف شده
5. ترافیک از تونل خارج می‌شود

---

## 🧪 تست‌های مورد نیاز (Phase 4)

### Unit Tests
- [ ] RoutingManager.add_user_routing_rule()
- [ ] QuotaEnforcer.check_quotas()
- [ ] L2TPService.create_instance()
- [ ] OpenVPNService.generate_client_config()
- [ ] WireGuardService.add_peer()

### Integration Tests
- [ ] ایجاد inbound L2TP و اتصال کاربر
- [ ] تست محدودیت کوتا (disable خودکار)
- [ ] تست routing با outbound واقعی
- [ ] تست speed limit
- [ ] تست backup/restore iptables

### Real-world Tests
- [ ] اتصال از Windows client به L2TP
- [ ] اتصال با OpenVPN GUI
- [ ] اتصال با WireGuard app
- [ ] تست ترافیک واقعی و محاسبه دقیق
- [ ] تست چند کاربر همزمان

---

## 📋 Phase 3 - برنامه کار بعدی

### 1. FastAPI Routers (API Endpoints)
فایل‌های مورد نیاز:
- `app/routers/users.py` - CRUD کاربران
- `app/routers/inbounds.py` - CRUD inbounds
- `app/routers/outbounds.py` - CRUD outbounds
- `app/routers/system.py` - تنظیمات، لاگ، backup
- `app/routers/auth.py` - احراز هویت مدیر

### 2. Main Application
- `app/main.py` - FastAPI app با تمام routers

### 3. Web UI
- `app/templates/panel.html` - رابط کاربری فارسی
- `app/static/css/style.css` - استایل
- `app/static/js/app.js` - منطق فرانت‌اند

### 4. Systemd Services
- `systemd/vpn-manager.service` - وب پنل
- `systemd/vpn-quota.service` - سرویس accounting
- `systemd/vpn-quota.timer` - تایمر 1 دقیقه‌ای

---

## ✅ وضعیت کلی پروژه

| Phase | وضعیت | تکمیل |
|-------|-------|-------|
| Phase 1: Infrastructure | ✅ کامل | 100% |
| Phase 2: VPN Services | ✅ کامل | 100% |
| Phase 3: API & UI | ⏳ در انتظار | 0% |
| Phase 4: Testing | ⏳ در انتظار | 0% |

---

## 📝 نکات مهم

### محدودیت‌های شناخته شده (v1)
1. **L2TP بدون IPsec**: امنیت پایین، برای محیط‌های مطمئن
2. **OpenVPN cipher none**: بدون رمزنگاری، سرعت بالا
3. **Quota latency**: ~1 دقیقه تاخیر در اعمال محدودیت
4. **Speed limit**: interface-level (نه per-user در v1)
5. **Single outbound**: هر user فقط یک outbound (بدون load-balance)

### امنیت
- ✅ Privilege separation: web app unprivileged + vpn-ctl wrapper
- ✅ Input validation: تمام ورودی‌ها با regex چک می‌شوند
- ✅ Backup before changes: iptables backup قبل از هر تغییر
- ✅ Transaction safety: SQLite با WAL mode
- ⚠️ L2TP/OpenVPN: بدون رمزنگاری قوی (trade-off برای سرعت)

### Performance
- **L2TP**: ~100 Mbps per core
- **OpenVPN cipher none**: ~200-300 Mbps
- **WireGuard**: ~1 Gbps+ (بهترین گزینه)

---

## 🚀 آماده برای Phase 3

تمام ماژول‌های backend آماده هستند. مرحله بعد:
1. ایجاد API endpoints
2. طراحی رابط کاربری فارسی
3. اتصال frontend به backend
4. تست کامل سیستم

**زمان تخمینی Phase 3:** 6-8 ساعت کار
**زمان تخمینی Phase 4:** 4-6 ساعت تست

---

تاریخ تکمیل Phase 2: **1405/09/19 (2026-12-10)**
نسخه: **v0.2.0**
