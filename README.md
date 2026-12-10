# VPN Manager 🔐

> پنل مدیریت VPN چند پروتکله با رابط کاربری وب فارسی

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![Ubuntu 24.04](https://img.shields.io/badge/ubuntu-24.04-orange.svg)](https://ubuntu.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green.svg)](https://fastapi.tiangolo.com/)

## 📋 معرفی

یک پنل مدیریت VPN کامل و حرفه‌ای برای سرورهای Ubuntu 24.04 با **رابط کاربری وب** که از سه پروتکل محبوب پشتیبانی می‌کند:
- **WireGuard** - سریع‌ترین و مدرن‌ترین (1+ Gbps)
- **OpenVPN** - انعطاف‌پذیر با cipher-none (200-300 Mbps)
- **L2TP** - سازگاری عالی با Windows و موبایل (~100 Mbps)

## ✨ ویژگی‌های کلیدی

### 🎯 مدیریت کاربران
- ✅ ایجاد و ویرایش کاربران از رابط وب
- ✅ کوتای ترافیک (GB) با اعمال خودکار
- ✅ تاریخ انقضای حساب
- ✅ محدودیت سرعت (Mbps) با iptables
- ✅ غیرفعال‌سازی خودکار پس از اتمام کوتا
- ✅ نمایش آمار مصرف real-time
- ✅ دریافت فایل پیکربندی WireGuard از پنل
- ✅ ریست کوتا با یک کلیک

### 🔌 پروتکل‌های پشتیبانی شده (Inbounds)
- 🔵 **L2TP**: اتصال ساده از ویندوز و موبایل
- 🟢 **OpenVPN**: حالت cipher-none برای سرعت بالا
- 🟣 **WireGuard**: بهترین عملکرد و امنیت (توصیه می‌شود)
- ⚡ راه‌اندازی و مدیریت کامل از رابط وب
- 🔄 قابلیت enable/disable و restart بدون SSH

### 🚀 مسیریابی پیشرفته (Outbounds)
- 📡 تعریف چندین تونل خروجی از رابط وب
- 🎯 اختصاص اولویت به هر outbound
- 🔀 Policy routing خودکار با iptables marks
- 🧪 تست اتصال (connectivity check) داخل پنل
- 💾 Backup/Restore خودکار برای iptables

### 💻 رابط کاربری وب
- 🇮🇷 **کاملاً فارسی** با پشتیبانی RTL
- 📱 **Responsive**: موبایل، تبلت، دسکتاپ
- 🎨 **طراحی مدرن**: بدون نیاز به دانش فنی
- ⚡ **Single Page Application**: بدون reload صفحه
- 🔐 **JWT Authentication**: امنیت بالا
- 📊 **داشبورد real-time**: آمار لحظه‌ای سیستم
- 🔔 **Toast Notifications**: بازخورد فوری عملیات
- 🎯 **Zero Dependencies**: Vanilla JavaScript (بدون React/Vue)

## 🚀 نصب سریع

### پیش‌نیازها
- Ubuntu 24.04 LTS (تست شده)
- دسترسی root
- پورت 8080 آزاد برای وب پنل
- حداقل 1GB RAM
- اتصال اینترنت پایدار

### دستور نصب

**نصب تک‌خطی** (پیشنهادی):
```bash
curl -fsSL https://raw.githubusercontent.com/mjavadghanbari/vpn-manager/main/install.sh -o /tmp/vpn-install.sh && sudo bash /tmp/vpn-install.sh
```

**نصب دستی**:
```bash
git clone https://github.com/mjavadghanbari/vpn-manager.git
cd vpn-manager
sudo bash install.sh
```

در پایان نصب، رمز عبور `admin` به‌صورت خودکار ساخته می‌شود و در فایل
`/opt/vpn-manager/data/.admin_credentials` ذخیره می‌گردد.

### دسترسی به پنل
پس از نصب موفق، به آدرس زیر مراجعه کنید:
```
http://YOUR_SERVER_IP:8080/
```

**اطلاعات ورود پیش‌فرض**:
- نام کاربری: `admin`
- رمز عبور: (در فایل `/opt/vpn-manager/data/.admin_credentials`)

> **نکته امنیتی**: برای production حتماً از HTTPS استفاده کنید (راهنما در [INSTALLATION.md](docs/INSTALLATION.md))

## 📖 مستندات

### راهنماهای اصلی
- [📘 راهنمای نصب کامل](docs/INSTALLATION.md) - نصب گام‌به‌گام و پیکربندی
- [🏗️ معماری سیستم](docs/ARCHITECTURE.md) - طراحی و جریان داده
- [🔒 راهنمای امنیت](docs/SECURITY.md) - تهدیدات و اقدامات
- [🔌 مستندات API](docs/API.md) - تمام endpoints و examples
- [💻 راهنمای رابط کاربری](docs/WEB_UI.md) - استفاده از پنل وب

### وضعیت توسعه
- [✅ Phase 1 Complete](docs/INSTALLATION.md) - Infrastructure & Database
- [✅ Phase 2 Complete](PHASE2_COMPLETE.md) - VPN Services
- [✅ Phase 3 Complete](PHASE3_COMPLETE.md) - **Web API & UI**

## 🏗️ معماری

```
┌──────────────────────────────────────────────────┐
│           Browser (User Interface)               │
│    HTML + CSS + Vanilla JavaScript (Persian)     │
└───────────────────┬──────────────────────────────┘
                    │ HTTPS (JWT Auth)
                    ▼
┌──────────────────────────────────────────────────┐
│       FastAPI Web Panel (Port 8080)              │
│  ┌──────────────┐  ┌──────────────────────────┐ │
│  │  Web UI      │  │    REST API              │ │
│  │  (Static)    │  │  • /api/users            │ │
│  └──────────────┘  │  • /api/inbounds         │ │
│                    │  • /api/outbounds        │ │
│                    │  • /api/system           │ │
│                    └──────────────────────────┘ │
└───────────────────┬──────────────────────────────┘
                    │
        ┌───────────┴───────────┐
        │                       │
        ▼                       ▼
┌──────────────┐      ┌──────────────────┐
│VPN Services  │      │  Routing Engine  │
│              │      │                  │
│ • L2TP       │◄─────┤ • iptables rules │
│ • OpenVPN    │      │ • ip rule/route  │
│ • WireGuard  │      │ • Quota check    │
└──────────────┘      │ • Speed limit    │
                      └──────────────────┘
                             │
                 ┌───────────┴───────────┐
                 ▼                       ▼
          ┌────────────┐         ┌──────────────┐
          │  SQLite DB │         │ vpn-ctl.sh   │
          │  (WAL mode)│         │ (sudoers)    │
          └────────────┘         └──────────────┘
                                        │
                                        ▼
                                 ┌─────────────┐
                                 │   Kernel    │
                                 │  + systemd  │
                                 └─────────────┘
```

## 🔧 ساختار پروژه

```
vpn-manager/
├── app/
│   ├── __init__.py
│   ├── config.py          # Settings & environment variables
│   ├── models.py          # Pydantic models (Phase 1)
│   ├── db.py              # SQLite database layer (Phase 1)
│   ├── main.py            # FastAPI app + middleware (Phase 3)
│   ├── services/          # VPN service modules (Phase 2)
│   │   ├── routing.py     # Traffic routing & marking
│   │   ├── accounting.py  # Quota enforcement
│   │   ├── l2tp.py        # L2TP/IPsec service
│   │   ├── openvpn.py     # OpenVPN cipher-none
│   │   └── wireguard.py   # WireGuard service
│   └── routers/           # API endpoints (Phase 3)
│       ├── auth.py        # Authentication (JWT)
│       ├── users.py       # User management
│       ├── inbounds.py    # Protocol management
│       ├── outbounds.py   # Routing management
│       └── system.py      # Stats, backup, logs
├── templates/
│   └── panel.html         # Web UI (SPA) (Phase 3)
├── static/
│   ├── css/
│   │   └── style.css      # Responsive RTL styling
│   └── js/
│       └── app.js         # Vanilla JavaScript logic
├── scripts/
│   └── vpn-ctl.sh         # Privileged operations wrapper (Phase 1)
├── systemd/               # Systemd service files
│   ├── vpn-manager.service    # Main API service
│   ├── vpn-quota.service      # Quota checker
│   └── vpn-quota.timer        # 1-minute quota timer
├── docs/                  # Documentation (Persian + English)
├── install.sh             # Automated installer
├── requirements.txt       # Python dependencies
└── README.md              # This file
```

## 💡 مثال‌های استفاده

### 🌐 استفاده از رابط وب (ساده)

1. **ورود به پنل**: `http://your-server:8080`
2. **ایجاد Inbound**: تب "Inbounds" → دکمه "Inbound جدید" → انتخاب WireGuard
3. **ایجاد کاربر**: تب "کاربران" → "کاربر جدید" → پر کردن فرم
4. **دریافت Config**: کلیک "مشاهده" → کپی کردن فایل WireGuard
5. **مدیریت Outbound**: تب "Outbounds" → تعریف مسیر خروجی

### 🔧 استفاده از API (پیشرفته)

#### دریافت Token
```bash
curl -X POST http://localhost:8080/api/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"your_password"}'
```

#### ایجاد کاربر جدید
```bash
TOKEN="your_jwt_token_here"

curl -X POST http://localhost:8080/api/users/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "user1",
    "password": "secure_password",
    "quota_gb": 50,
    "expire_date": "2026-12-31",
    "speed_limit_mbps": 100
  }'
```

#### لیست کاربران
```bash
curl http://localhost:8080/api/users/ \
  -H "Authorization: Bearer $TOKEN"
```

#### دریافت Config کاربر
```bash
curl http://localhost:8080/api/users/1/config \
  -H "Authorization: Bearer $TOKEN"
```

مستندات کامل API: [docs/API.md](docs/API.md)

## 📊 وضعیت توسعه

| Phase | وضعیت | توضیحات | خطوط کد |
|-------|-------|---------|----------|
| **Phase 1** | ✅ کامل | Infrastructure (db, models, vpn-ctl) | ~1,200 |
| **Phase 2** | ✅ کامل | VPN Services (L2TP, OpenVPN, WireGuard) | ~1,900 |
| **Phase 3** | ✅ **کامل** | **API + Web UI + Docs** | **~8,650** |
| **Phase 4** | ⏳ در صف | Testing & Production Deployment | - |
| **جمع کل** | - | - | **~11,750** |

## ⚡ عملکرد

| پروتکل | سرعت تقریبی | استفاده CPU | توصیه |
|--------|-------------|-------------|-------|
| L2TP | ~100 Mbps | متوسط | سازگاری بالا |
| OpenVPN (cipher none) | ~200-300 Mbps | زیاد | سرعت خوب |
| WireGuard | **~1 Gbps+** | کم | **بهترین گزینه** |

## 🔒 امنیت

### معماری امنیتی
- ✅ **Privilege Separation**: وب‌اپ با کاربر unprivileged اجرا می‌شود
- ✅ **Sudoers Whitelist**: فقط دستورات مجاز از طریق vpn-ctl
- ✅ **Input Validation**: تمام ورودی‌ها با Pydantic و regex چک می‌شوند
- ✅ **JWT Authentication**: توکن‌های stateless با bcrypt hashing
- ✅ **Rate Limiting**: محدودیت 100 درخواست در دقیقه
- ✅ **XSS Prevention**: HTML escaping در JavaScript
- ✅ **Backup Before Apply**: قبل از هر تغییر، backup گرفته می‌شود

### نکات مهم
⚠️ **L2TP بدون IPsec**: برای محیط‌های امن (سرعت بیشتر، امنیت کمتر)
⚠️ **OpenVPN cipher none**: بدون رمزنگاری (سرعت حداکثر، فقط در شبکه مطمئن)
✅ **WireGuard**: رمزنگاری قوی و سرعت بالا (توصیه می‌شود)
🔐 **HTTPS**: برای production حتماً HTTPS فعال کنید

مستندات کامل امنیت: [docs/SECURITY.md](docs/SECURITY.md)

## 🎯 ویژگی‌های فعلی و آینده

### ✅ پیاده‌سازی شده (Phase 1-3)
- ✅ رابط کاربری وب کامل با Persian UI
- ✅ مدیریت کاربران (CRUD + جستجو)
- ✅ کوتای ترافیک با اعمال خودکار
- ✅ محدودیت سرعت per-user (iptables)
- ✅ تاریخ انقضای حساب
- ✅ پشتیبانی از WireGuard, OpenVPN, L2TP
- ✅ مدیریت Inbounds از رابط وب
- ✅ مدیریت Outbounds با اولویت
- ✅ Policy routing خودکار
- ✅ Backup/Restore سیستم
- ✅ JWT Authentication
- ✅ Rate Limiting (100 req/min)
- ✅ RESTful API با مستندات کامل
- ✅ Responsive design (موبایل، تبلت، دسکتاپ)

### 🔄 در دست توسعه (Phase 4)
- [ ] تست‌های Integration روی Ubuntu 24.04
- [ ] تست‌های Browser compatibility
- [ ] Load testing و بهینه‌سازی
- [ ] راهنمای Production deployment

### 📋 برنامه آینده
- [ ] Redis برای rate limiting در production
- [ ] Refresh token mechanism
- [ ] 2FA authentication (TOTP)
- [ ] نمودارهای ترافیک (Chart.js)
- [ ] WebSocket برای real-time updates
- [ ] User portal (جدا از admin panel)
- [ ] Multi-admin support با roles
- [ ] Export گزارشات (CSV/JSON)
- [ ] Import bulk users
- [ ] Load balancing بین outbounds
- [ ] پشتیبانی از IPsec برای L2TP
- [ ] Dark theme
- [ ] Multi-language (English)

## 🤝 مشارکت

مشارکت‌ها خوش‌آمد است! لطفاً:
1. این repository را Fork کنید
2. یک branch جدید بسازید (`git checkout -b feature/amazing-feature`)
3. تغییرات خود را commit کنید (`git commit -m 'Add amazing feature'`)
4. Push کنید (`git push origin feature/amazing-feature`)
5. یک Pull Request باز کنید

## 📄 مجوز

این پروژه تحت مجوز MIT منتشر شده است - فایل [LICENSE](LICENSE) را مشاهده کنید.

## 👨‍💻 سازنده

ساخته شده با ❤️ برای جامعه ایرانی

## 🙏 تشکر

- [FastAPI](https://fastapi.tiangolo.com/) - فریمورک وب مدرن
- [WireGuard](https://www.wireguard.com/) - پروتکل VPN مدرن
- [strongSwan](https://www.strongswan.org/) / [xl2tpd](https://github.com/xelerance/xl2tpd) - سرویس‌های VPN
- [SQLite](https://www.sqlite.org/) - پایگاه داده سبک و قدرتمند

## 📞 پشتیبانی

- 🐛 گزارش باگ: [Issues](https://github.com/mjavadghanbari/vpn-manager/issues)
- 💬 سوالات: [Discussions](https://github.com/mjavadghanbari/vpn-manager/discussions)
- 📧 ایمیل: your.email@example.com

---

**نکته**: Phase 3 کامل شده است! پنل وب کاملاً آماده استفاده است. برای استفاده در production، راهنمای امنیتی را مطالعه کنید.

⭐ اگر این پروژه برای شما مفید بود، یک ستاره بدهید!
