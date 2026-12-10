# راهنمای ساختار پروژه VPN Manager

## 📁 ساختار کامل دایرکتوری

```
vpn-manager/
│
├── README.md                          # توضیحات اصلی پروژه
├── LICENSE                            # مجوز استفاده
├── .gitignore                         # فایل‌های نادیده گرفته شده
├── requirements.txt                   # وابستگی‌های Python
├── install.sh                         # اسکریپت نصب خودکار
│
├── app/                               # برنامه اصلی
│   ├── __init__.py
│   ├── main.py                        # FastAPI application (Phase 3)
│   ├── config.py                      # تنظیمات
│   ├── models.py                      # Pydantic models
│   ├── db.py                          # لایه دیتابیس SQLite
│   │
│   ├── routers/                       # API endpoints (Phase 3)
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── users.py
│   │   ├── inbounds.py
│   │   ├── outbounds.py
│   │   └── system.py
│   │
│   ├── services/                      # ماژول‌های VPN
│   │   ├── __init__.py
│   │   ├── routing.py                 # مدیریت routing
│   │   ├── accounting.py              # محاسبه کوتا
│   │   ├── l2tp.py                    # سرویس L2TP
│   │   ├── openvpn.py                 # سرویس OpenVPN
│   │   └── wireguard.py               # سرویس WireGuard
│   │
│   ├── templates/                     # قالب‌های HTML
│   │   └── panel.html                 # رابط کاربری فارسی
│   │
│   └── static/                        # فایل‌های استاتیک
│       ├── css/
│       │   └── style.css
│       ├── js/
│       │   └── app.js
│       └── img/
│           └── logo.png
│
├── scripts/                           # اسکریپت‌های کمکی
│   ├── vpn-ctl.sh                     # Privileged wrapper
│   └── quota-daemon.py                # Daemon محاسبه کوتا
│
├── systemd/                           # فایل‌های systemd
│   ├── vpn-manager.service
│   ├── vpn-quota.service
│   └── vpn-quota.timer
│
├── docs/                              # مستندات
│   ├── INSTALLATION.md                # راهنمای نصب
│   ├── API.md                         # مستندات API
│   ├── ARCHITECTURE.md                # معماری سیستم
│   ├── SECURITY.md                    # نکات امنیتی
│   └── screenshots/                   # تصاویر رابط کاربری
│
├── tests/                             # تست‌ها
│   ├── __init__.py
│   ├── test_routing.py
│   ├── test_accounting.py
│   ├── test_l2tp.py
│   ├── test_openvpn.py
│   └── test_wireguard.py
│
└── examples/                          # مثال‌های استفاده
    ├── client-configs/
    │   ├── l2tp-windows.txt
    │   ├── openvpn-sample.ovpn
    │   └── wireguard-sample.conf
    └── api-examples.sh
```

---

## 🔧 فایل‌های اصلی که باید بسازید

### 1. README.md (ریشه پروژه)
```markdown
# VPN Manager - مدیریت VPN چند پروتکله

🇮🇷 پنل مدیریت VPN با پشتیبانی از L2TP، OpenVPN و WireGuard

## ویژگی‌ها
- ✅ مدیریت کاربران با کوتا و تاریخ انقضا
- ✅ پشتیبانی از L2TP، OpenVPN، WireGuard
- ✅ مسیریابی پیشرفته با چند خروجی
- ✅ رابط کاربری فارسی
- ✅ نصب آسان با یک دستور

## نصب سریع

\`\`\`bash
git clone https://github.com/mjavadghanbari/vpn-manager.git
cd vpn-manager
sudo bash install.sh
\`\`\`

## پیش‌نیازها
- Ubuntu 24.04 LTS
- دسترسی root
- پورت 8080 آزاد

## مستندات
- [راهنمای نصب](docs/INSTALLATION.md)
- [مستندات API](docs/API.md)
- [معماری](docs/ARCHITECTURE.md)

## لایسنس
MIT License
```

### 2. .gitignore
```
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
ENV/
*.egg-info/
dist/
build/

# Database
*.db
*.db-shm
*.db-wal
*.sqlite
*.sqlite3

# Logs
*.log
logs/
*.out

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# OS
.DS_Store
Thumbs.db

# Project specific
data/
backup/
.admin_credentials
*.key
*.pem
*.ovpn
*.conf

# Sensitive
*.secret
*.password
chap-secrets
```

### 3. requirements.txt
```
fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.5.0
python-multipart==0.0.6
jinja2==3.1.2
aiosqlite==0.19.0
bcrypt==4.1.1
python-jose[cryptography]==3.3.0
passlib==1.7.4
```

### 4. LICENSE
```
MIT License

Copyright (c) 2026 [Your Name]

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction...
```

---

## 📝 مستندات اضافی

### docs/INSTALLATION.md
```markdown
# راهنمای نصب VPN Manager

## مراحل نصب

### 1. دانلود
\`\`\`bash
git clone https://github.com/mjavadghanbari/vpn-manager.git
cd vpn-manager
\`\`\`

### 2. نصب
\`\`\`bash
sudo bash install.sh
\`\`\`

### 3. دسترسی به پنل
http://YOUR_SERVER_IP:8080

اطلاعات ورود در فایل:
\`\`\`bash
cat /opt/vpn-manager/data/.admin_credentials
\`\`\`

## تنظیمات پیشرفته
...
```

### docs/API.md
```markdown
# مستندات API

## Authentication
تمام درخواست‌ها نیاز به Bearer token دارند.

## Endpoints

### Users
- GET /api/users - لیست کاربران
- POST /api/users - ایجاد کاربر
- PUT /api/users/{id} - ویرایش
- DELETE /api/users/{id} - حذف

### Inbounds
- GET /api/inbounds - لیست inbound ها
- POST /api/inbounds - ایجاد inbound
...
```

---

## 🎯 دستورات برای آماده‌سازی

### کپی فایل‌های موجود به ساختار صحیح:

```bash
cd /mnt/data/vpn-manager

# ایجاد دایرکتوری‌های مورد نیاز
mkdir -p docs tests examples/client-configs app/routers app/static/{css,js,img}

# فایل‌های موجود در جای خودشان هستند:
# ✅ app/models.py
# ✅ app/db.py
# ✅ app/services/*.py
# ✅ scripts/vpn-ctl.sh
# ✅ install.sh

# فایل‌هایی که باید اضافه شوند (Phase 3):
# - app/main.py
# - app/config.py
# - app/routers/*.py
# - app/templates/panel.html
# - app/static/css/style.css
# - app/static/js/app.js
```

---

## 📦 آماده‌سازی برای GitHub

### مرحله 1: ایجاد فایل‌های اساسی

```bash
cd /mnt/data/vpn-manager

# .gitignore
cat > .gitignore << 'EOF'
__pycache__/
*.pyc
*.db
*.log
venv/
data/
backup/
.admin_credentials
*.key
*.secret
EOF

# requirements.txt
cat > requirements.txt << 'EOF'
fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.5.0
python-multipart==0.0.6
jinja2==3.1.2
aiosqlite==0.19.0
bcrypt==4.1.1
python-jose[cryptography]==3.3.0
EOF

# README.md ساده
cat > README.md << 'EOF'
# VPN Manager

پنل مدیریت VPN با پشتیبانی L2TP، OpenVPN، WireGuard

## نصب
\`\`\`bash
sudo bash install.sh
\`\`\`

مستندات کامل در حال تکمیل است.
EOF
```

### مرحله 2: بررسی فایل‌ها

```bash
# لیست فایل‌های موجود
find . -type f -name "*.py" -o -name "*.sh" -o -name "*.md"
```

### مرحله 3: Git init و commit اول

```bash
git init
git add .
git commit -m "Initial commit: Phase 1 & 2 complete (infrastructure + VPN services)"
```

### مرحله 4: اتصال به GitHub

```bash
# روی GitHub یک repository جدید بسازید، سپس:
git remote add origin https://github.com/mjavadghanbari/vpn-manager.git
git branch -M main
git push -u origin main
```

---

## 🏷️ Tag کردن نسخه‌ها

```bash
# Phase 2 complete
git tag -a v0.2.0 -m "Phase 2: VPN services complete"
git push origin v0.2.0

# بعد از Phase 3
git tag -a v0.3.0 -m "Phase 3: API and Web UI"
git push origin v0.3.0
```

---

## 📊 چک‌لیست قبل از آپلود

### فایل‌های اجباری:
- [x] README.md - توضیحات پروژه
- [x] LICENSE - مجوز استفاده
- [x] .gitignore - فایل‌های نادیده گرفته شده
- [x] requirements.txt - وابستگی‌ها
- [x] install.sh - اسکریپت نصب

### کد اصلی:
- [x] app/models.py
- [x] app/db.py
- [x] app/services/*.py (5 فایل)
- [x] scripts/vpn-ctl.sh
- [ ] app/main.py (Phase 3)
- [ ] app/routers/*.py (Phase 3)
- [ ] app/templates/panel.html (Phase 3)

### مستندات:
- [ ] docs/INSTALLATION.md
- [ ] docs/ARCHITECTURE.md
- [ ] docs/API.md
- [x] PHASE2_COMPLETE.md (وضعیت پروژه)

### تست:
- [ ] tests/*.py

---

## 🌟 نکات مهم

### 1. فایل‌های حساس را commit نکنید:
- ❌ `.admin_credentials`
- ❌ `*.key`, `*.pem`
- ❌ `chap-secrets`
- ❌ فایل‌های database (*.db)
- ✅ همه در `.gitignore` هستند

### 2. README خوب بنویسید:
- توضیح کوتاه (1-2 خط)
- لیست ویژگی‌ها
- دستور نصب سریع
- لینک به مستندات
- اسکرین‌شات (اختیاری)

### 3. Issues و Projects:
بعد از آپلود، می‌توانید:
- Issue برای هر Phase باز کنید
- Project board بسازید
- Roadmap مشخص کنید

### 4. GitHub Actions (اختیاری):
می‌توانید CI/CD اضافه کنید:
```yaml
# .github/workflows/test.yml
name: Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v3
      - name: Run tests
        run: pytest tests/
```

---

## 📸 اسکرین‌شات

بعد از تکمیل Phase 3، اسکرین‌شات‌های زیر را اضافه کنید:

```
docs/screenshots/
├── login.png          # صفحه ورود
├── dashboard.png      # داشبورد
├── users.png          # لیست کاربران
├── inbounds.png       # تنظیمات inbound
└── outbounds.png      # تنظیمات outbound
```

---

## 🚀 مراحل آپلود نهایی

```bash
# 1. بررسی وضعیت
git status

# 2. اضافه کردن فایل‌های جدید
git add .

# 3. Commit
git commit -m "Add documentation and project structure"

# 4. Push
git push origin main

# 5. Release (اختیاری)
# روی GitHub به Releases بروید و v0.2.0 را منتشر کنید
```

---

## ✅ نتیجه نهایی

بعد از آپلود، repository شما شامل موارد زیر خواهد بود:

1. **کد کامل Phase 1 & 2** (آماده است)
2. **مستندات اولیه** (در حال تکمیل)
3. **اسکریپت نصب خودکار**
4. **ساختار منظم و حرفه‌ای**
5. **آماده برای contribution**

**URL نمونه:** `https://github.com/mjavadghanbari/vpn-manager`

---

آیا می‌خواهید الان فایل‌های باقی‌مانده (README، LICENSE، ...) را بسازم؟
