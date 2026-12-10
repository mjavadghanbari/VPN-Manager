# مستندات API

## 🔑 Authentication

تمام درخواست‌های API (به جز `/health`) نیاز به token دارند.

### دریافت Token

```http
POST /api/auth/login
Content-Type: application/json

{
  "username": "admin",
  "password": "your_password"
}
```

**پاسخ**:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 86400
}
```

### استفاده از Token

همه درخواست‌ها باید header زیر را داشته باشند:
```http
Authorization: Bearer YOUR_ACCESS_TOKEN
```

---

## 👥 Users API

### لیست کاربران

```http
GET /api/users
```

**پاسخ**:
```json
{
  "users": [
    {
      "id": 1,
      "username": "user1",
      "quota_gb": 50,
      "used_gb": 23.5,
      "expire_date": "2026-12-31",
      "enabled": true,
      "outbound_id": 1,
      "created_at": "2026-11-01T10:00:00Z",
      "last_connection": "2026-12-10T14:30:00Z"
    }
  ],
  "total": 1
}
```

### ایجاد کاربر جدید

```http
POST /api/users
Content-Type: application/json

{
  "username": "user2",
  "password": "secure_password_123",
  "quota_gb": 100,
  "expire_date": "2027-01-31",
  "outbound_id": 1,
  "inbound_type": "wireguard",
  "enabled": true
}
```

**پارامترها**:
- `username` (required): نام کاربری (حداقل 3 کاراکتر)
- `password` (required): رمز عبور (حداقل 8 کاراکتر)
- `quota_gb` (optional): کوتای ماهانه (پیش‌فرض: 50)
- `expire_date` (optional): تاریخ انقضا (فرمت: YYYY-MM-DD)
- `outbound_id` (optional): شناسه تونل خروجی
- `inbound_type` (optional): نوع اتصال (l2tp/openvpn/wireguard)
- `enabled` (optional): فعال/غیرفعال (پیش‌فرض: true)

**پاسخ**:
```json
{
  "id": 2,
  "username": "user2",
  "quota_gb": 100,
  "used_gb": 0,
  "expire_date": "2027-01-31",
  "enabled": true,
  "outbound_id": 1,
  "config": {
    "type": "wireguard",
    "client_config": "[Interface]\nPrivateKey = ...\n..."
  },
  "created_at": "2026-12-10T15:00:00Z"
}
```

### دریافت اطلاعات یک کاربر

```http
GET /api/users/{user_id}
```

**مثال**:
```http
GET /api/users/2
```

**پاسخ**:
```json
{
  "id": 2,
  "username": "user2",
  "quota_gb": 100,
  "used_gb": 15.3,
  "expire_date": "2027-01-31",
  "enabled": true,
  "outbound_id": 1,
  "created_at": "2026-12-10T15:00:00Z",
  "last_connection": "2026-12-10T16:20:00Z",
  "traffic_stats": {
    "today": 1.2,
    "this_week": 8.5,
    "this_month": 15.3
  }
}
```

### به‌روزرسانی کاربر

```http
PUT /api/users/{user_id}
Content-Type: application/json

{
  "quota_gb": 150,
  "expire_date": "2027-06-30",
  "enabled": true
}
```

**نکته**: فقط فیلدهایی که می‌خواهید تغییر دهید را بفرستید.

**پاسخ**:
```json
{
  "id": 2,
  "username": "user2",
  "quota_gb": 150,
  "expire_date": "2027-06-30",
  "enabled": true,
  "message": "User updated successfully"
}
```

### حذف کاربر

```http
DELETE /api/users/{user_id}
```

**پاسخ**:
```json
{
  "message": "User deleted successfully",
  "deleted_id": 2
}
```

### ریست کردن کوتای کاربر

```http
POST /api/users/{user_id}/reset-quota
```

**پاسخ**:
```json
{
  "message": "Quota reset successfully",
  "user_id": 2,
  "used_gb": 0
}
```

### کاربران متصل (فعال)

```http
GET /api/users/connected
```

**پاسخ**:
```json
{
  "connected_users": [
    {
      "id": 1,
      "username": "user1",
      "ip_address": "10.30.1.5",
      "protocol": "wireguard",
      "connected_since": "2026-12-10T14:00:00Z",
      "bytes_sent": 15728640,
      "bytes_received": 52428800
    }
  ],
  "total_connected": 1
}
```

---

## 🔌 Inbounds API

### لیست Inboundها

```http
GET /api/inbounds
```

**پاسخ**:
```json
{
  "inbounds": [
    {
      "id": 1,
      "type": "wireguard",
      "port": 51820,
      "enabled": true,
      "subnet": "10.30.1.0/24",
      "connected_peers": 5,
      "created_at": "2026-11-01T10:00:00Z"
    },
    {
      "id": 2,
      "type": "openvpn",
      "port": 1194,
      "enabled": true,
      "subnet": "10.20.1.0/24",
      "connected_peers": 2,
      "created_at": "2026-11-15T12:00:00Z"
    }
  ],
  "total": 2
}
```

### ایجاد Inbound جدید

#### WireGuard

```http
POST /api/inbounds
Content-Type: application/json

{
  "type": "wireguard",
  "port": 51821,
  "subnet": "10.30.2.0/24",
  "enabled": true
}
```

#### OpenVPN

```http
POST /api/inbounds
Content-Type: application/json

{
  "type": "openvpn",
  "port": 1195,
  "subnet": "10.20.2.0/24",
  "cipher": "none",
  "protocol": "udp",
  "enabled": true
}
```

#### L2TP

```http
POST /api/inbounds
Content-Type: application/json

{
  "type": "l2tp",
  "port": 1702,
  "subnet": "10.10.2.0/24",
  "enabled": true
}
```

**پاسخ**:
```json
{
  "id": 3,
  "type": "wireguard",
  "port": 51821,
  "subnet": "10.30.2.0/24",
  "enabled": true,
  "server_public_key": "SERVER_PUBLIC_KEY_HERE",
  "message": "Inbound created successfully"
}
```

### حذف Inbound

```http
DELETE /api/inbounds/{inbound_id}
```

**توجه**: اگر کاربری به این inbound متصل باشد، خطا می‌دهد.

**پاسخ**:
```json
{
  "message": "Inbound deleted successfully",
  "deleted_id": 3
}
```

### غیرفعال/فعال کردن Inbound

```http
PUT /api/inbounds/{inbound_id}
Content-Type: application/json

{
  "enabled": false
}
```

---

## 🌐 Outbounds API

### لیست Outboundها

```http
GET /api/outbounds
```

**پاسخ**:
```json
{
  "outbounds": [
    {
      "id": 1,
      "name": "Direct Connection",
      "type": "direct",
      "enabled": true,
      "users_count": 10
    },
    {
      "id": 2,
      "name": "Germany WireGuard",
      "type": "wireguard",
      "enabled": true,
      "config": {
        "endpoint": "de.example.com:51820",
        "public_key": "..."
      },
      "users_count": 5
    }
  ],
  "total": 2
}
```

### ایجاد Outbound جدید

#### Direct (بدون تونل)

```http
POST /api/outbounds
Content-Type: application/json

{
  "name": "Direct Connection",
  "type": "direct",
  "enabled": true
}
```

#### WireGuard Outbound

```http
POST /api/outbounds
Content-Type: application/json

{
  "name": "Germany Server",
  "type": "wireguard",
  "enabled": true,
  "config": {
    "endpoint": "de.example.com:51820",
    "public_key": "SERVER_PUBLIC_KEY",
    "private_key": "CLIENT_PRIVATE_KEY",
    "address": "10.0.0.2/32",
    "allowed_ips": "0.0.0.0/0"
  }
}
```

#### OpenVPN Outbound

```http
POST /api/outbounds
Content-Type: application/json

{
  "name": "US OpenVPN",
  "type": "openvpn",
  "enabled": true,
  "config": {
    "remote": "us.example.com 1194 udp",
    "ca_cert": "-----BEGIN CERTIFICATE-----...",
    "client_cert": "-----BEGIN CERTIFICATE-----...",
    "client_key": "-----BEGIN PRIVATE KEY-----..."
  }
}
```

**پاسخ**:
```json
{
  "id": 3,
  "name": "Germany Server",
  "type": "wireguard",
  "enabled": true,
  "message": "Outbound created successfully"
}
```

### تست اتصال Outbound

```http
POST /api/outbounds/{outbound_id}/test
```

**پاسخ**:
```json
{
  "status": "ok",
  "latency_ms": 45,
  "public_ip": "185.123.45.67",
  "country": "Germany"
}
```

یا در صورت خطا:
```json
{
  "status": "error",
  "error": "Connection timeout"
}
```

### حذف Outbound

```http
DELETE /api/outbounds/{outbound_id}
```

---

## 📊 System API

### وضعیت سیستم

```http
GET /api/system/health
```

**پاسخ**:
```json
{
  "status": "ok",
  "version": "0.2.0",
  "uptime_seconds": 86400,
  "services": {
    "vpn-manager": "active",
    "vpn-quota": "active",
    "xl2tpd": "active",
    "openvpn": "active",
    "wireguard": "active"
  },
  "database": {
    "status": "ok",
    "size_mb": 15.3
  }
}
```

### آمار کلی

```http
GET /api/system/stats
```

**پاسخ**:
```json
{
  "users": {
    "total": 25,
    "active": 20,
    "connected": 8
  },
  "inbounds": {
    "total": 3,
    "enabled": 3
  },
  "outbounds": {
    "total": 2,
    "enabled": 2
  },
  "traffic": {
    "today_gb": 125.5,
    "this_month_gb": 2340.2
  },
  "system": {
    "cpu_usage": 15.3,
    "memory_usage": 45.2,
    "disk_usage": 32.1
  }
}
```

### Backup دیتابیس

```http
POST /api/system/backup
```

**پاسخ**:
```json
{
  "backup_id": "backup_20261210_153045",
  "file_path": "/opt/vpn-manager/backup/vpn_20261210_153045.db",
  "size_bytes": 16052224,
  "created_at": "2026-12-10T15:30:45Z"
}
```

### لیست Backupها

```http
GET /api/system/backups
```

**پاسخ**:
```json
{
  "backups": [
    {
      "id": "backup_20261210_153045",
      "size_mb": 15.3,
      "created_at": "2026-12-10T15:30:45Z"
    },
    {
      "id": "backup_20261209_120000",
      "size_mb": 14.8,
      "created_at": "2026-12-09T12:00:00Z"
    }
  ]
}
```

### Restore از Backup

```http
POST /api/system/restore
Content-Type: application/json

{
  "backup_id": "backup_20261209_120000"
}
```

**توجه**: این عملیات سرویس را برای چند ثانیه متوقف می‌کند.

**پاسخ**:
```json
{
  "status": "success",
  "message": "Database restored from backup_20261209_120000",
  "restored_at": "2026-12-10T16:00:00Z"
}
```

### لاگ‌های سیستم

```http
GET /api/system/logs?lines=100&service=vpn-manager
```

**پارامترها**:
- `lines` (optional): تعداد خطوط (پیش‌فرض: 50)
- `service` (optional): نام سرویس (vpn-manager, vpn-quota, xl2tpd, etc.)

**پاسخ**:
```json
{
  "logs": [
    "2026-12-10 15:30:45 INFO: User user1 connected",
    "2026-12-10 15:31:12 INFO: Quota check completed",
    "2026-12-10 15:32:00 WARNING: User user5 exceeded quota"
  ],
  "lines_returned": 100
}
```

---

## 🔒 Security API

### تغییر رمز Admin

```http
PUT /api/auth/change-password
Content-Type: application/json

{
  "old_password": "current_password",
  "new_password": "new_secure_password"
}
```

**پاسخ**:
```json
{
  "message": "Password changed successfully"
}
```

### لیست Session های فعال

```http
GET /api/auth/sessions
```

**پاسخ**:
```json
{
  "sessions": [
    {
      "id": "session_abc123",
      "ip_address": "192.168.1.100",
      "user_agent": "Mozilla/5.0...",
      "created_at": "2026-12-10T14:00:00Z",
      "expires_at": "2026-12-11T14:00:00Z",
      "current": true
    }
  ]
}
```

### لغو Session

```http
DELETE /api/auth/sessions/{session_id}
```

---

## ❌ خطاها

### فرمت خطا

```json
{
  "error": {
    "code": "USER_NOT_FOUND",
    "message": "User with id 999 not found",
    "details": {}
  }
}
```

### کدهای HTTP

| کد | معنی | مثال |
|----|------|------|
| 200 | موفق | دریافت لیست کاربران |
| 201 | ایجاد شد | کاربر جدید ساخته شد |
| 400 | درخواست نامعتبر | فیلد الزامی وارد نشده |
| 401 | Unauthorized | Token نامعتبر یا منقضی |
| 403 | Forbidden | دسترسی رد شد |
| 404 | Not Found | کاربر یا resource پیدا نشد |
| 409 | Conflict | username تکراری |
| 500 | Server Error | خطای داخلی سرور |

### کدهای خطا

| کد | توضیحات |
|----|---------|
| `INVALID_CREDENTIALS` | نام کاربری یا رمز اشتباه |
| `TOKEN_EXPIRED` | Token منقضی شده |
| `USER_NOT_FOUND` | کاربر پیدا نشد |
| `USER_EXISTS` | نام کاربری تکراری است |
| `QUOTA_EXCEEDED` | کوتا تمام شده |
| `INVALID_INPUT` | ورودی نامعتبر |
| `SERVICE_ERROR` | خطا در سرویس VPN |
| `DATABASE_ERROR` | خطا در دیتابیس |

---

## 📝 مثال‌های کامل

### مثال 1: ایجاد کاربر و دریافت config

```bash
# 1. Login
TOKEN=$(curl -s -X POST http://localhost:8080/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"your_pass"}' \
  | jq -r '.access_token')

# 2. Create user
RESPONSE=$(curl -s -X POST http://localhost:8080/api/users \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "john",
    "password": "secure123",
    "quota_gb": 100,
    "inbound_type": "wireguard"
  }')

# 3. دریافت config
echo "$RESPONSE" | jq -r '.config.client_config' > john.conf

# 4. ارسال به کاربر
echo "Config file: john.conf"
```

### مثال 2: نمایش آمار کاربر

```bash
# دریافت لیست کاربران
curl -s -X GET http://localhost:8080/api/users \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.users[] | {username, used_gb, quota_gb, enabled}'
```

### مثال 3: غیرفعال کردن کاربران منقضی شده

```bash
# دریافت کاربران
USERS=$(curl -s -X GET http://localhost:8080/api/users \
  -H "Authorization: Bearer $TOKEN")

# غیرفعال کردن
echo "$USERS" | jq -r '.users[] | select(.expire_date < "2026-12-10") | .id' | while read ID; do
  curl -X PUT http://localhost:8080/api/users/$ID \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d '{"enabled": false}'
done
```

---

## 🔗 Swagger UI

پس از راه‌اندازی سرور، به آدرس زیر بروید:
```
http://YOUR_SERVER:8080/docs
```

در Swagger UI می‌توانید:
- تمام endpoint ها را ببینید
- مستقیماً API را تست کنید
- نمونه request/response ببینید

---

## 📞 پشتیبانی

اگر سوالی دارید:
- 📖 [Architecture docs](ARCHITECTURE.md)
- 🐛 [گزارش باگ](https://github.com/mjavadghanbari/vpn-manager/issues)
- 💬 [Discussions](https://github.com/mjavadghanbari/vpn-manager/discussions)
