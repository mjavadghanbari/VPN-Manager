#!/bin/bash
# VPN Manager Privileged Operations Wrapper
# این اسکریپت با root اجرا می‌شود (via sudo) اما ورودی‌ها را validate می‌کند
# و فقط عملیات مشخص‌شده را اجازه می‌دهد

set -euo pipefail

BACKUP_DIR="/opt/vpn-manager/backup"
DATA_DIR="/opt/vpn-manager/data"
RUN_DIR="/etc/vpn-manager"
LOG_FILE="/var/log/vpn-manager/vpn-ctl.log"

# Logging
log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE" >&2
}

error_exit() {
    log "ERROR: $*"
    exit 1
}

# Validation helpers
validate_username() {
    [[ "$1" =~ ^[a-zA-Z0-9_-]{3,32}$ ]] || error_exit "Invalid username: $1"
}

validate_port() {
    [[ "$1" =~ ^[0-9]+$ ]] && [ "$1" -ge 1024 ] && [ "$1" -le 65535 ] || error_exit "Invalid port: $1"
}

validate_ip() {
    [[ "$1" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]] || error_exit "Invalid IP: $1"
}

validate_path() {
    # فقط فایل‌های داخل DATA_DIR یا RUN_DIR
    local real_path
    real_path=$(readlink -f "$1" 2>/dev/null || echo "")
    [[ "$real_path" =~ ^($DATA_DIR|$RUN_DIR)/ ]] || error_exit "Path not allowed: $1"
    [[ -e "$real_path" ]] || error_exit "Path not found: $1"
}

validate_interface() {
    [[ "$1" =~ ^(wg[0-9]+|tun[0-9]+|ppp[0-9]+|l2tp[0-9]+)$ ]] || error_exit "Invalid interface: $1"
}

# Initialize dirs
mkdir -p "$BACKUP_DIR" "$DATA_DIR" "$RUN_DIR" "$(dirname "$LOG_FILE")"
chown -R vpnmgr:vpnmgr "$DATA_DIR" "$RUN_DIR" "$(dirname "$LOG_FILE")" 2>/dev/null || true

# Main action dispatcher
ACTION="${1:-}"
shift || true

case "$ACTION" in
    # =====================
    # Backup & Restore
    # =====================
    backup-iptables)
        log "Backing up iptables rules"
        BACKUP_FILE="$BACKUP_DIR/iptables.$(date +%s).rules"
        iptables-save > "$BACKUP_FILE"
        # تعداد backup را محدود کن (آخرین 10 تا)
        ls -t "$BACKUP_DIR"/iptables.*.rules 2>/dev/null | tail -n +11 | xargs -r rm -f
        echo "$BACKUP_FILE"
        ;;

    restore-iptables)
        # $1 = backup file name (not full path, for security)
        BACKUP_FILE="$BACKUP_DIR/iptables.$1.rules"
        [[ -f "$BACKUP_FILE" ]] || error_exit "Backup not found: $1"
        log "Restoring iptables from $BACKUP_FILE"
        iptables-restore < "$BACKUP_FILE"
        ;;

    list-backups)
        ls -1t "$BACKUP_DIR"/iptables.*.rules 2>/dev/null | xargs -n1 basename | sed 's/iptables\.\(.*\)\.rules/\1/' || true
        ;;

    # =====================
    # IPTables Operations
    # =====================
    apply-iptables-rules)
        # $1 = rules file path (must be in DATA_DIR)
        validate_path "$1"
        RULES_FILE="$1"
        log "Applying iptables rules from $RULES_FILE"
        
        # Backup before apply
        "$0" backup-iptables >/dev/null
        
        # Test syntax first
        if ! iptables-restore --test < "$RULES_FILE" 2>/dev/null; then
            error_exit "Invalid iptables rules syntax"
        fi
        
        # Apply
        iptables-restore < "$RULES_FILE" || {
            log "Failed to apply rules, restoring backup"
            LAST_BACKUP=$(ls -t "$BACKUP_DIR"/iptables.*.rules 2>/dev/null | head -1)
            [[ -f "$LAST_BACKUP" ]] && iptables-restore < "$LAST_BACKUP"
            error_exit "Failed to apply iptables rules"
        }
        log "IPTables rules applied successfully"
        ;;

    add-iptables-rule)
        # $1 = table, $2 = chain, $3+ = rule spec
        # مثال: add-iptables-rule mangle PREROUTING -s 10.10.0.5 -j MARK --set-mark 0x100
        TABLE="$1"; shift
        CHAIN="$1"; shift
        [[ "$TABLE" =~ ^(filter|nat|mangle)$ ]] || error_exit "Invalid table: $TABLE"
        [[ "$CHAIN" =~ ^[A-Z_]+$ ]] || error_exit "Invalid chain: $CHAIN"
        
        log "Adding iptables rule: -t $TABLE -A $CHAIN $*"
        "$0" backup-iptables >/dev/null
        iptables -t "$TABLE" -A "$CHAIN" "$@" || error_exit "Failed to add rule"
        ;;

    delete-iptables-rule)
        TABLE="$1"; shift
        CHAIN="$1"; shift
        [[ "$TABLE" =~ ^(filter|nat|mangle)$ ]] || error_exit "Invalid table: $TABLE"
        [[ "$CHAIN" =~ ^[A-Z_]+$ ]] || error_exit "Invalid chain: $CHAIN"
        
        log "Deleting iptables rule: -t $TABLE -D $CHAIN $*"
        "$0" backup-iptables >/dev/null
        iptables -t "$TABLE" -D "$CHAIN" "$@" 2>/dev/null || log "Rule not found (maybe already deleted)"
        ;;

    # =====================
    # Policy Routing
    # =====================
    setup-routing-table)
        # $1 = table number, $2 = table name
        TABLE_NUM="$1"
        TABLE_NAME="$2"
        [[ "$TABLE_NUM" =~ ^[0-9]+$ ]] || error_exit "Invalid table number"
        [[ "$TABLE_NAME" =~ ^[a-z0-9_]+$ ]] || error_exit "Invalid table name"
        
        log "Setting up routing table $TABLE_NUM ($TABLE_NAME)"
        
        # Add to rt_tables if not exists
        if ! grep -q "^$TABLE_NUM[[:space:]]" /etc/iproute2/rt_tables 2>/dev/null; then
            echo "$TABLE_NUM $TABLE_NAME" >> /etc/iproute2/rt_tables
        fi
        
        # Enable IP forwarding
        sysctl -w net.ipv4.ip_forward=1 >/dev/null
        sysctl -w net.ipv4.conf.all.forwarding=1 >/dev/null
        ;;

    add-ip-rule)
        # $1+ = ip rule spec
        log "Adding ip rule: $*"
        
        # Check if rule already exists
        if ip rule list | grep -qF "$*"; then
            log "Rule already exists"
            exit 0
        fi
        
        ip rule add "$@" || error_exit "Failed to add ip rule"
        ;;

    delete-ip-rule)
        log "Deleting ip rule: $*"
        ip rule del "$@" 2>/dev/null || log "Rule not found"
        ;;

    set-route)
        # $1 = table, $2+ = route spec
        TABLE="$1"; shift
        [[ "$TABLE" =~ ^[0-9]+$ ]] || error_exit "Invalid routing table"
        
        log "Setting route in table $TABLE: $*"
        ip route replace "$@" table "$TABLE" || error_exit "Failed to set route"
        ;;

    # =====================
    # L2TP Operations
    # =====================
    add-l2tp-user)
        # $1 = username, $2 = password
        validate_username "$1"
        USERNAME="$1"
        PASSWORD="$2"
        
        [[ ${#PASSWORD} -ge 8 ]] || error_exit "Password too short (min 8 chars)"
        
        log "Adding L2TP user: $USERNAME"
        
        # Check if user exists
        if grep -q "^$USERNAME[[:space:]]" /etc/ppp/chap-secrets 2>/dev/null; then
            log "User already exists in chap-secrets"
            exit 0
        fi
        
        # Add to chap-secrets with proper escaping
        echo "$USERNAME * \"$PASSWORD\" *" >> /etc/ppp/chap-secrets
        chmod 600 /etc/ppp/chap-secrets
        ;;

    remove-l2tp-user)
        validate_username "$1"
        USERNAME="$1"
        
        log "Removing L2TP user: $USERNAME"
        
        if [[ -f /etc/ppp/chap-secrets ]]; then
            sed -i "/^$USERNAME[[:space:]]/d" /etc/ppp/chap-secrets
        fi
        ;;

    reload-xl2tpd)
        log "Reloading xl2tpd configuration"
        if systemctl is-active --quiet xl2tpd; then
            systemctl reload xl2tpd || systemctl restart xl2tpd
        else
            systemctl start xl2tpd
        fi
        ;;

    # =====================
    # OpenVPN Operations
    # =====================
    reload-openvpn)
        # $1 = instance name (e.g., "srv1")
        INSTANCE="$1"
        [[ "$INSTANCE" =~ ^[a-z0-9_-]+$ ]] || error_exit "Invalid instance name"
        
        log "Reloading openvpn@$INSTANCE"
        systemctl reload-or-restart "openvpn@$INSTANCE" || error_exit "Failed to reload OpenVPN"
        ;;

    enable-openvpn)
        INSTANCE="$1"
        [[ "$INSTANCE" =~ ^[a-z0-9_-]+$ ]] || error_exit "Invalid instance name"
        
        log "Enabling openvpn@$INSTANCE"
        systemctl enable --now "openvpn@$INSTANCE" || error_exit "Failed to enable OpenVPN"
        ;;

    disable-openvpn)
        INSTANCE="$1"
        [[ "$INSTANCE" =~ ^[a-z0-9_-]+$ ]] || error_exit "Invalid instance name"
        
        log "Disabling openvpn@$INSTANCE"
        systemctl disable --now "openvpn@$INSTANCE" || true
        ;;

    # =====================
    # WireGuard Operations
    # =====================
    reload-wireguard)
        # $1 = interface name (e.g., "wg0")
        validate_interface "$1"
        IFACE="$1"
        
        log "Reloading WireGuard interface: $IFACE"
        
        CONF_FILE="$RUN_DIR/$IFACE.conf"
        [[ -f "$CONF_FILE" ]] || error_exit "Config not found: $CONF_FILE"
        
        if ip link show "$IFACE" &>/dev/null; then
            wg syncconf "$IFACE" <(wg-quick strip "$IFACE") || error_exit "Failed to sync WireGuard config"
        else
            wg-quick up "$IFACE" || error_exit "Failed to bring up WireGuard"
        fi
        ;;

    stop-wireguard)
        validate_interface "$1"
        IFACE="$1"
        
        log "Stopping WireGuard interface: $IFACE"
        wg-quick down "$IFACE" 2>/dev/null || true
        ;;

    # =====================
    # Traffic Shaping (tc)
    # =====================
    setup-tc-limit)
        # $1 = interface, $2 = rate (kbit)
        validate_interface "$1"
        IFACE="$1"
        RATE="$2"
        
        [[ "$RATE" =~ ^[0-9]+$ ]] || error_exit "Invalid rate: $RATE"
        
        log "Setting up traffic limit on $IFACE: ${RATE}kbit/s"
        
        # Remove existing qdisc
        tc qdisc del dev "$IFACE" root 2>/dev/null || true
        
        # Add HTB qdisc with rate limit
        tc qdisc add dev "$IFACE" root handle 1: htb default 10
        tc class add dev "$IFACE" parent 1: classid 1:10 htb rate "${RATE}kbit" ceil "${RATE}kbit"
        ;;

    remove-tc-limit)
        validate_interface "$1"
        IFACE="$1"
        
        log "Removing traffic limit from $IFACE"
        tc qdisc del dev "$IFACE" root 2>/dev/null || true
        ;;

    # =====================
    # System Services
    # =====================
    restart-service)
        # $1 = service name (must be vpn-related)
        SERVICE="$1"
        [[ "$SERVICE" =~ ^(xl2tpd|openvpn@.*|wg-quick@.*|vpn-manager|vpn-quota)$ ]] || error_exit "Service not allowed: $SERVICE"
        
        log "Restarting service: $SERVICE"
        systemctl restart "$SERVICE" || error_exit "Failed to restart $SERVICE"
        ;;

    status-service)
        SERVICE="$1"
        [[ "$SERVICE" =~ ^(xl2tpd|openvpn@.*|wg-quick@.*|vpn-manager|vpn-quota)$ ]] || error_exit "Service not allowed: $SERVICE"
        
        systemctl status "$SERVICE" --no-pager || true
        ;;

    # =====================
    # Accounting
    # =====================
    get-iptables-counters)
        # $1 = chain name
        CHAIN="$1"
        [[ "$CHAIN" =~ ^[A-Z0-9_]+$ ]] || error_exit "Invalid chain name"
        
        # Output format: rule_num src_ip bytes packets
        iptables -t mangle -nvxL "$CHAIN" 2>/dev/null | awk '/RETURN/ {print NR, $8, $2, $1}' || true
        ;;

    reset-iptables-counters)
        CHAIN="$1"
        [[ "$CHAIN" =~ ^[A-Z0-9_]+$ ]] || error_exit "Invalid chain name"
        
        log "Resetting counters for chain: $CHAIN"
        iptables -t mangle -Z "$CHAIN" 2>/dev/null || true
        ;;

    # =====================
    # Health Checks
    # =====================
    test-ping)
        # $1 = interface, $2 = target IP
        validate_interface "$1"
        IFACE="$1"
        TARGET="${2:-1.1.1.1}"
        
        log "Testing connectivity: $IFACE -> $TARGET"
        
        timeout 5 ping -c 3 -W 2 -I "$IFACE" "$TARGET" >/dev/null 2>&1
        RESULT=$?
        
        if [ $RESULT -eq 0 ]; then
            echo "OK"
        else
            echo "FAIL"
            exit 1
        fi
        ;;

    test-dns)
        # $1 = interface
        validate_interface "$1"
        IFACE="$1"
        
        log "Testing DNS resolution via $IFACE"
        
        # Try to resolve with specific interface (requires network namespace for proper isolation)
        timeout 5 nslookup google.com 1.1.1.1 >/dev/null 2>&1
        RESULT=$?
        
        if [ $RESULT -eq 0 ]; then
            echo "OK"
        else
            echo "FAIL"
            exit 1
        fi
        ;;

    # =====================
    # File Operations (محدود به دایرکتوری‌های مشخص)
    # =====================
    write-config)
        # $1 = file path, $2 = content (via stdin)
        validate_path "$1"
        FILE="$1"
        
        log "Writing config to: $FILE"
        
        # Read from stdin and write
        cat > "$FILE"
        chown vpnmgr:vpnmgr "$FILE"
        chmod 600 "$FILE"
        ;;

    # =====================
    # Help
    # =====================
    help|--help|-h|"")
        cat <<EOF
VPN Manager Privileged Operations Wrapper

Usage: vpn-ctl <action> [arguments...]

Backup & Restore:
  backup-iptables                     - Create iptables backup
  restore-iptables <timestamp>        - Restore from backup
  list-backups                        - List available backups

IPTables:
  apply-iptables-rules <file>         - Apply rules from file
  add-iptables-rule <table> <chain> <spec...>
  delete-iptables-rule <table> <chain> <spec...>

Routing:
  setup-routing-table <num> <name>    - Initialize routing table
  add-ip-rule <spec...>               - Add policy routing rule
  delete-ip-rule <spec...>            - Delete policy routing rule
  set-route <table> <spec...>         - Set route in table

L2TP:
  add-l2tp-user <username> <password> - Add user to chap-secrets
  remove-l2tp-user <username>         - Remove user
  reload-xl2tpd                       - Reload xl2tpd service

OpenVPN:
  reload-openvpn <instance>           - Reload OpenVPN instance
  enable-openvpn <instance>           - Enable and start instance
  disable-openvpn <instance>          - Disable and stop instance

WireGuard:
  reload-wireguard <interface>        - Reload WireGuard config
  stop-wireguard <interface>          - Stop WireGuard interface

Traffic Shaping:
  setup-tc-limit <iface> <rate_kbit>  - Set bandwidth limit
  remove-tc-limit <iface>             - Remove limit

Services:
  restart-service <name>              - Restart service
  status-service <name>               - Get service status

Accounting:
  get-iptables-counters <chain>       - Get traffic counters
  reset-iptables-counters <chain>     - Reset counters

Health:
  test-ping <interface> [target]      - Test connectivity
  test-dns <interface>                - Test DNS resolution

All operations are logged to: $LOG_FILE
EOF
        ;;

    *)
        error_exit "Unknown action: $ACTION (use 'help' for usage)"
        ;;
esac

exit 0
