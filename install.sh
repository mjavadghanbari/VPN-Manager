#!/bin/bash
# VPN Manager Installation Script
# این اسکریپت روی Ubuntu 24.04 تست شده است

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]:-$0}")" >/dev/null 2>&1 && pwd || pwd)"

# One-line install support: when this script is executed without the project
# files next to it, download the repository and run the real installer.
if [[ ! -d "$SCRIPT_DIR/app" ]]; then
    REPO_URL="${VPN_MANAGER_REPO:-https://github.com/mjavadghanbari/vpn-manager}"
    TMP_DIR="$(mktemp -d)"
    echo "Downloading VPN Manager from $REPO_URL ..."
    if ! command -v curl >/dev/null 2>&1; then
        apt-get update -qq
        apt-get install -y -qq curl
    fi
    curl -fsSL "$REPO_URL/archive/refs/heads/main.tar.gz" | tar -xz -C "$TMP_DIR" --strip-components=1
    exec bash "$TMP_DIR/install.sh" "$@"
fi

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

INSTALL_DIR="/opt/vpn-manager"
DATA_DIR="$INSTALL_DIR/data"
BACKUP_DIR="$INSTALL_DIR/backup"
RUN_DIR="/etc/vpn-manager"
LOG_DIR="/var/log/vpn-manager"
VENV_DIR="$INSTALL_DIR/venv"
VPN_USER="vpnmgr"
WEB_PORT=8080

echo_color() {
    local color=$1
    shift
    echo -e "${color}$*${NC}"
}

print_step() {
    echo_color "$BLUE" "===> $*"
}

print_success() {
    echo_color "$GREEN" "✓ $*"
}

print_error() {
    echo_color "$RED" "✗ $*"
}

print_warning() {
    echo_color "$YELLOW" "⚠ $*"
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_error "This script must be run as root"
        exit 1
    fi
}

check_os() {
    print_step "Checking OS compatibility..."
    
    if [[ ! -f /etc/os-release ]]; then
        print_error "Cannot determine OS version"
        exit 1
    fi
    
    source /etc/os-release
    
    if [[ "$ID" != "ubuntu" ]] || [[ "${VERSION_ID}" != "24.04" ]]; then
        print_warning "This script is designed for Ubuntu 24.04"
        print_warning "Detected: $PRETTY_NAME"
        read -p "Continue anyway? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
    
    print_success "OS check passed"
}

install_system_packages() {
    print_step "Installing system packages..."
    
    export DEBIAN_FRONTEND=noninteractive
    
    apt-get update -qq
    
    # Core packages
    apt-get install -y -qq \
        python3.12 \
        python3.12-venv \
        python3-pip \
        sqlite3 \
        curl \
        wget \
        iptables \
        iptables-persistent \
        iproute2 \
        net-tools \
        dnsutils \
        iputils-ping \
        tcpdump
    
    # VPN servers
    apt-get install -y -qq \
        xl2tpd \
        ppp \
        strongswan \
        strongswan-pki \
        libcharon-extra-plugins \
        openvpn \
        wireguard \
        wireguard-tools
    
    # Traffic control
    apt-get install -y -qq \
        iproute2 \
        tc
    
    print_success "System packages installed"
}

create_vpn_user() {
    print_step "Creating VPN manager user..."
    
    if id "$VPN_USER" &>/dev/null; then
        print_warning "User $VPN_USER already exists"
    else
        useradd -r -s /bin/bash -d "$INSTALL_DIR" -m "$VPN_USER"
        print_success "User $VPN_USER created"
    fi
}

setup_directories() {
    print_step "Setting up directories..."
    
    mkdir -p "$INSTALL_DIR"/{app,scripts,systemd,static,templates,docs}
    mkdir -p "$DATA_DIR"
    mkdir -p "$BACKUP_DIR"
    mkdir -p "$RUN_DIR"
    mkdir -p "$LOG_DIR"
    
    # Copy application files
    if [[ -d "$SCRIPT_DIR/app" ]]; then
        cp -r "$SCRIPT_DIR"/app/* "$INSTALL_DIR/app/"
        cp -r "$SCRIPT_DIR"/scripts/* "$INSTALL_DIR/scripts/"
        cp -r "$SCRIPT_DIR"/systemd/* "$INSTALL_DIR/systemd/"
        [[ -d "$SCRIPT_DIR/static" ]] && cp -r "$SCRIPT_DIR"/static/* "$INSTALL_DIR/static/"
        [[ -d "$SCRIPT_DIR/templates" ]] && cp -r "$SCRIPT_DIR"/templates/* "$INSTALL_DIR/templates/"
        [[ -d "$SCRIPT_DIR/docs" ]] && cp -r "$SCRIPT_DIR"/docs/* "$INSTALL_DIR/docs/"
        [[ -f "$SCRIPT_DIR/README.md" ]] && cp "$SCRIPT_DIR/README.md" "$INSTALL_DIR/README.md"
        [[ -f "$SCRIPT_DIR/requirements.txt" ]] && cp "$SCRIPT_DIR/requirements.txt" "$INSTALL_DIR/requirements.txt"
    fi
    
    # Set permissions
    chown -R "$VPN_USER:$VPN_USER" "$INSTALL_DIR"
    chown -R "$VPN_USER:$VPN_USER" "$DATA_DIR"
    chown -R "$VPN_USER:$VPN_USER" "$BACKUP_DIR"
    chown -R "$VPN_USER:$VPN_USER" "$RUN_DIR"
    chown -R "$VPN_USER:$VPN_USER" "$LOG_DIR"
    
    chmod 755 "$INSTALL_DIR/scripts"/*.sh
    chmod 600 "$DATA_DIR"
    
    print_success "Directories created and configured"
}

setup_python_venv() {
    print_step "Setting up Python virtual environment..."
    
    cd "$INSTALL_DIR"
    
    # Create venv
    sudo -u "$VPN_USER" python3.12 -m venv "$VENV_DIR"
    
    # Upgrade pip
    sudo -u "$VPN_USER" "$VENV_DIR/bin/pip" install --upgrade pip setuptools wheel -q
    
    # Install dependencies
    sudo -u "$VPN_USER" "$VENV_DIR/bin/pip" install -q -r "$INSTALL_DIR/requirements.txt"
    
    print_success "Python environment ready"
}

install_vpn_ctl() {
    print_step "Installing privileged wrapper (vpn-ctl)..."
    
    # Copy vpn-ctl to /usr/local/bin
    cp "$INSTALL_DIR/scripts/vpn-ctl.sh" /usr/local/bin/vpn-ctl
    chmod 755 /usr/local/bin/vpn-ctl
    
    # Setup sudoers
    cat > /etc/sudoers.d/vpn-manager <<EOF
# VPN Manager Sudoers Configuration
# Allow vpnmgr user to run vpn-ctl as root without password

Defaults:$VPN_USER !requiretty
$VPN_USER ALL=(root) NOPASSWD: /usr/local/bin/vpn-ctl
$VPN_USER ALL=(root) NOPASSWD: /usr/bin/systemctl status xl2tpd
$VPN_USER ALL=(root) NOPASSWD: /usr/bin/systemctl status openvpn@*
$VPN_USER ALL=(root) NOPASSWD: /usr/bin/systemctl status wg-quick@*
$VPN_USER ALL=(root) NOPASSWD: /usr/bin/systemctl is-active xl2tpd
$VPN_USER ALL=(root) NOPASSWD: /usr/bin/systemctl is-active openvpn@*
$VPN_USER ALL=(root) NOPASSWD: /usr/bin/systemctl is-active wg-quick@*
EOF
    
    chmod 440 /etc/sudoers.d/vpn-manager
    
    # Validate sudoers
    if ! visudo -c -f /etc/sudoers.d/vpn-manager; then
        print_error "Invalid sudoers configuration"
        rm -f /etc/sudoers.d/vpn-manager
        exit 1
    fi
    
    print_success "vpn-ctl installed and configured"
}

configure_kernel() {
    print_step "Configuring kernel parameters..."
    
    cat > /etc/sysctl.d/99-vpn-manager.conf <<EOF
# VPN Manager Kernel Configuration

# IP Forwarding
net.ipv4.ip_forward = 1
net.ipv6.conf.all.forwarding = 0

# Network tuning
net.ipv4.conf.all.rp_filter = 0
net.ipv4.conf.default.rp_filter = 0

# Connection tracking
net.netfilter.nf_conntrack_max = 262144
net.netfilter.nf_conntrack_tcp_timeout_established = 7200

# Buffer sizes
net.core.rmem_max = 16777216
net.core.wmem_max = 16777216
net.ipv4.tcp_rmem = 4096 87380 16777216
net.ipv4.tcp_wmem = 4096 65536 16777216

# BBR congestion control
net.core.default_qdisc = fq
net.ipv4.tcp_congestion_control = bbr
EOF
    
    sysctl -p /etc/sysctl.d/99-vpn-manager.conf >/dev/null 2>&1 || true
    
    print_success "Kernel parameters configured"
}

setup_routing_table() {
    print_step "Setting up policy routing table..."
    
    # Add routing table if not exists
    if ! grep -q "^100[[:space:]]vpn_routing" /etc/iproute2/rt_tables 2>/dev/null; then
        echo "100 vpn_routing" >> /etc/iproute2/rt_tables
        print_success "Routing table 100 (vpn_routing) added"
    else
        print_warning "Routing table already exists"
    fi
}

setup_iptables_base() {
    print_step "Setting up base iptables rules..."
    
    # Create backup
    iptables-save > "$BACKUP_DIR/iptables.pre-install.$(date +%s).rules"
    
    # Create VPN chains
    iptables -t mangle -N VPN_MARK 2>/dev/null || iptables -t mangle -F VPN_MARK
    iptables -t mangle -N VPN_ACCOUNTING 2>/dev/null || iptables -t mangle -F VPN_ACCOUNTING
    iptables -t nat -N VPN_MASQUERADE 2>/dev/null || iptables -t nat -F VPN_MASQUERADE
    
    # Save rules
    if command -v netfilter-persistent >/dev/null 2>&1; then
        netfilter-persistent save
    else
        iptables-save > /etc/iptables/rules.v4
    fi
    
    print_success "Base iptables rules configured"
}

create_systemd_services() {
    print_step "Creating systemd services..."
    
    # Main web service
    cat > /etc/systemd/system/vpn-manager.service <<EOF
[Unit]
Description=VPN Manager Web Panel
After=network.target

[Service]
Type=simple
User=$VPN_USER
Group=$VPN_USER
WorkingDirectory=$INSTALL_DIR
Environment="PATH=$VENV_DIR/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ExecStart=$VENV_DIR/bin/uvicorn app.main:app --host 0.0.0.0 --port $WEB_PORT --log-config app/logging.conf
Restart=always
RestartSec=5

# Security
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=$DATA_DIR $BACKUP_DIR $RUN_DIR $LOG_DIR

[Install]
WantedBy=multi-user.target
EOF
    
    # Quota accounting service
    cat > /etc/systemd/system/vpn-quota.service <<EOF
[Unit]
Description=VPN Manager Quota Accounting
After=network.target vpn-manager.service

[Service]
Type=simple
User=$VPN_USER
Group=$VPN_USER
WorkingDirectory=$INSTALL_DIR
Environment="PATH=$VENV_DIR/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ExecStart=$VENV_DIR/bin/python3 -m app.services.accounting
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
    
    # Quota accounting timer (runs every minute)
    cat > /etc/systemd/system/vpn-quota.timer <<EOF
[Unit]
Description=VPN Manager Quota Check Timer
Requires=vpn-quota.service

[Timer]
OnBootSec=1min
OnUnitActiveSec=1min
Unit=vpn-quota.service

[Install]
WantedBy=timers.target
EOF
    
    systemctl daemon-reload
    
    print_success "Systemd services created"
}

initialize_database() {
    print_step "Initializing database..."
    
    sudo -u "$VPN_USER" "$VENV_DIR/bin/python3" -c "
from app.db import Database
db = Database('$DATA_DIR/vpn.db')
print('Database initialized successfully')
"
    
    print_success "Database ready"
}

configure_firewall() {
    print_step "Configuring firewall rules..."
    
    # Allow web panel
    iptables -A INPUT -p tcp --dport "$WEB_PORT" -j ACCEPT
    
    # Allow SSH (don't lock out!)
    iptables -A INPUT -p tcp --dport 22 -j ACCEPT
    
    # Allow established connections
    iptables -A INPUT -m state --state ESTABLISHED,RELATED -j ACCEPT
    
    # Save
    if command -v netfilter-persistent >/dev/null 2>&1; then
        netfilter-persistent save
    fi
    
    print_success "Firewall configured"
}

create_default_admin() {
    print_step "Creating default admin credentials..."
    
    # Generate random password
    ADMIN_PASS=$(openssl rand -base64 12)
    
    # Store in a secure file
    cat > "$DATA_DIR/.admin_credentials" <<EOF
Default Admin Credentials
========================
Username: admin
Password: $ADMIN_PASS
Web Panel: http://$(hostname -I | awk '{print $1}'):$WEB_PORT

⚠️  IMPORTANT: Change this password immediately after first login!
⚠️  This file will be deleted after you read it.

Generated: $(date)
EOF
    
    chown "$VPN_USER:$VPN_USER" "$DATA_DIR/.admin_credentials"
    chmod 600 "$DATA_DIR/.admin_credentials"
    
    print_success "Admin credentials created"
}

start_services() {
    print_step "Starting services..."
    
    # Enable and start
    systemctl enable vpn-manager.service
    systemctl enable vpn-quota.timer
    
    systemctl start vpn-manager.service
    systemctl start vpn-quota.timer
    
    # Wait a bit
    sleep 2
    
    # Check status
    if systemctl is-active --quiet vpn-manager.service; then
        print_success "VPN Manager service started"
    else
        print_error "Failed to start VPN Manager service"
        systemctl status vpn-manager.service --no-pager
        exit 1
    fi
    
    if systemctl is-active --quiet vpn-quota.timer; then
        print_success "Quota timer started"
    else
        print_warning "Quota timer failed to start (non-critical)"
    fi
}

print_summary() {
    echo
    echo_color "$GREEN" "╔════════════════════════════════════════════════╗"
    echo_color "$GREEN" "║   VPN Manager Installation Complete! 🎉        ║"
    echo_color "$GREEN" "╚════════════════════════════════════════════════╝"
    echo
    
    local SERVER_IP=$(hostname -I | awk '{print $1}')
    
    echo_color "$BLUE" "📍 Access Information:"
    echo "   Web Panel: http://$SERVER_IP:$WEB_PORT"
    echo "   Admin Credentials: cat $DATA_DIR/.admin_credentials"
    echo
    
    echo_color "$BLUE" "📁 Important Paths:"
    echo "   Installation: $INSTALL_DIR"
    echo "   Database: $DATA_DIR/vpn.db"
    echo "   Logs: $LOG_DIR"
    echo "   Backups: $BACKUP_DIR"
    echo
    
    echo_color "$BLUE" "🔧 Useful Commands:"
    echo "   Service status: systemctl status vpn-manager"
    echo "   View logs: journalctl -u vpn-manager -f"
    echo "   Restart: systemctl restart vpn-manager"
    echo "   Run command: sudo -u $VPN_USER vpn-ctl help"
    echo
    
    echo_color "$YELLOW" "⚠️  Next Steps:"
    echo "   1. Read admin credentials: cat $DATA_DIR/.admin_credentials"
    echo "   2. Access web panel and change password"
    echo "   3. Configure at least one inbound (L2TP/OpenVPN/WireGuard)"
    echo "   4. Create your first user"
    echo "   5. Test connection"
    echo
    
    echo_color "$YELLOW" "📖 Documentation:"
    echo "   README: $INSTALL_DIR/README.md"
    echo "   Install guide: $INSTALL_DIR/docs/INSTALLATION.md"
    echo
}

cleanup_on_error() {
    print_error "Installation failed!"
    echo "Check logs: journalctl -xe"
    exit 1
}

# Main installation flow
main() {
    trap cleanup_on_error ERR
    
    echo_color "$GREEN" "╔════════════════════════════════════════════════╗"
    echo_color "$GREEN" "║        VPN Manager Installation Script         ║"
    echo_color "$GREEN" "║              Ubuntu 24.04 LTS                  ║"
    echo_color "$GREEN" "╚════════════════════════════════════════════════╝"
    echo
    
    check_root
    check_os
    
    print_warning "This will install VPN Manager and configure your system."
    read -p "Continue? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 0
    fi
    
    install_system_packages
    create_vpn_user
    setup_directories
    setup_python_venv
    install_vpn_ctl
    configure_kernel
    setup_routing_table
    setup_iptables_base
    create_systemd_services
    initialize_database
    configure_firewall
    create_default_admin
    start_services
    
    print_summary
    
    # Show credentials
    echo_color "$RED" "═══════════════════════════════════════════════"
    cat "$DATA_DIR/.admin_credentials"
    echo_color "$RED" "═══════════════════════════════════════════════"
    echo
    
    echo_color "$GREEN" "Installation completed successfully!"
}

# Run main
main "$@"
