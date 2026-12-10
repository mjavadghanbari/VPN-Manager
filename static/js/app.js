// VPN Manager Panel - Main JavaScript

// API Configuration
const API_BASE = '/api';
let authToken = localStorage.getItem('vpn_token');

// Global State
const state = {
    currentTab: 'users',
    users: [],
    inbounds: [],
    outbounds: [],
    stats: {}
};

// ============= Initialization =============
document.addEventListener('DOMContentLoaded', () => {
    if (authToken) {
        checkAuth();
    } else {
        showScreen('loginScreen');
    }

    // Event Listeners
    document.getElementById('loginForm').addEventListener('submit', handleLogin);
    document.getElementById('logoutBtn').addEventListener('click', handleLogout);
    
    // Tab Navigation
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => switchTab(tab.dataset.tab));
    });
    
    // Action Buttons
    document.getElementById('addUserBtn').addEventListener('click', showAddUserModal);
    document.getElementById('addInboundBtn').addEventListener('click', showAddInboundModal);
    document.getElementById('addOutboundBtn').addEventListener('click', showAddOutboundModal);
    document.getElementById('createBackupBtn').addEventListener('click', createBackup);
    document.getElementById('viewLogsBtn').addEventListener('click', viewLogs);
    
    // Search
    document.getElementById('userSearch').addEventListener('input', filterUsers);
});

// ============= Screen Management =============
function showScreen(screenId) {
    document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
    document.getElementById(screenId).classList.add('active');
}

// ============= Authentication =============
async function handleLogin(e) {
    e.preventDefault();
    
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    
    try {
        const formData = new URLSearchParams();
        formData.append('username', username);
        formData.append('password', password);
        
        const response = await fetch(`${API_BASE}/auth/token`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded'
            },
            body: formData
        });
        
        if (!response.ok) {
            throw new Error('نام کاربری یا رمز عبور اشتباه است');
        }
        
        const data = await response.json();
        authToken = data.access_token;
        localStorage.setItem('vpn_token', authToken);
        
        document.getElementById('adminUsername').textContent = username;
        showScreen('mainPanel');
        loadDashboard();
    } catch (error) {
        showError('loginError', error.message);
    }
}

async function checkAuth() {
    try {
        const response = await apiRequest('/auth/verify');
        document.getElementById('adminUsername').textContent = response.username;
        showScreen('mainPanel');
        loadDashboard();
    } catch (error) {
        localStorage.removeItem('vpn_token');
        authToken = null;
        showScreen('loginScreen');
    }
}

function handleLogout() {
    localStorage.removeItem('vpn_token');
    authToken = null;
    showScreen('loginScreen');
    document.getElementById('loginForm').reset();
}

// ============= API Helper =============
async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers
    };
    
    if (authToken) {
        headers['Authorization'] = `Bearer ${authToken}`;
    }
    
    const response = await fetch(url, {
        ...options,
        headers
    });
    
    if (response.status === 401) {
        handleLogout();
        throw new Error('Authentication failed');
    }
    
    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'خطا در ارتباط با سرور');
    }
    
    return response.json();
}

// ============= Dashboard =============
async function loadDashboard() {
    try {
        const stats = await apiRequest('/system/stats');
        updateStats(stats);
        
        // Load current tab data
        switch (state.currentTab) {
            case 'users':
                await loadUsers();
                break;
            case 'inbounds':
                await loadInbounds();
                break;
            case 'outbounds':
                await loadOutbounds();
                break;
            case 'system':
                await loadSystemInfo();
                break;
        }
    } catch (error) {
        showToast('خطا در بارگذاری داده‌ها', 'error');
    }
}

function updateStats(stats) {
    state.stats = stats;
    document.getElementById('statTotalUsers').textContent = stats.users.total;
    document.getElementById('statActiveUsers').textContent = stats.users.active;
    document.getElementById('statInbounds').textContent = stats.inbounds.total;
    document.getElementById('statOutbounds').textContent = stats.outbounds.total;
    
    const trafficGB = (stats.traffic.total_bytes / (1024 ** 3)).toFixed(2);
    document.getElementById('statTraffic').textContent = trafficGB;
}

// ============= Tab Management =============
function switchTab(tabName) {
    state.currentTab = tabName;
    
    // Update active tab
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelector(`.tab[data-tab="${tabName}"]`).classList.add('active');
    
    // Update active content
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    document.getElementById(`${tabName}Tab`).classList.add('active');
    
    // Load tab data
    switch (tabName) {
        case 'users':
            loadUsers();
            break;
        case 'inbounds':
            loadInbounds();
            break;
        case 'outbounds':
            loadOutbounds();
            break;
        case 'system':
            loadSystemInfo();
            break;
    }
}

// ============= Users Management =============
async function loadUsers() {
    try {
        const users = await apiRequest('/users/');
        state.users = users;
        renderUsersTable(users);
    } catch (error) {
        showToast('خطا در بارگذاری کاربران', 'error');
    }
}

function renderUsersTable(users) {
    const tbody = document.getElementById('usersTableBody');
    
    if (users.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="loading">کاربری یافت نشد</td></tr>';
        return;
    }
    
    tbody.innerHTML = users.map(user => `
        <tr>
            <td><strong>${escapeHtml(user.username)}</strong></td>
            <td>${user.quota_gb || '∞'}</td>
            <td>${(user.traffic_used / (1024 ** 3)).toFixed(2)}</td>
            <td>${user.expiry_date ? formatDate(user.expiry_date) : '∞'}</td>
            <td>${renderUserStatus(user)}</td>
            <td>
                <button class="btn btn-info btn-sm" onclick="viewUser(${user.id})">مشاهده</button>
                <button class="btn btn-warning btn-sm" onclick="editUser(${user.id})">ویرایش</button>
                <button class="btn btn-danger btn-sm" onclick="deleteUser(${user.id}, '${escapeHtml(user.username)}')">حذف</button>
            </td>
        </tr>
    `).join('');
}

function renderUserStatus(user) {
    if (!user.enabled) {
        return '<span class="badge badge-danger">غیرفعال</span>';
    }
    
    const now = new Date();
    const expiry = user.expiry_date ? new Date(user.expiry_date) : null;
    
    if (expiry && expiry < now) {
        return '<span class="badge badge-danger">منقضی شده</span>';
    }
    
    if (user.quota_gb && user.traffic_used >= user.quota_gb * (1024 ** 3)) {
        return '<span class="badge badge-warning">کوتا تمام</span>';
    }
    
    return '<span class="badge badge-success">فعال</span>';
}

function filterUsers() {
    const search = document.getElementById('userSearch').value.toLowerCase();
    const filtered = state.users.filter(user => 
        user.username.toLowerCase().includes(search)
    );
    renderUsersTable(filtered);
}

function showAddUserModal() {
    const form = `
        <form id="userForm">
            <div class="form-group">
                <label for="userName">نام کاربری *</label>
                <input type="text" id="userName" required>
            </div>
            
            <div class="form-group">
                <label for="userPassword">رمز عبور *</label>
                <input type="password" id="userPassword" required>
            </div>
            
            <div class="form-group">
                <label for="userQuota">کوتا (GB) - خالی برای نامحدود</label>
                <input type="number" id="userQuota" min="0" step="0.1">
            </div>
            
            <div class="form-group">
                <label for="userExpiry">تاریخ انقضا - خالی برای نامحدود</label>
                <input type="date" id="userExpiry">
            </div>
            
            <div class="form-group">
                <label for="userSpeedLimit">محدودیت سرعت (Mbps) - خالی برای نامحدود</label>
                <input type="number" id="userSpeedLimit" min="0">
            </div>
            
            <button type="submit" class="btn btn-primary btn-block">ایجاد کاربر</button>
        </form>
    `;
    
    showModal('کاربر جدید', form);
    
    document.getElementById('userForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const data = {
            username: document.getElementById('userName').value,
            password: document.getElementById('userPassword').value,
            quota_gb: parseFloat(document.getElementById('userQuota').value) || null,
            expiry_date: document.getElementById('userExpiry').value || null,
            speed_limit_mbps: parseInt(document.getElementById('userSpeedLimit').value) || null,
            enabled: true
        };
        
        try {
            await apiRequest('/users/', {
                method: 'POST',
                body: JSON.stringify(data)
            });
            
            closeModal();
            showToast('کاربر با موفقیت ایجاد شد', 'success');
            loadUsers();
            loadDashboard();
        } catch (error) {
            showToast(error.message, 'error');
        }
    });
}

async function viewUser(userId) {
    try {
        const user = await apiRequest(`/users/${userId}`);
        const config = await apiRequest(`/users/${userId}/config`);
        
        const content = `
            <div class="info-box">
                <h3>اطلاعات کاربر</h3>
                <p><strong>نام کاربری:</strong> ${escapeHtml(user.username)}</p>
                <p><strong>وضعیت:</strong> ${renderUserStatus(user)}</p>
                <p><strong>کوتا:</strong> ${user.quota_gb ? user.quota_gb + ' GB' : 'نامحدود'}</p>
                <p><strong>مصرف شده:</strong> ${(user.traffic_used / (1024 ** 3)).toFixed(2)} GB</p>
                <p><strong>تاریخ انقضا:</strong> ${user.expiry_date ? formatDate(user.expiry_date) : 'نامحدود'}</p>
                <p><strong>محدودیت سرعت:</strong> ${user.speed_limit_mbps ? user.speed_limit_mbps + ' Mbps' : 'نامحدود'}</p>
                <p><strong>ایجاد شده:</strong> ${formatDate(user.created_at)}</p>
            </div>
            
            <div class="info-box">
                <h3>فایل‌های پیکربندی</h3>
                <div>
                    <strong>WireGuard:</strong>
                    <pre style="background: #f1f5f9; padding: 1rem; border-radius: 6px; overflow-x: auto;">${escapeHtml(config.wireguard || 'در دسترس نیست')}</pre>
                </div>
            </div>
            
            <button class="btn btn-warning btn-block" onclick="closeModal(); editUser(${userId})">ویرایش کاربر</button>
            <button class="btn btn-success btn-block" onclick="resetUserQuota(${userId})">ریست کوتا</button>
        `;
        
        showModal(`مشاهده کاربر: ${user.username}`, content);
    } catch (error) {
        showToast('خطا در بارگذاری اطلاعات کاربر', 'error');
    }
}

async function editUser(userId) {
    try {
        const user = await apiRequest(`/users/${userId}`);
        
        const form = `
            <form id="editUserForm">
                <div class="form-group">
                    <label>نام کاربری</label>
                    <input type="text" value="${escapeHtml(user.username)}" disabled>
                </div>
                
                <div class="form-group">
                    <label for="editUserPassword">رمز عبور جدید (خالی برای بدون تغییر)</label>
                    <input type="password" id="editUserPassword">
                </div>
                
                <div class="form-group">
                    <label for="editUserQuota">کوتا (GB)</label>
                    <input type="number" id="editUserQuota" value="${user.quota_gb || ''}" min="0" step="0.1">
                </div>
                
                <div class="form-group">
                    <label for="editUserExpiry">تاریخ انقضا</label>
                    <input type="date" id="editUserExpiry" value="${user.expiry_date || ''}">
                </div>
                
                <div class="form-group">
                    <label for="editUserSpeedLimit">محدودیت سرعت (Mbps)</label>
                    <input type="number" id="editUserSpeedLimit" value="${user.speed_limit_mbps || ''}" min="0">
                </div>
                
                <div class="form-group">
                    <label>
                        <input type="checkbox" id="editUserEnabled" ${user.enabled ? 'checked' : ''}>
                        فعال
                    </label>
                </div>
                
                <button type="submit" class="btn btn-primary btn-block">ذخیره تغییرات</button>
            </form>
        `;
        
        showModal('ویرایش کاربر', form);
        
        document.getElementById('editUserForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const data = {
                quota_gb: parseFloat(document.getElementById('editUserQuota').value) || null,
                expiry_date: document.getElementById('editUserExpiry').value || null,
                speed_limit_mbps: parseInt(document.getElementById('editUserSpeedLimit').value) || null,
                enabled: document.getElementById('editUserEnabled').checked
            };
            
            const password = document.getElementById('editUserPassword').value;
            if (password) {
                data.password = password;
            }
            
            try {
                await apiRequest(`/users/${userId}`, {
                    method: 'PUT',
                    body: JSON.stringify(data)
                });
                
                closeModal();
                showToast('کاربر با موفقیت به‌روزرسانی شد', 'success');
                loadUsers();
            } catch (error) {
                showToast(error.message, 'error');
            }
        });
    } catch (error) {
        showToast('خطا در بارگذاری اطلاعات کاربر', 'error');
    }
}

async function deleteUser(userId, username) {
    if (!confirm(`آیا از حذف کاربر "${username}" اطمینان دارید؟`)) {
        return;
    }
    
    try {
        await apiRequest(`/users/${userId}`, {
            method: 'DELETE'
        });
        
        showToast('کاربر با موفقیت حذف شد', 'success');
        loadUsers();
        loadDashboard();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

async function resetUserQuota(userId) {
    if (!confirm('آیا از ریست کردن کوتا مطمئن هستید؟')) {
        return;
    }
    
    try {
        await apiRequest(`/users/${userId}/quota/reset`, {
            method: 'POST'
        });
        
        closeModal();
        showToast('کوتا با موفقیت ریست شد', 'success');
        loadUsers();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

// ============= Inbounds Management =============
async function loadInbounds() {
    try {
        const inbounds = await apiRequest('/inbounds/');
        state.inbounds = inbounds;
        renderInbounds(inbounds);
    } catch (error) {
        showToast('خطا در بارگذاری Inbounds', 'error');
    }
}

function renderInbounds(inbounds) {
    const container = document.getElementById('inboundsContainer');
    
    if (inbounds.length === 0) {
        container.innerHTML = '<div class="loading">Inbound یافت نشد</div>';
        return;
    }
    
    container.innerHTML = `<div class="cards-grid">${inbounds.map(inbound => `
        <div class="card">
            <div class="card-header">
                <div class="card-title">${getProtocolIcon(inbound.protocol)} ${inbound.protocol.toUpperCase()}</div>
                <span class="badge ${inbound.enabled ? 'badge-success' : 'badge-danger'}">
                    ${inbound.enabled ? 'فعال' : 'غیرفعال'}
                </span>
            </div>
            <div class="card-body">
                <p><strong>پورت:</strong> ${inbound.port}</p>
                <p><strong>Subnet:</strong> ${inbound.subnet}</p>
                <p><strong>ایجاد شده:</strong> ${formatDate(inbound.created_at)}</p>
            </div>
            <div class="card-footer">
                <button class="btn btn-info btn-sm" onclick="viewInbound(${inbound.id})">مشاهده</button>
                ${inbound.enabled ? 
                    `<button class="btn btn-warning btn-sm" onclick="toggleInbound(${inbound.id}, false)">غیرفعال</button>` :
                    `<button class="btn btn-success btn-sm" onclick="toggleInbound(${inbound.id}, true)">فعال</button>`
                }
                <button class="btn btn-danger btn-sm" onclick="deleteInbound(${inbound.id}, '${inbound.protocol}')">حذف</button>
            </div>
        </div>
    `).join('')}</div>`;
}

function getProtocolIcon(protocol) {
    const icons = {
        'wireguard': '🔐',
        'openvpn': '🔒',
        'l2tp': '🔑'
    };
    return icons[protocol.toLowerCase()] || '📡';
}

function showAddInboundModal() {
    const form = `
        <form id="inboundForm">
            <div class="form-group">
                <label for="inboundProtocol">پروتکل *</label>
                <select id="inboundProtocol" required>
                    <option value="wireguard">WireGuard</option>
                    <option value="openvpn">OpenVPN</option>
                    <option value="l2tp">L2TP/IPSec</option>
                </select>
            </div>
            
            <div class="form-group">
                <label for="inboundPort">پورت *</label>
                <input type="number" id="inboundPort" required min="1" max="65535">
            </div>
            
            <div class="form-group">
                <label for="inboundSubnet">Subnet *</label>
                <input type="text" id="inboundSubnet" required placeholder="10.10.0.0/24">
            </div>
            
            <button type="submit" class="btn btn-primary btn-block">ایجاد Inbound</button>
        </form>
    `;
    
    showModal('Inbound جدید', form);
    
    document.getElementById('inboundForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const data = {
            protocol: document.getElementById('inboundProtocol').value,
            port: parseInt(document.getElementById('inboundPort').value),
            subnet: document.getElementById('inboundSubnet').value,
            enabled: true
        };
        
        try {
            await apiRequest('/inbounds/', {
                method: 'POST',
                body: JSON.stringify(data)
            });
            
            closeModal();
            showToast('Inbound با موفقیت ایجاد شد', 'success');
            loadInbounds();
            loadDashboard();
        } catch (error) {
            showToast(error.message, 'error');
        }
    });
}

async function viewInbound(inboundId) {
    try {
        const inbound = await apiRequest(`/inbounds/${inboundId}`);
        
        const content = `
            <div class="info-box">
                <h3>اطلاعات Inbound</h3>
                <p><strong>پروتکل:</strong> ${inbound.protocol.toUpperCase()}</p>
                <p><strong>پورت:</strong> ${inbound.port}</p>
                <p><strong>Subnet:</strong> ${inbound.subnet}</p>
                <p><strong>وضعیت:</strong> ${inbound.enabled ? 'فعال' : 'غیرفعال'}</p>
                <p><strong>ایجاد شده:</strong> ${formatDate(inbound.created_at)}</p>
            </div>
            
            <button class="btn btn-warning btn-block" onclick="restartInbound(${inboundId})">راه‌اندازی مجدد</button>
        `;
        
        showModal(`مشاهده Inbound: ${inbound.protocol}`, content);
    } catch (error) {
        showToast('خطا در بارگذاری اطلاعات', 'error');
    }
}

async function toggleInbound(inboundId, enable) {
    try {
        await apiRequest(`/inbounds/${inboundId}/${enable ? 'enable' : 'disable'}`, {
            method: 'POST'
        });
        
        showToast(`Inbound با موفقیت ${enable ? 'فعال' : 'غیرفعال'} شد`, 'success');
        loadInbounds();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

async function restartInbound(inboundId) {
    try {
        await apiRequest(`/inbounds/${inboundId}/restart`, {
            method: 'POST'
        });
        
        closeModal();
        showToast('Inbound با موفقیت راه‌اندازی مجدد شد', 'success');
    } catch (error) {
        showToast(error.message, 'error');
    }
}

async function deleteInbound(inboundId, protocol) {
    if (!confirm(`آیا از حذف Inbound ${protocol} اطمینان دارید؟`)) {
        return;
    }
    
    try {
        await apiRequest(`/inbounds/${inboundId}`, {
            method: 'DELETE'
        });
        
        showToast('Inbound با موفقیت حذف شد', 'success');
        loadInbounds();
        loadDashboard();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

// ============= Outbounds Management =============
async function loadOutbounds() {
    try {
        const outbounds = await apiRequest('/outbounds/');
        state.outbounds = outbounds;
        renderOutbounds(outbounds);
    } catch (error) {
        showToast('خطا در بارگذاری Outbounds', 'error');
    }
}

function renderOutbounds(outbounds) {
    const container = document.getElementById('outboundsContainer');
    
    if (outbounds.length === 0) {
        container.innerHTML = '<div class="loading">Outbound یافت نشد</div>';
        return;
    }
    
    container.innerHTML = `<div class="cards-grid">${outbounds.map(outbound => `
        <div class="card">
            <div class="card-header">
                <div class="card-title">📤 ${escapeHtml(outbound.name)}</div>
                <span class="badge ${outbound.enabled ? 'badge-success' : 'badge-danger'}">
                    ${outbound.enabled ? 'فعال' : 'غیرفعال'}
                </span>
            </div>
            <div class="card-body">
                <p><strong>Gateway:</strong> ${outbound.gateway}</p>
                <p><strong>Interface:</strong> ${outbound.interface}</p>
                <p><strong>اولویت:</strong> ${outbound.priority}</p>
            </div>
            <div class="card-footer">
                <button class="btn btn-info btn-sm" onclick="testOutbound(${outbound.id})">تست</button>
                <button class="btn btn-warning btn-sm" onclick="editOutbound(${outbound.id})">ویرایش</button>
                <button class="btn btn-danger btn-sm" onclick="deleteOutbound(${outbound.id}, '${escapeHtml(outbound.name)}')">حذف</button>
            </div>
        </div>
    `).join('')}</div>`;
}

function showAddOutboundModal() {
    const form = `
        <form id="outboundForm">
            <div class="form-group">
                <label for="outboundName">نام *</label>
                <input type="text" id="outboundName" required>
            </div>
            
            <div class="form-group">
                <label for="outboundGateway">Gateway *</label>
                <input type="text" id="outboundGateway" required placeholder="192.168.1.1">
            </div>
            
            <div class="form-group">
                <label for="outboundInterface">Interface *</label>
                <input type="text" id="outboundInterface" required placeholder="eth0">
            </div>
            
            <div class="form-group">
                <label for="outboundPriority">اولویت *</label>
                <input type="number" id="outboundPriority" required min="1" value="10">
            </div>
            
            <button type="submit" class="btn btn-primary btn-block">ایجاد Outbound</button>
        </form>
    `;
    
    showModal('Outbound جدید', form);
    
    document.getElementById('outboundForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const data = {
            name: document.getElementById('outboundName').value,
            gateway: document.getElementById('outboundGateway').value,
            interface: document.getElementById('outboundInterface').value,
            priority: parseInt(document.getElementById('outboundPriority').value),
            enabled: true
        };
        
        try {
            await apiRequest('/outbounds/', {
                method: 'POST',
                body: JSON.stringify(data)
            });
            
            closeModal();
            showToast('Outbound با موفقیت ایجاد شد', 'success');
            loadOutbounds();
            loadDashboard();
        } catch (error) {
            showToast(error.message, 'error');
        }
    });
}

async function editOutbound(outboundId) {
    try {
        const outbound = await apiRequest(`/outbounds/${outboundId}`);
        
        const form = `
            <form id="editOutboundForm">
                <div class="form-group">
                    <label for="editOutboundName">نام</label>
                    <input type="text" id="editOutboundName" value="${escapeHtml(outbound.name)}" required>
                </div>
                
                <div class="form-group">
                    <label for="editOutboundPriority">اولویت</label>
                    <input type="number" id="editOutboundPriority" value="${outbound.priority}" required min="1">
                </div>
                
                <div class="form-group">
                    <label>
                        <input type="checkbox" id="editOutboundEnabled" ${outbound.enabled ? 'checked' : ''}>
                        فعال
                    </label>
                </div>
                
                <button type="submit" class="btn btn-primary btn-block">ذخیره تغییرات</button>
            </form>
        `;
        
        showModal('ویرایش Outbound', form);
        
        document.getElementById('editOutboundForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const data = {
                name: document.getElementById('editOutboundName').value,
                priority: parseInt(document.getElementById('editOutboundPriority').value),
                enabled: document.getElementById('editOutboundEnabled').checked
            };
            
            try {
                await apiRequest(`/outbounds/${outboundId}`, {
                    method: 'PUT',
                    body: JSON.stringify(data)
                });
                
                closeModal();
                showToast('Outbound با موفقیت به‌روزرسانی شد', 'success');
                loadOutbounds();
            } catch (error) {
                showToast(error.message, 'error');
            }
        });
    } catch (error) {
        showToast('خطا در بارگذاری اطلاعات', 'error');
    }
}

async function testOutbound(outboundId) {
    try {
        showToast('در حال تست اتصال...', 'info');
        const result = await apiRequest(`/outbounds/${outboundId}/test`, {
            method: 'POST'
        });
        
        const status = result.reachable ? 'موفق ✅' : 'ناموفق ❌';
        showToast(`تست اتصال: ${status}`, result.reachable ? 'success' : 'error');
    } catch (error) {
        showToast(error.message, 'error');
    }
}

async function deleteOutbound(outboundId, name) {
    if (!confirm(`آیا از حذف Outbound "${name}" اطمینان دارید؟`)) {
        return;
    }
    
    try {
        await apiRequest(`/outbounds/${outboundId}`, {
            method: 'DELETE'
        });
        
        showToast('Outbound با موفقیت حذف شد', 'success');
        loadOutbounds();
        loadDashboard();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

// ============= System Management =============
async function loadSystemInfo() {
    try {
        const stats = await apiRequest('/system/stats');
        const details = document.getElementById('systemDetails');
        
        details.innerHTML = `
            <h4>آمار کلی</h4>
            <p><strong>تعداد کاربران:</strong> ${stats.users.total} (${stats.users.active} فعال)</p>
            <p><strong>Inbounds:</strong> ${stats.inbounds.total} (${stats.inbounds.enabled} فعال)</p>
            <p><strong>Outbounds:</strong> ${stats.outbounds.total} (${stats.outbounds.enabled} فعال)</p>
            <p><strong>ترافیک کل:</strong> ${(stats.traffic.total_bytes / (1024 ** 3)).toFixed(2)} GB</p>
            <p><strong>آپلود:</strong> ${(stats.traffic.upload_bytes / (1024 ** 3)).toFixed(2)} GB</p>
            <p><strong>دانلود:</strong> ${(stats.traffic.download_bytes / (1024 ** 3)).toFixed(2)} GB</p>
        `;
    } catch (error) {
        showToast('خطا در بارگذاری اطلاعات سیستم', 'error');
    }
}

async function createBackup() {
    try {
        showToast('در حال ایجاد بکاپ...', 'info');
        const result = await apiRequest('/system/backup', {
            method: 'POST'
        });
        
        showToast(`بکاپ با موفقیت ایجاد شد: ${result.backup_file}`, 'success');
    } catch (error) {
        showToast(error.message, 'error');
    }
}

async function viewLogs() {
    try {
        const logs = await apiRequest('/system/logs?lines=100');
        
        const content = `
            <div style="max-height: 400px; overflow-y: auto;">
                <pre style="background: #1e293b; color: #e2e8f0; padding: 1rem; border-radius: 6px; font-size: 0.875rem;">${escapeHtml(logs.content)}</pre>
            </div>
        `;
        
        showModal('لاگ‌های سیستم (100 خط آخر)', content);
    } catch (error) {
        showToast(error.message, 'error');
    }
}

// ============= UI Helpers =============
function showModal(title, body) {
    document.getElementById('modalTitle').textContent = title;
    document.getElementById('modalBody').innerHTML = body;
    document.getElementById('modalContainer').style.display = 'flex';
}

function closeModal() {
    document.getElementById('modalContainer').style.display = 'none';
}

function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast ${type}`;
    toast.style.display = 'block';
    
    setTimeout(() => {
        toast.style.display = 'none';
    }, 3000);
}

function showError(elementId, message) {
    const el = document.getElementById(elementId);
    el.textContent = message;
    el.style.display = 'block';
    
    setTimeout(() => {
        el.style.display = 'none';
    }, 5000);
}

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

function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('fa-IR', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
    });
}

// Close modal on overlay click
document.addEventListener('click', (e) => {
    if (e.target.id === 'modalContainer') {
        closeModal();
    }
});
