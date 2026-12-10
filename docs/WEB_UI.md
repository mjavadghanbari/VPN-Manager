# راهنمای رابط کاربری وب (Web UI)

## 📋 فهرست مطالب

1. [معرفی](#معرفی)
2. [معماری Frontend](#معماری-frontend)
3. [ساختار فایل‌ها](#ساختار-فایلها)
4. [قابلیت‌ها](#قابلیتها)
5. [امنیت](#امنیت)
6. [نحوه استفاده](#نحوه-استفاده)
7. [توسعه و سفارشی‌سازی](#توسعه-و-سفارشیسازی)

---

## معرفی

رابط کاربری وب VPN Manager یک **Single Page Application (SPA)** است که با استفاده از تکنولوژی‌های زیر ساخته شده:

- **HTML5** - ساختار صفحه
- **CSS3** - استایل و طراحی responsive
- **Vanilla JavaScript (ES6+)** - منطق برنامه (بدون framework)
- **FastAPI** - Backend API
- **JWT** - احراز هویت

### ویژگی‌های کلیدی

✅ **بدون وابستگی**: بدون نیاز به React, Vue, یا Angular  
✅ **سبک‌وزن**: کمتر از 100KB کد JavaScript  
✅ **Responsive**: سازگار با موبایل، تبلت، و دسکتاپ  
✅ **رابط فارسی**: تمام متن‌ها به زبان فارسی  
✅ **Real-time**: به‌روزرسانی خودکار آمار  
✅ **امن**: JWT-based authentication با localStorage  

---

## معماری Frontend

```
┌─────────────────────────────────────────────┐
│           Browser (Client)                  │
│                                             │
│  ┌──────────────────────────────────────┐  │
│  │      panel.html (Template)           │  │
│  │  ┌────────────┐  ┌─────────────┐    │  │
│  │  │ Login      │  │ Main Panel  │    │  │
│  │  │ Screen     │  │  - Stats    │    │  │
│  │  └────────────┘  │  - Tabs     │    │  │
│  │                  │  - Content  │    │  │
│  │                  └─────────────┘    │  │
│  └──────────────────────────────────────┘  │
│                     ↕                       │
│  ┌──────────────────────────────────────┐  │
│  │       app.js (Business Logic)        │  │
│  │  - API Communication                 │  │
│  │  - State Management                  │  │
│  │  - DOM Manipulation                  │  │
│  │  - Event Handlers                    │  │
│  └──────────────────────────────────────┘  │
│                     ↕                       │
│  ┌──────────────────────────────────────┐  │
│  │      style.css (Styling)             │  │
│  │  - Layouts                           │  │
│  │  - Components                        │  │
│  │  - Responsive Design                 │  │
│  └──────────────────────────────────────┘  │
└─────────────────────────────────────────────┘
                      ↕
              JWT Authentication
                      ↕
┌─────────────────────────────────────────────┐
│         FastAPI Backend (Server)            │
│                                             │
│  /api/auth   - Login, Verify               │
│  /api/users  - CRUD Users                  │
│  /api/inbounds  - Manage Protocols         │
│  /api/outbounds - Manage Routes            │
│  /api/system - Stats, Backup, Logs         │
└─────────────────────────────────────────────┘
```

---

## ساختار فایل‌ها

```
/opt/vpn-manager/
├── templates/
│   └── panel.html          # صفحه اصلی SPA
├── static/
│   ├── css/
│   │   └── style.css       # استایل‌های کامل
│   └── js/
│       └── app.js          # منطق برنامه
└── app/
    └── main.py             # FastAPI app که UI را serve می‌کند
```

### panel.html (تقریباً 250 خط)

ساختار HTML شامل:
- **Login Screen**: فرم ورود به سیستم
- **Main Panel**: داشبورد اصلی با:
  - Header (عنوان + دکمه خروج)
  - Stats Bar (5 کارت آماری)
  - Navigation Tabs (Users, Inbounds, Outbounds, System)
  - Tab Contents (محتوای هر بخش)
- **Modal Container**: برای فرم‌ها و نمایش جزئیات
- **Toast Notification**: پیام‌های موقت

### style.css (تقریباً 500 خط)

شامل استایل‌های:
- **Variables**: رنگ‌ها و متغیرهای قابل تنظیم
- **Layout**: Grid و Flexbox برای چیدمان
- **Components**: دکمه‌ها، کارت‌ها، جدول‌ها، فرم‌ها
- **Responsive**: Media queries برای موبایل
- **Themes**: Light theme (قابل توسعه به Dark)

### app.js (تقریباً 1000 خط)

منطق برنامه شامل:
- **Authentication**: Login, Logout, Token Management
- **API Communication**: Helper functions برای REST calls
- **State Management**: Global state برای داده‌ها
- **UI Rendering**: Dynamic HTML generation
- **Event Handlers**: Form submissions, button clicks
- **Utilities**: Date formatting, HTML escaping

---

## قابلیت‌ها

### 🔐 احراز هویت

```javascript
// Login workflow
1. کاربر username/password را وارد می‌کند
2. درخواست POST به /api/auth/token
3. دریافت JWT token
4. ذخیره token در localStorage
5. نمایش Main Panel
```

**امنیت**:
- Token در `localStorage` ذخیره می‌شود (نه cookie)
- هر request شامل `Authorization: Bearer <token>` است
- Token expiration به صورت خودکار چک می‌شود
- در صورت 401 response، logout خودکار

### 📊 داشبورد (Dashboard)

**Stats Bar** نمایش‌دهنده:
- تعداد کل کاربران
- تعداد کاربران فعال
- تعداد Inbounds
- تعداد Outbounds
- مجموع ترافیک (GB)

**به‌روزرسانی**:
- هنگام switch بین tabها
- پس از هر عملیات (create, update, delete)
- به صورت دستی با refresh صفحه

### 👥 مدیریت کاربران

#### عملیات‌های موجود:

**1. ایجاد کاربر جدید**
```javascript
// فرم شامل:
- نام کاربری (required)
- رمز عبور (required)
- کوتا (GB) - optional
- تاریخ انقضا - optional
- محدودیت سرعت (Mbps) - optional
```

**2. مشاهده جزئیات کاربر**
- اطلاعات کامل کاربر
- آمار مصرف ترافیک
- فایل پیکربندی WireGuard
- دکمه‌های عملیات (ویرایش، ریست کوتا)

**3. ویرایش کاربر**
- تغییر رمز عبور
- تنظیم کوتا و انقضا
- فعال/غیرفعال کردن

**4. حذف کاربر**
- تأیید قبل از حذف
- پاک‌سازی کامل از سیستم

**5. جستجوی کاربران**
- فیلتر real-time بر اساس نام کاربری

**نمایش وضعیت**:
- 🟢 **فعال**: کاربر enable و در محدوده کوتا/انقضا
- 🟡 **کوتا تمام**: مصرف بیش از کوتا
- 🔴 **منقضی شده**: تاریخ انقضا گذشته
- ⚫ **غیرفعال**: disabled توسط ادمین

### 📡 مدیریت Inbounds

**پروتکل‌های پشتیبانی‌شده**:
- 🔐 **WireGuard**: سریع و امن
- 🔒 **OpenVPN**: cipher-none برای سرعت
- 🔑 **L2TP/IPSec**: سازگاری بالا

#### عملیات‌ها:

**1. ایجاد Inbound**
```javascript
// فرم شامل:
- Protocol (dropdown)
- Port (1-65535)
- Subnet (CIDR notation)
```

**2. مشاهده جزئیات**
- پورت و subnet
- وضعیت (فعال/غیرفعال)
- تاریخ ایجاد

**3. فعال/غیرفعال کردن**
- Start/Stop سرویس VPN
- به‌روزرسانی database

**4. راه‌اندازی مجدد**
- Restart سرویس بدون حذف

**5. حذف Inbound**
- توقف سرویس
- پاک‌سازی کانفیگ‌ها

**نمایش به صورت Card Grid**:
- عنوان: Protocol + Icon
- Badge: وضعیت (فعال/غیرفعال)
- دکمه‌های عملیات

### 📤 مدیریت Outbounds

**مشخصات**:
- نام (شناسه)
- Gateway IP
- Interface
- Priority (اولویت)

#### عملیات‌ها:

**1. ایجاد Outbound**
```javascript
// فرم شامل:
- Name (required)
- Gateway (IP address)
- Interface (eth0, wlan0, etc.)
- Priority (1-100)
```

**2. ویرایش Outbound**
- تغییر نام
- تنظیم اولویت
- فعال/غیرفعال کردن

**3. تست اتصال**
- پینگ به target از طریق gateway
- نمایش نتیجه (موفق/ناموفق)

**4. حذف Outbound**
- حذف route
- به‌روزرسانی کاربرانی که از این outbound استفاده می‌کنند

**نمایش به صورت Card Grid**:
- عنوان: نام outbound
- Gateway و Interface
- Priority
- Badge: وضعیت

### ⚙️ مدیریت سیستم

#### قابلیت‌ها:

**1. آمار سیستم**
```javascript
// نمایش:
- تعداد کاربران (کل / فعال)
- Inbounds (کل / فعال)
- Outbounds (کل / فعال)
- ترافیک (کل / آپلود / دانلود)
```

**2. ایجاد Backup**
- دیتابیس
- کانفیگ‌های VPN
- iptables rules
- نمایش مسیر فایل backup

**3. مشاهده Logs**
- 100 خط آخر از app.log
- نمایش در modal با scroll
- Syntax highlighting

---

## امنیت

### 🔒 اقدامات امنیتی در Frontend

#### 1. XSS Prevention
```javascript
// تمام user input قبل از نمایش escape می‌شود
function escapeHtml(text) {
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    return text.replace(/[&<>"']/g, m => map[m]);
}

// استفاده:
tbody.innerHTML = `<td>${escapeHtml(user.username)}</td>`;
```

#### 2. CSRF Protection
- استفاده از JWT به جای session cookies
- هر request نیاز به Authorization header دارد
- Token در localStorage (نه cookie) = خودکار در requests ارسال نمی‌شود

#### 3. Token Management
```javascript
// ذخیره امن
localStorage.setItem('vpn_token', token);

// اضافه کردن به requests
headers['Authorization'] = `Bearer ${authToken}`;

// حذف در logout
localStorage.removeItem('vpn_token');

// بررسی expiration
if (response.status === 401) {
    handleLogout();  // Auto logout
}
```

#### 4. Input Validation
- HTML5 validation attributes (required, type, min, max)
- JavaScript validation قبل از ارسال
- Server-side validation در API

```html
<!-- مثال -->
<input type="number" min="1" max="65535" required>
<input type="text" pattern="^[a-zA-Z0-9_-]+$" required>
```

#### 5. Confirmation Dialogs
```javascript
// قبل از عملیات مخرب
if (!confirm('آیا از حذف اطمینان دارید؟')) {
    return;
}
```

### 🛡️ توصیه‌های امنیتی

#### Production Deployment:

1. **HTTPS الزامی**
```bash
# استفاده از Nginx به عنوان reverse proxy با SSL
upstream vpn_backend {
    server 127.0.0.1:8080;
}

server {
    listen 443 ssl http2;
    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    
    location / {
        proxy_pass http://vpn_backend;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

2. **CSP Headers**
```python
# در FastAPI middleware
response.headers["Content-Security-Policy"] = \
    "default-src 'self'; script-src 'self'; style-src 'self'"
```

3. **Rate Limiting**
- در production از Redis استفاده کنید (نه in-memory)
- محدودیت بر اساس IP و user
- جلوگیری از brute-force attacks

4. **Session Timeout**
- Token expiration کوتاه (1-2 ساعت)
- Refresh token mechanism
- Auto logout پس از inactivity

---

## نحوه استفاده

### دسترسی به پنل

1. **آدرس پنل**:
```
http://YOUR_SERVER_IP:8080/
```

2. **ورود به سیستم**:
```
نام کاربری: admin (تنظیم شده در install)
رمز عبور: (رمزی که هنگام نصب وارد کردید)
```

3. **پس از ورود موفق**:
- داشبورد نمایش داده می‌شود
- آمار سیستم بارگذاری می‌شود
- تب "کاربران" به طور پیش‌فرض باز است

### Workflow های معمول

#### ایجاد یک کاربر جدید با WireGuard:

```
1. تب "کاربران" → دکمه "کاربر جدید"
2. پر کردن فرم:
   - نام کاربری: john
   - رمز عبور: ********
   - کوتا: 50 GB
   - تاریخ انقضا: 2026-02-01
3. کلیک "ایجاد کاربر"
4. صبر تا پیام موفقیت
5. کلیک "مشاهده" روی کاربر جدید
6. کپی کردن فایل پیکربندی WireGuard
7. ارسال به کاربر
```

#### راه‌اندازی یک Inbound:

```
1. تب "Inbounds" → دکمه "Inbound جدید"
2. انتخاب Protocol: WireGuard
3. تعیین Port: 51820
4. تعیین Subnet: 10.10.0.0/24
5. کلیک "ایجاد Inbound"
6. سرویس به صورت خودکار راه‌اندازی می‌شود
```

#### تعریف مسیر خروجی (Outbound):

```
1. تب "Outbounds" → دکمه "Outbound جدید"
2. نام: IR-ISP-1
3. Gateway: 192.168.1.1
4. Interface: eth0
5. اولویت: 10
6. کلیک "ایجاد Outbound"
7. کلیک "تست" برای بررسی اتصال
```

#### تهیه Backup:

```
1. تب "سیستم"
2. کلیک "ایجاد بکاپ"
3. صبر تا تکمیل
4. مسیر فایل backup نمایش داده می‌شود
5. دانلود فایل از سرور (SCP/SFTP)
```

---

## توسعه و سفارشی‌سازی

### افزودن قابلیت جدید

#### مثال: اضافه کردن دکمه "ریست رمز کاربر"

**1. به‌روزرسانی HTML (panel.html)**:
```html
<!-- نیازی به تغییر نیست - محتوا dynamic است -->
```

**2. به‌روزرسانی JavaScript (app.js)**:
```javascript
async function resetUserPassword(userId, username) {
    const newPassword = prompt(`رمز جدید برای ${username}:`);
    if (!newPassword) return;
    
    try {
        await apiRequest(`/users/${userId}`, {
            method: 'PUT',
            body: JSON.stringify({ password: newPassword })
        });
        
        showToast('رمز عبور با موفقیت تغییر یافت', 'success');
    } catch (error) {
        showToast(error.message, 'error');
    }
}
```

**3. اضافه کردن دکمه به جدول**:
```javascript
// در تابع renderUsersTable
<button class="btn btn-warning btn-sm" 
        onclick="resetUserPassword(${user.id}, '${user.username}')">
    ریست رمز
</button>
```

### تغییر Theme (رنگ‌بندی)

**در style.css**:
```css
:root {
    /* تغییر رنگ اصلی */
    --primary-color: #2563eb;  /* آبی پیش‌فرض */
    /* به مثلاً سبز تغییر دهید: */
    --primary-color: #16a34a;
    
    /* یا برای Dark Theme: */
    --bg-color: #1e293b;
    --surface-color: #334155;
    --text-color: #f1f5f9;
}
```

### اضافه کردن زبان انگلیسی

**1. ایجاد فایل translations**:
```javascript
// در app.js
const translations = {
    fa: {
        login: 'ورود',
        logout: 'خروج',
        users: 'کاربران',
        // ...
    },
    en: {
        login: 'Login',
        logout: 'Logout',
        users: 'Users',
        // ...
    }
};

let currentLang = 'fa';

function t(key) {
    return translations[currentLang][key] || key;
}
```

**2. استفاده در HTML**:
```html
<button id="loginBtn">
    <script>document.write(t('login'))</script>
</button>
```

**3. دکمه تغییر زبان**:
```javascript
function switchLanguage(lang) {
    currentLang = lang;
    localStorage.setItem('language', lang);
    location.reload();  // یا update کردن تمام متن‌ها
}
```

### اضافه کردن Chart/Graph

**استفاده از Chart.js** (محدود به vanilla JS):

**1. اضافه کردن library**:
```html
<!-- در panel.html -->
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
```

**2. ایجاد Canvas**:
```html
<canvas id="trafficChart" width="400" height="200"></canvas>
```

**3. رسم نمودار**:
```javascript
async function renderTrafficChart() {
    const stats = await apiRequest('/users/1/traffic?days=7');
    
    const ctx = document.getElementById('trafficChart').getContext('2d');
    new Chart(ctx, {
        type: 'line',
        data: {
            labels: stats.dates,
            datasets: [{
                label: 'ترافیک روزانه (GB)',
                data: stats.values,
                borderColor: 'rgb(37, 99, 235)',
                tension: 0.1
            }]
        }
    });
}
```

### پیاده‌سازی Real-time Updates

**با استفاده از WebSocket یا Polling**:

#### Polling (ساده‌تر):
```javascript
// به‌روزرسانی هر 30 ثانیه
setInterval(() => {
    if (state.currentTab === 'users') {
        loadUsers();
    }
    updateStats();
}, 30000);
```

#### WebSocket (پیشرفته):
```javascript
const ws = new WebSocket('ws://localhost:8080/ws');

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    
    if (data.type === 'user_updated') {
        loadUsers();
    } else if (data.type === 'stats_updated') {
        updateStats(data.stats);
    }
};
```

---

## Troubleshooting

### مشکلات رایج

#### 1. صفحه سفید / UI بارگذاری نمی‌شود

**علت**: مسیر static files اشتباه است

**راه‌حل**:
```bash
# بررسی وجود فایل‌ها
ls -la /opt/vpn-manager/templates/panel.html
ls -la /opt/vpn-manager/static/css/style.css
ls -la /opt/vpn-manager/static/js/app.js

# بررسی permissions
sudo chown -R vpnmgr:vpnmgr /opt/vpn-manager/static
sudo chown -R vpnmgr:vpnmgr /opt/vpn-manager/templates
```

#### 2. ارور 401 بعد از لاگین

**علت**: Token درست ذخیره نشده یا منقضی شده

**راه‌حل**:
```javascript
// در Developer Console
localStorage.getItem('vpn_token')  // بررسی token

// پاک کردن و login مجدد
localStorage.removeItem('vpn_token')
location.reload()
```

#### 3. CORS Error

**علت**: Backend درست تنظیم نشده

**راه‌حل**:
```python
# در main.py بررسی کنید:
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # یا لیست دامنه‌های مجاز
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

#### 4. Rate Limit Exceeded

**علت**: تعداد زیاد درخواست از یک IP

**راه‌حل**:
```bash
# در production افزایش limit یا استفاده از Redis
# در main.py:
RATE_LIMIT_REQUESTS = 200  # افزایش از 100 به 200
```

---

## مستندات مرتبط

- [API Documentation](./API.md) - جزئیات تمام endpoints
- [Architecture](./ARCHITECTURE.md) - معماری کلی سیستم
- [Security](./SECURITY.md) - اقدامات امنیتی
- [Installation](./INSTALLATION.md) - نصب و راه‌اندازی

---

## ارتباط و پشتیبانی

در صورت مشکل یا سوال:
1. بررسی logs: `/opt/vpn-manager/app.log`
2. بررسی Developer Console در browser (F12)
3. اجرای health check: `curl http://localhost:8080/health`
4. بررسی وضعیت سرویس: `systemctl status vpn-manager`

---

**نسخه**: 1.0.0  
**تاریخ به‌روزرسانی**: 2026-12-10  
**مخصوص**: Ubuntu 24.04 LTS
