# امنیت VPN Manager

## 🔒 معماری امنیتی

### اصول کلی

VPN Manager بر اساس اصل **Least Privilege** طراحی شده است:

```
┌─────────────────────────────────────┐
│  Web App (unprivileged)             │
│  - محدود به خواندن/نوشتن database  │
│  - نمی‌تواند مستقیم system را تغییر دهد │
└──────────────┬──────────────────────┘
               │
               │ فقط از طریق vpn-ctl
               ▼
┌─────────────────────────────────────┐
│  vpn-ctl Wrapper (validated)        │
│  - Whitelist commands                │
│  - Input validation با regex        │
│  - Logging تمام operations          │
└──────────────┬──────────────────────┘
               │
               │ فقط دستورات مجاز
               ▼
┌─────────────────────────────────────┐
│  System (root)                      │
└─────────────────────────────────────┘
```

---

## ⚠️ تهدیدات و راه‌حل‌ها

### 1. Command Injection

**تهدید**: کاربر مخرب می‌تواند دستورات shell را inject کند.

**مثال حمله**:
```bash
username="; rm -rf /"
```

**راه‌حل**:
- ✅ تمام ورودی‌ها با regex معتبر می‌شوند
- ✅ فقط کاراکترهای مجاز: `[a-zA-Z0-9_-]`
- ✅ استفاده از quoted arguments در bash
- ✅ هیچ ورودی کاربر مستقیماً در shell اجرا نمی‌شود

کد در `vpn-ctl.sh`:
```bash
validate_username() {
    if ! echo "$1" | grep -qE '^[a-zA-Z0-9_-]{3,32}$'; then
        error "Invalid username format"
    fi
}
```

### 2. SQL Injection

**تهدید**: حمله به database از طریق ورودی‌های نامعتبر.

**راه‌حل**:
- ✅ استفاده از **Parameterized Queries**
- ✅ Pydantic validation برای تمام ورودی‌ها
- ✅ هیچ string concatenation در SQL queries نداریم

مثال کد امن:
```python
# ✅ درست
cursor.execute(
    "SELECT * FROM users WHERE username = ?", 
    (username,)
)

# ❌ غلط (vulnerable)
cursor.execute(
    f"SELECT * FROM users WHERE username = '{username}'"
)
```

### 3. Authentication Bypass

**تهدید**: دسترسی غیرمجاز به پنل مدیریت.

**راه‌حل**:
- ✅ JWT tokens با expiration
- ✅ Password hashing با bcrypt (cost factor 12)
- ✅ Session management
- ✅ Rate limiting برای login attempts

```python
# Password hashing
from passlib.context import CryptContext
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

hashed = pwd_context.hash(password)
verified = pwd_context.verify(plain_password, hashed)
```

### 4. Man-in-the-Middle (MITM)

**تهدید**: رهگیری ترافیک بین کاربر و پنل.

**راه‌حل**:
- ⚠️ **پیش‌فرض HTTP است** (برای سادگی نصب)
- ✅ توصیه قوی: استفاده از Nginx + Let's Encrypt
- ✅ راهنمای HTTPS در [INSTALLATION.md](INSTALLATION.md)

**نصب HTTPS**:
```bash
sudo apt install nginx certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

### 5. Privilege Escalation

**تهدید**: دسترسی web app به root privileges.

**راه‌حل**:
- ✅ Web app با کاربر `vpnmgr` اجرا می‌شود (unprivileged)
- ✅ فقط یک دستور sudo مجاز: `/usr/local/bin/vpn-ctl`
- ✅ vpn-ctl تمام ورودی‌ها را validate می‌کند
- ✅ Whitelist برای دستورات مجاز

Sudoers config:
```
vpnmgr ALL=(root) NOPASSWD: /usr/local/bin/vpn-ctl
```

### 6. Data Exposure

**تهدید**: افشای اطلاعات حساس (passwords, keys).

**راه‌حل**:
- ✅ Database فایل در `/opt/vpn-manager/data/` (chmod 700)
- ✅ Credentials در `.admin_credentials` (chmod 600)
- ✅ Private keys در `/opt/vpn-manager/data/wireguard-keys/` (chmod 600)
- ✅ `.gitignore` شامل تمام فایل‌های حساس
- ✅ Passwords هیچ‌وقت در logs ذخیره نمی‌شوند

### 7. DoS (Denial of Service)

**تهدید**: مصرف بیش از حد منابع سرور.

**راه‌حل**:
- ✅ Rate limiting در API endpoints
- ✅ Connection limits در VPN services
- ✅ Quota enforcement (جلوگیری از مصرف نامحدود)
- ⚠️ DDoS protection نیاز به Cloudflare/CDN دارد

---

## 🛡️ توصیه‌های امنیتی

### Production Checklist

قبل از استفاده در production:

#### 1. تغییر رمزهای پیش‌فرض
```bash
# تغییر رمز admin
curl -X PUT http://localhost:8080/api/auth/change-password \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"old_password":"...","new_password":"..."}'
```

#### 2. فعال کردن HTTPS
```bash
sudo apt install nginx certbot python3-certbot-nginx
sudo certbot --nginx -d vpn.yourdomain.com
```

#### 3. فایروال سخت‌گیرانه
```bash
# فقط پورت‌های لازم
sudo ufw default deny incoming
sudo ufw default allow outgoing

# پنل مدیریت فقط از IP خاص
sudo ufw allow from YOUR_ADMIN_IP to any port 8080

# پورت‌های VPN
sudo ufw allow 51820/udp  # WireGuard
sudo ufw allow 1194/udp   # OpenVPN
sudo ufw allow 1701/udp   # L2TP

sudo ufw enable
```

#### 4. محدود کردن SSH
```bash
# تغییر پورت SSH
sudo nano /etc/ssh/sshd_config
# Port 2222

# غیرفعال کردن root login
PermitRootLogin no

# فقط key-based authentication
PasswordAuthentication no

sudo systemctl restart sshd
```

#### 5. نصب Fail2Ban
```bash
sudo apt install fail2ban

# تنظیمات برای SSH
sudo nano /etc/fail2ban/jail.local
```

```ini
[sshd]
enabled = true
port = 2222
maxretry = 3
bantime = 3600
```

#### 6. Backup خودکار
```bash
# Cron job برای backup روزانه
sudo crontab -e

# هر شب ساعت 3
0 3 * * * /opt/vpn-manager/scripts/backup.sh
```

#### 7. Monitoring و Logging
```bash
# نصب monitoring tools
sudo apt install htop iotop iftop

# مشاهده logs
sudo journalctl -u vpn-manager -f
```

#### 8. به‌روزرسانی منظم
```bash
# هر هفته
sudo apt update && sudo apt upgrade -y
```

---

## 🔐 پروتکل‌های VPN

### L2TP (بدون IPsec)

⚠️ **هشدار امنیتی**: این حالت رمزنگاری ندارد!

**زمان استفاده**:
- شبکه‌های داخلی (LAN)
- محیط‌های تست
- زمانی که سرعت مهم‌تر از امنیت است

**توصیه**: برای production از WireGuard استفاده کنید.

### OpenVPN (cipher none)

⚠️ **هشدار امنیتی**: بدون رمزنگاری!

**زمان استفاده**:
- سرعت بالا در شبکه‌های مطمئن
- Double VPN (رمزنگاری در لایه دیگر)

**گزینه امن‌تر**:
```json
{
  "cipher": "AES-256-GCM"
}
```

### WireGuard

✅ **توصیه می‌شود**: امن‌ترین و سریع‌ترین

**ویژگی‌ها**:
- رمزنگاری قوی (ChaCha20, Curve25519)
- سرعت بالا (kernel-level)
- کد کمتر = کمتر vulnerable

---

## 🚨 مدیریت حوادث امنیتی

### در صورت Compromise شدن سرور

#### 1. قطع فوری اتصالات
```bash
# Stop همه سرویس‌ها
sudo systemctl stop vpn-manager
sudo systemctl stop xl2tpd@*
sudo systemctl stop openvpn@*
sudo systemctl stop wg-quick@*

# قطع فایروال
sudo ufw enable
sudo ufw default deny incoming
```

#### 2. Backup گرفتن
```bash
# Backup database و configs
sudo tar -czf /backup/emergency-$(date +%s).tar.gz \
  /opt/vpn-manager/ \
  /etc/xl2tpd/ \
  /etc/openvpn/ \
  /etc/wireguard/
```

#### 3. بررسی Logs
```bash
# بررسی login های مشکوک
sudo journalctl -u vpn-manager --since "1 hour ago"

# بررسی اتصالات فعلی
sudo ss -tunap

# بررسی processes مشکوک
sudo ps aux | grep -v grep
```

#### 4. تغییر تمام Credentials
```bash
# تغییر رمز admin
# تغییر کلیدهای VPN
# تغییر کلیدهای SSH
```

#### 5. Reinstall در صورت لزوم
```bash
# پاک کردن کامل
sudo bash /opt/vpn-manager/uninstall.sh

# نصب مجدد
sudo bash install.sh
```

---

## 📋 Audit Log

تمام عملیات حساس log می‌شوند:

### مکان Logs
```
/var/log/vpn-manager/app.log       # Application logs
/var/log/vpn-manager/quota.log     # Quota enforcement
/var/log/vpn-manager/vpn-ctl.log   # Privileged operations
```

### نمونه Log
```
2026-12-10 15:30:45 INFO [vpn-ctl] User admin executed: add-iptables-rule user=john mark=0x101
2026-12-10 15:31:12 INFO [quota] User john quota check: used=25GB quota=50GB
2026-12-10 15:35:00 WARNING [quota] User alice exceeded quota: used=51GB quota=50GB
2026-12-10 15:35:01 INFO [vpn-ctl] User alice disabled due to quota
```

### بررسی منظم Logs
```bash
# هشدارها و خطاها در ۲۴ ساعت گذشته
sudo journalctl -u vpn-manager --since "24 hours ago" -p warning

# عملیات مشکوک
sudo grep -i "failed\|error\|unauthorized" /var/log/vpn-manager/*.log
```

---

## 🔍 تست امنیت

### 1. Port Scanning
```bash
# از یک سرور دیگر
nmap -sV YOUR_SERVER_IP

# تنها پورت‌های VPN و پنل باید باز باشند
```

### 2. تست Authentication
```bash
# تلاش برای login با credentials نادرست
for i in {1..10}; do
  curl -X POST http://localhost:8080/api/auth/login \
    -d '{"username":"admin","password":"wrong"}'
done

# باید rate limited شود
```

### 3. تست Privilege Escalation
```bash
# تلاش برای اجرای دستور غیرمجاز
sudo -u vpnmgr sudo rm -rf /etc

# باید خطا دهد
```

### 4. تست Input Validation
```bash
# تلاش برای command injection
curl -X POST http://localhost:8080/api/users \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"username":"test; rm -rf /","password":"test123"}'

# باید validation error برگرداند
```

---

## 📞 گزارش آسیب‌پذیری

اگر مشکل امنیتی پیدا کردید:

1. **گزارش نکنید در Issues عمومی**
2. ایمیل بفرستید به: security@yourdomain.com
3. اطلاعات لازم:
   - توضیح مشکل
   - مراحل reproduce کردن
   - تاثیر احتمالی
   - راه‌حل پیشنهادی (اگر دارید)

ما ظرف 48 ساعت پاسخ می‌دهیم.

---

## ✅ خلاصه

| مورد | وضعیت | توضیحات |
|------|-------|---------|
| Privilege Separation | ✅ | Web app unprivileged |
| Input Validation | ✅ | Regex + Pydantic |
| SQL Injection | ✅ | Parameterized queries |
| Password Security | ✅ | bcrypt hashing |
| HTTPS | ⚠️ | نیاز به تنظیم دستی |
| Rate Limiting | ✅ | برای API endpoints |
| Audit Logging | ✅ | تمام عملیات حساس |
| Backup/Restore | ✅ | خودکار و دستی |

---

**نکته مهم**: هیچ سیستمی 100% امن نیست. این اقدامات ریسک را کاهش می‌دهند اما نمی‌توانند آن را صفر کنند. امنیت یک فرآیند مداوم است.
