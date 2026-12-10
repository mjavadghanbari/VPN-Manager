"""
OpenVPN Service Module
مدیریت سرویس OpenVPN (حالت بدون رمزنگاری برای سرعت بالا)
"""

import subprocess
import logging
from pathlib import Path
from typing import Optional, Dict, List
import secrets
import string

logger = logging.getLogger(__name__)


class OpenVPNService:
    """Manages OpenVPN server instances"""
    
    def __init__(self, vpn_ctl_path: str = "/usr/local/bin/vpn-ctl"):
        self.vpn_ctl = vpn_ctl_path
        self.config_dir = Path("/etc/openvpn/server")
        self.client_config_dir = Path("/opt/vpn-manager/data/openvpn-clients")
        self.base_subnet = "10.20"
    
    def _run_vpn_ctl(self, *args) -> tuple[bool, str]:
        """Execute vpn-ctl command"""
        try:
            result = subprocess.run(
                ["sudo", self.vpn_ctl] + list(args),
                capture_output=True,
                text=True,
                timeout=30
            )
            return result.returncode == 0, result.stdout + result.stderr
        except subprocess.TimeoutExpired:
            logger.error(f"Command timeout: {args}")
            return False, "Command timeout"
        except Exception as e:
            logger.error(f"Command failed: {e}")
            return False, str(e)
    
    def create_instance(self, inbound_id: int, listen_ip: str, listen_port: int,
                       protocol: str = "udp", subnet_third_octet: int = 20) -> tuple[bool, str]:
        """
        Create OpenVPN server instance
        
        Args:
            inbound_id: Database ID
            listen_ip: IP to bind (0.0.0.0 for all)
            listen_port: Port to listen on
            protocol: 'udp' or 'tcp'
            subnet_third_octet: Third octet for subnet (10.20.X.0/24)
        
        Returns:
            (success, message/error)
        """
        logger.info(f"Creating OpenVPN instance {inbound_id} on {listen_ip}:{listen_port}/{protocol}")
        
        # Subnet for this instance
        server_subnet = f"{self.base_subnet}.{subnet_third_octet}.0"
        server_netmask = "255.255.255.0"
        
        # Configuration file
        config_name = f"server-{inbound_id}.conf"
        config_path = self.config_dir / config_name
        
        # Generate server config (NO ENCRYPTION MODE for performance)
        config_content = f"""# OpenVPN Server Instance {inbound_id}
# WARNING: cipher none - no encryption for maximum performance
# Use only on trusted networks

port {listen_port}
proto {protocol}
dev tun-ovpn{inbound_id}
dev-type tun

# Network
server {server_subnet} {server_netmask}
topology subnet
ifconfig-pool-persist /var/log/openvpn/ipp-{inbound_id}.txt

# No encryption (maximum speed)
cipher none
auth none

# Compression
comp-lzo adaptive
push "comp-lzo adaptive"

# DNS
push "dhcp-option DNS 8.8.8.8"
push "dhcp-option DNS 1.1.1.1"

# Routing
push "redirect-gateway def1 bypass-dhcp"

# Client config
client-config-dir /etc/openvpn/server/ccd-{inbound_id}
client-to-client
duplicate-cn

# Connection
keepalive 10 120
persist-key
persist-tun

# Privileges
user nobody
group nogroup

# Logging
status /var/log/openvpn/status-{inbound_id}.log
log-append /var/log/openvpn/server-{inbound_id}.log
verb 3
mute 20

# Management interface
management 127.0.0.1 {7500 + inbound_id} /etc/openvpn/server/mgmt-{inbound_id}.pwd

# TLS-less mode (pre-shared key)
secret /etc/openvpn/server/static-{inbound_id}.key
"""
        
        try:
            # Create client config directory
            ccd_dir = Path(f"/etc/openvpn/server/ccd-{inbound_id}")
            self._run_vpn_ctl("create-directory", str(ccd_dir))
            
            # Generate static key (pre-shared key for tls-less mode)
            static_key_path = f"/etc/openvpn/server/static-{inbound_id}.key"
            success, output = self._run_vpn_ctl(
                "generate-openvpn-key",
                static_key_path
            )
            
            if not success:
                logger.error(f"Failed to generate static key: {output}")
                return False, f"Failed to generate key: {output}"
            
            # Generate management password
            mgmt_pwd = self._generate_random_string(32)
            mgmt_pwd_path = f"/etc/openvpn/server/mgmt-{inbound_id}.pwd"
            temp_mgmt = f"/tmp/mgmt-{inbound_id}.pwd"
            
            with open(temp_mgmt, 'w') as f:
                f.write(mgmt_pwd)
            
            self._run_vpn_ctl("write-config", temp_mgmt, mgmt_pwd_path)
            self._run_vpn_ctl("set-permissions", mgmt_pwd_path, "600")
            
            # Write config file
            temp_config = f"/tmp/openvpn-server-{inbound_id}.conf"
            with open(temp_config, 'w') as f:
                f.write(config_content)
            
            success, output = self._run_vpn_ctl(
                "write-config",
                temp_config,
                str(config_path)
            )
            
            if not success:
                logger.error(f"Failed to write config: {output}")
                return False, f"Failed to write config: {output}"
            
            # Enable and start service
            service_name = f"openvpn-server@server-{inbound_id}"
            
            success, output = self._run_vpn_ctl(
                "service-control",
                "enable",
                service_name
            )
            
            if not success:
                logger.warning(f"Failed to enable service: {output}")
            
            success, output = self._run_vpn_ctl(
                "service-control",
                "start",
                service_name
            )
            
            if not success:
                logger.error(f"Failed to start service: {output}")
                return False, f"Failed to start service: {output}"
            
            logger.info(f"OpenVPN instance {inbound_id} created successfully")
            return True, f"OpenVPN instance created on {listen_ip}:{listen_port}/{protocol}"
        
        except Exception as e:
            logger.error(f"Failed to create OpenVPN instance: {e}")
            return False, str(e)
    
    def delete_instance(self, inbound_id: int) -> bool:
        """Delete OpenVPN instance"""
        logger.info(f"Deleting OpenVPN instance {inbound_id}")
        
        service_name = f"openvpn-server@server-{inbound_id}"
        
        # Stop and disable service
        self._run_vpn_ctl("service-control", "stop", service_name)
        self._run_vpn_ctl("service-control", "disable", service_name)
        
        # Remove config files
        config_path = self.config_dir / f"server-{inbound_id}.conf"
        static_key = f"/etc/openvpn/server/static-{inbound_id}.key"
        mgmt_pwd = f"/etc/openvpn/server/mgmt-{inbound_id}.pwd"
        ccd_dir = f"/etc/openvpn/server/ccd-{inbound_id}"
        
        self._run_vpn_ctl("delete-file", str(config_path))
        self._run_vpn_ctl("delete-file", static_key)
        self._run_vpn_ctl("delete-file", mgmt_pwd)
        self._run_vpn_ctl("delete-directory", ccd_dir)
        
        logger.info(f"OpenVPN instance {inbound_id} deleted")
        return True
    
    def generate_client_config(self, inbound_id: int, username: str, 
                              server_ip: str, server_port: int, 
                              protocol: str = "udp") -> Optional[str]:
        """
        Generate client configuration file
        
        Returns:
            Client config content as string
        """
        logger.info(f"Generating client config for {username} on instance {inbound_id}")
        
        # Read static key
        static_key_path = f"/etc/openvpn/server/static-{inbound_id}.key"
        
        try:
            with open(static_key_path) as f:
                static_key_content = f.read()
        except Exception as e:
            logger.error(f"Failed to read static key: {e}")
            return None
        
        # Generate client config
        client_config = f"""# OpenVPN Client Config for {username}
# Instance: {inbound_id}
# WARNING: No encryption mode

client
dev tun
proto {protocol}
remote {server_ip} {server_port}

resolv-retry infinite
nobind
persist-key
persist-tun

# No encryption
cipher none
auth none

# Compression
comp-lzo adaptive

# Logging
verb 3
mute 20

# Static key
<secret>
{static_key_content}</secret>
"""
        
        # Save to client config directory
        self.client_config_dir.mkdir(parents=True, exist_ok=True)
        client_file = self.client_config_dir / f"{username}-instance{inbound_id}.ovpn"
        
        with open(client_file, 'w') as f:
            f.write(client_config)
        
        logger.info(f"Client config generated: {client_file}")
        return client_config
    
    def add_user(self, username: str, inbound_id: int, assigned_ip: Optional[str] = None) -> bool:
        """
        Add user (create client-specific config in ccd directory)
        
        Args:
            username: Username
            inbound_id: Inbound ID
            assigned_ip: Optional static IP for this user
        """
        logger.info(f"Adding OpenVPN user: {username} to instance {inbound_id}")
        
        if assigned_ip:
            # Create client config with static IP
            ccd_path = f"/etc/openvpn/server/ccd-{inbound_id}/{username}"
            
            # Calculate network address (must be /30)
            # OpenVPN requires network address, not host address
            # For simplicity, we'll use ifconfig-push
            ip_parts = assigned_ip.split('.')
            last_octet = int(ip_parts[3])
            
            # Round down to nearest 4 (OpenVPN requirement for point-to-point)
            network_octet = (last_octet // 4) * 4 + 1
            client_octet = network_octet + 1
            
            network_ip = f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}.{network_octet}"
            client_ip = f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}.{client_octet}"
            
            ccd_content = f"ifconfig-push {client_ip} {network_ip}\n"
            
            temp_ccd = f"/tmp/ccd-{username}"
            with open(temp_ccd, 'w') as f:
                f.write(ccd_content)
            
            success, output = self._run_vpn_ctl(
                "write-config",
                temp_ccd,
                ccd_path
            )
            
            if not success:
                logger.error(f"Failed to write client config: {output}")
                return False
        
        logger.info(f"OpenVPN user {username} added")
        return True
    
    def remove_user(self, username: str, inbound_id: int) -> bool:
        """Remove user (delete client config)"""
        logger.info(f"Removing OpenVPN user: {username}")
        
        ccd_path = f"/etc/openvpn/server/ccd-{inbound_id}/{username}"
        
        success, output = self._run_vpn_ctl("delete-file", ccd_path)
        
        if not success:
            logger.warning(f"Failed to remove client config: {output}")
        
        logger.info(f"OpenVPN user {username} removed")
        return True
    
    def get_instance_status(self, inbound_id: int) -> Dict:
        """Get status of OpenVPN instance"""
        service_name = f"openvpn-server@server-{inbound_id}"
        
        success, output = self._run_vpn_ctl(
            "service-control",
            "status",
            service_name
        )
        
        is_running = success and "active (running)" in output.lower()
        
        return {
            "running": is_running,
            "service": service_name,
            "output": output
        }
    
    def restart_instance(self, inbound_id: int) -> bool:
        """Restart OpenVPN instance"""
        logger.info(f"Restarting OpenVPN instance {inbound_id}")
        
        service_name = f"openvpn-server@server-{inbound_id}"
        
        success, output = self._run_vpn_ctl(
            "service-control",
            "restart",
            service_name
        )
        
        if not success:
            logger.error(f"Failed to restart: {output}")
            return False
        
        logger.info(f"OpenVPN instance {inbound_id} restarted")
        return True
    
    def get_connected_users(self, inbound_id: int) -> List[Dict]:
        """
        Get list of connected users via management interface
        """
        mgmt_port = 7500 + inbound_id
        
        try:
            # Connect to management interface
            import socket
            
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect(('127.0.0.1', mgmt_port))
            
            # Read password requirement
            sock.recv(1024)
            
            # Send status command
            sock.sendall(b"status\n")
            
            # Read response
            response = b""
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                response += chunk
                if b"END" in response:
                    break
            
            sock.close()
            
            # Parse response (simplified)
            users = []
            lines = response.decode('utf-8').split('\n')
            
            for line in lines:
                if ',' in line and 'CLIENT_LIST' in line:
                    parts = line.split(',')
                    if len(parts) > 3:
                        users.append({
                            "username": parts[1],
                            "real_ip": parts[2],
                            "virtual_ip": parts[3]
                        })
            
            return users
        
        except Exception as e:
            logger.error(f"Failed to get connected users: {e}")
            return []
    
    def test_connection(self, inbound_id: int) -> tuple[bool, str]:
        """Test if OpenVPN server is accepting connections"""
        status = self.get_instance_status(inbound_id)
        
        if not status['running']:
            return False, "Service not running"
        
        # Check if interface exists
        interface = f"tun-ovpn{inbound_id}"
        
        result = subprocess.run(
            ["ip", "link", "show", interface],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            return True, f"OpenVPN running with interface {interface}"
        else:
            return False, f"Interface {interface} not found"
    
    def allocate_ip_for_user(self, inbound_id: int, subnet_third_octet: int, offset: int) -> str:
        """
        Allocate IP address for a user
        
        Args:
            inbound_id: Inbound ID
            subnet_third_octet: Third octet of subnet
            offset: User offset (1-250)
        
        Returns:
            IP address (e.g., "10.20.20.11")
        """
        ip_offset = 10 + offset
        
        if ip_offset > 250:
            raise ValueError(f"IP offset {ip_offset} exceeds limit (250)")
        
        return f"{self.base_subnet}.{subnet_third_octet}.{ip_offset}"
    
    def _generate_random_string(self, length: int) -> str:
        """Generate random string"""
        alphabet = string.ascii_letters + string.digits
        return ''.join(secrets.choice(alphabet) for _ in range(length))
