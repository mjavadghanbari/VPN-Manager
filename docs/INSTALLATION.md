# راهنمای نصب VPN Manager

## 🔧 پیش‌نیازها

### سیستم عامل
- **Ubuntu 24.04 LTS** (تست و توصیه شده)
- دسترسی SSH با کاربر root یا sudo
- حداقل 1GB RAM
- حداقل 10GB فضای خالی دیسک
- آدرس IP عمومی (برای سرور VPN)

### نرم‌افزارها
تمام وابستگی‌ها به صورت خودکار نصب می‌شوند:
- Python 3.12+
- xl2tpd (L2TP)
- strongswan (IPsec)
- openvpn
- wireguard
- iptables
- iproute2

---

## 📥 نصب خودکار (توصیه می‌شود)

### مرحله 1: دانلود

```bash
# دانلود از GitHub
git clone https://github.com/mjavadghanbari/vpn-manager.git
cd vpn-manager
```

### مرحله 2: اجرای اسکریپت نصب

```bash
# اجرا با دسترسی root
sudo bash install.sh
```

اسکریپت نصب به صورت خودکار این کارها را انجام می‌دهد:
1. ✅ نصب بسته‌های سیستمی
2. ✅ ایجاد کاربر `vpnmgr`
3. ✅ نصب Python dependencies
4. ✅ ایجاد دایرکتوری‌ها و تنظیم permissions
5. ✅ راه‌اندازی دیتابیس SQLite
6. ✅ کپی فایل‌های برنامه به `/opt/vpn-manager/`
7. ✅ تنظیم sudoers برای vpn-ctl
8. ✅ ایجاد و راه‌اندازی systemd services
9. ✅ تنظیم فایروال (ufw)
10. ✅ ایجاد کاربر admin اولیه

### مرحله 3: دریافت اطلاعات ورود

پس از نصب موفق، اطلاعات ورود به پنل را مشاهده کنید:

```bash
sudo cat /opt/vpn-manager/data/.admin_credentials
```

خروجی:
```
Admin Username: admin
Admin Password: [رمز تصادفی]
Panel URL: http://YOUR_SERVER_IP:8080
```

### مرحله 4: ورود به پنل

مرورگر را باز کنید و به آدرس زیر بروید:
```
http://YOUR_SERVER_IP:8080
```

با username و password دریافت شده وارد شوید.

---

## 🔍 بررسی وضعیت

### بررسی سرویس‌ها

```bash
# وضعیت سرویس اصلی
sudo systemctl status vpn-manager

# وضعیت سرویس محاسبه کوتا
sudo systemctl status vpn-quota.timer
sudo systemctl status vpn-quota.service

# لاگ‌های برنامه
sudo journalctl -u vpn-manager -f
sudo journalctl -u vpn-quota -f
```

### تست دسترسی به API

```bash
curl http://localhost:8080/health
# خروجی: {"status": "ok"}
```

---

## ⚙️ تنظیمات پیشرفته

### تغییر پورت پنل

فایل را ویرایش کنید:
```bash
sudo nano /opt/vpn-manager/.env
```

تغییر دهید:
```
PORT=8080  # به پورت دلخواه تغییر دهید
```

سپس سرویس را restart کنید:
```bash
sudo systemctl restart vpn-manager
```

### تغییر رمز admin

```bash
# از طریق API (بعد از Phase 3)
curl -X PUT http://localhost:8080/api/admin/password \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"old_password": "...", "new_password": "..."}'
```

### فعال‌سازی HTTPS

برای استفاده در production، توصیه می‌شود از Nginx + Let's Encrypt استفاده کنید:

```bash
# نصب Nginx
sudo apt install nginx certbot python3-certbot-nginx

# دریافت SSL certificate
sudo certbot --nginx -d your-domain.com

# تنظیمات Nginx
sudo nano /etc/nginx/sites-available/vpn-manager
```

نمونه config:
```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl;
    server_name your-domain.com;
    
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## 🔥 تنظیمات فایروال

### پورت‌های مورد نیاز

| سرویس | پورت | پروتکل | توضیحات |
|-------|------|--------|---------|
| Web Panel | 8080 | TCP | رابط مدیریتی |
| L2TP | 1701 | UDP | اتصال L2TP |
| OpenVPN | 1194 | UDP/TCP | اتصال OpenVPN |
| WireGuard | 51820 | UDP | اتصال WireGuard |
| IPsec (اختیاری) | 500, 4500 | UDP | برای L2TP/IPsec |

### فعال‌سازی پورت‌ها در UFW

```bash
# پنل مدیریت (فقط از IP خاص)
sudo ufw allow from YOUR_ADMIN_IP to any port 8080

# یا دسترسی عمومی (توصیه نمی‌شود)
sudo ufw allow 8080/tcp

# پورت‌های VPN
sudo ufw allow 1701/udp    # L2TP
sudo ufw allow 1194/udp    # OpenVPN
sudo ufw allow 51820/udp   # WireGuard

# فعال کردن UFW
sudo ufw enable
```

---

## 🗄️ Backup و Restore

### Backup گرفتن

```bash
# Backup دیتابیس
sudo cp /opt/vpn-manager/data/vpn.db /backup/vpn-$(date +%Y%m%d).db

# Backup تنظیمات VPN
sudo tar -czf /backup/vpn-configs-$(date +%Y%m%d).tar.gz \
  /etc/xl2tpd/ \
  /etc/openvpn/ \
  /etc/wireguard/ \
  /opt/vpn-manager/data/

# Backup iptables
sudo iptables-save > /backup/iptables-$(date +%Y%m%d).rules
```

### Restore کردن

```bash
# Restore دیتابیس
sudo systemctl stop vpn-manager
sudo cp /backup/vpn-20261210.db /opt/vpn-manager/data/vpn.db
sudo systemctl start vpn-manager

# Restore iptables
sudo iptables-restore < /backup/iptables-20261210.rules
```

---

## 🔄 به‌روزرسانی

### آپدیت از GitHub

```bash
cd vpn-manager
git pull origin main

# اگر فایل‌های پایتون تغییر کرده‌اند:
sudo systemctl restart vpn-manager
sudo systemctl restart vpn-quota
```

---

## 🐛 عیب‌یابی

### مشکل: سرویس start نمی‌شود

```bash
# بررسی لاگ‌ها
sudo journalctl -u vpn-manager -n 50

# بررسی permissions
ls -la /opt/vpn-manager/
# باید مالک vpnmgr باشد

# تست دستی
sudo -u vpnmgr /opt/vpn-manager/venv/bin/python -m app.main
```

### مشکل: دیتابیس قفل است

```bash
# بستن اتصالات
sudo systemctl stop vpn-manager
sudo systemctl stop vpn-quota

# پاک کردن lock files
sudo rm -f /opt/vpn-manager/data/vpn.db-shm
sudo rm -f /opt/vpn-manager/data/vpn.db-wal

# شروع مجدد
sudo systemctl start vpn-manager
```

### مشکل: کاربران نمی‌توانند وصل شوند

```bash
# بررسی وضعیت سرویس‌های VPN
sudo systemctl status xl2tpd@*
sudo systemctl status openvpn@*
sudo wg show

# بررسی فایروال
sudo iptables -L -n -v
sudo ufw status verbose

# بررسی routing
ip rule show
ip route show table 100
```

### مشکل: محاسبه کوتا کار نمی‌کند

```bash
# بررسی timer
sudo systemctl status vpn-quota.timer

# اجرای دستی برای تست
sudo -u vpnmgr /opt/vpn-manager/venv/bin/python \
  /opt/vpn-manager/scripts/quota-daemon.py --once

# بررسی لاگ
sudo journalctl -u vpn-quota -n 50
```

---

## 🔐 نکات امنیتی

### 1. تغییر رمز پیش‌فرض
بلافاصله پس از نصب، رمز admin را تغییر دهید.

### 2. محدود کردن دسترسی به پنل
فقط از IP های مشخص اجازه دسترسی بدهید:
```bash
sudo ufw delete allow 8080/tcp
sudo ufw allow from YOUR_IP to any port 8080
```

### 3. استفاده از HTTPS
برای production حتماً SSL فعال کنید.

### 4. Backup منظم
یک cron job برای backup روزانه بسازید:
```bash
sudo crontab -e

# هر شب ساعت 2
0 2 * * * /path/to/backup-script.sh
```

### 5. به‌روزرسانی سیستم
```bash
sudo apt update && sudo apt upgrade -y
```

---

## 📞 دریافت کمک

اگر مشکلی در نصب دارید:
1. 🐛 [Issue باز کنید](https://github.com/mjavadghanbari/vpn-manager/issues)
2. 💬 [Discussion شروع کنید](https://github.com/mjavadghanbari/vpn-manager/discussions)
3. 📖 [مستندات بیشتر](../README.md)

---

## ✅ چک‌لیست نصب موفق

- [ ] اسکریپت نصب بدون خطا اجرا شد
- [ ] سرویس vpn-manager فعال است
- [ ] سرویس vpn-quota.timer فعال است
- [ ] می‌توانم به http://SERVER_IP:8080 دسترسی داشته باشم
- [ ] با admin وارد پنل شدم
- [ ] رمز admin را تغییر دادم
- [ ] فایروال تنظیم شده است
- [ ] Backup اولیه گرفته شده است

---

**تبریک! نصب با موفقیت انجام شد 🎉**

بعد از نصب، به [مستندات API](API.md) مراجعه کنید تا با کار با سیستم آشنا شوید.
