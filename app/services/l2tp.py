"""
L2TP Service Module
مدیریت سرویس L2TP با استفاده از xl2tpd
"""

import subprocess
import logging
from pathlib import Path
from typing import Optional, Dict, List
import secrets
import string

logger = logging.getLogger(__name__)


class L2TPService:
    """Manages L2TP server instances using xl2tpd"""
    
    def __init__(self, vpn_ctl_path: str = "/usr/local/bin/vpn-ctl"):
        self.vpn_ctl = vpn_ctl_path
        self.config_dir = Path("/etc/xl2tpd")
        self.chap_secrets = Path("/etc/ppp/chap-secrets")
        self.base_subnet = "10.10"
    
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
    
    def generate_password(self, length: int = 16) -> str:
        """Generate random password for L2TP users"""
        alphabet = string.ascii_letters + string.digits
        return ''.join(secrets.choice(alphabet) for _ in range(length))
    
    def create_instance(self, inbound_id: int, listen_ip: str, listen_port: int,
                       subnet_third_octet: int = 10) -> tuple[bool, str]:
        """
        Create L2TP server instance
        
        Args:
            inbound_id: Database ID of inbound
            listen_ip: IP address to bind (0.0.0.0 for all)
            listen_port: Port to listen on
            subnet_third_octet: Third octet for IP pool (10.10.X.0/24)
        
        Returns:
            (success, message/error)
        """
        logger.info(f"Creating L2TP instance {inbound_id} on {listen_ip}:{listen_port}")
        
        # Generate config file name
        config_name = f"xl2tpd-{inbound_id}.conf"
        config_path = self.config_dir / config_name
        
        # IP range for this instance
        ip_range_start = f"{self.base_subnet}.{subnet_third_octet}.10"
        ip_range_end = f"{self.base_subnet}.{subnet_third_octet}.250"
        local_ip = f"{self.base_subnet}.{subnet_third_octet}.1"
        
        # Generate xl2tpd configuration
        config_content = f"""[global]
listen-addr = {listen_ip}
port = {listen_port}
access control = no
auth file = /etc/ppp/chap-secrets

[lns default]
ip range = {ip_range_start}-{ip_range_end}
local ip = {local_ip}
require chap = yes
refuse pap = yes
require authentication = yes
name = l2tp-{inbound_id}
ppp debug = no
pppoptfile = /etc/ppp/options.xl2tpd-{inbound_id}
length bit = yes
"""
        
        # Generate PPP options file
        ppp_options = f"""require-mschap-v2
ms-dns 8.8.8.8
ms-dns 1.1.1.1
asyncmap 0
auth
lock
hide-password
local
name l2tp-{inbound_id}
proxyarp
lcp-echo-interval 30
lcp-echo-failure 4
mtu 1400
mru 1400
"""
        
        try:
            # Write config files using vpn-ctl
            # First write xl2tpd config
            temp_config = f"/tmp/xl2tpd-{inbound_id}.conf"
            with open(temp_config, 'w') as f:
                f.write(config_content)
            
            success, output = self._run_vpn_ctl(
                "write-config",
                temp_config,
                str(config_path)
            )
            
            if not success:
                logger.error(f"Failed to write xl2tpd config: {output}")
                return False, f"Failed to write config: {output}"
            
            # Write PPP options
            temp_ppp = f"/tmp/options.xl2tpd-{inbound_id}"
            ppp_path = f"/etc/ppp/options.xl2tpd-{inbound_id}"
            
            with open(temp_ppp, 'w') as f:
                f.write(ppp_options)
            
            success, output = self._run_vpn_ctl(
                "write-config",
                temp_ppp,
                ppp_path
            )
            
            if not success:
                logger.error(f"Failed to write PPP options: {output}")
                return False, f"Failed to write PPP options: {output}"
            
            # Create systemd service for this instance
            service_name = f"xl2tpd@{inbound_id}"
            success, output = self._run_vpn_ctl(
                "create-l2tp-service",
                str(inbound_id),
                str(config_path)
            )
            
            if not success:
                logger.error(f"Failed to create service: {output}")
                return False, f"Failed to create service: {output}"
            
            # Start the service
            success, output = self._run_vpn_ctl(
                "service-control",
                "start",
                service_name
            )
            
            if not success:
                logger.error(f"Failed to start service: {output}")
                return False, f"Failed to start service: {output}"
            
            logger.info(f"L2TP instance {inbound_id} created successfully")
            return True, f"L2TP instance created on {listen_ip}:{listen_port}"
        
        except Exception as e:
            logger.error(f"Failed to create L2TP instance: {e}")
            return False, str(e)
    
    def delete_instance(self, inbound_id: int) -> bool:
        """Delete L2TP instance"""
        logger.info(f"Deleting L2TP instance {inbound_id}")
        
        service_name = f"xl2tpd@{inbound_id}"
        
        # Stop service
        self._run_vpn_ctl("service-control", "stop", service_name)
        
        # Disable service
        self._run_vpn_ctl("service-control", "disable", service_name)
        
        # Remove config files
        config_path = self.config_dir / f"xl2tpd-{inbound_id}.conf"
        ppp_options = f"/etc/ppp/options.xl2tpd-{inbound_id}"
        
        success1, _ = self._run_vpn_ctl("delete-file", str(config_path))
        success2, _ = self._run_vpn_ctl("delete-file", ppp_options)
        
        logger.info(f"L2TP instance {inbound_id} deleted")
        return success1 and success2
    
    def add_user(self, username: str, password: str, inbound_id: int) -> bool:
        """
        Add user to chap-secrets
        
        Format: username  servername  password  ip
        """
        logger.info(f"Adding L2TP user: {username} for instance {inbound_id}")
        
        server_name = f"l2tp-{inbound_id}"
        
        success, output = self._run_vpn_ctl(
            "add-l2tp-user",
            username,
            server_name,
            password,
            "*"  # Allow any IP
        )
        
        if not success:
            logger.error(f"Failed to add user: {output}")
            return False
        
        logger.info(f"L2TP user {username} added")
        return True
    
    def remove_user(self, username: str, inbound_id: int) -> bool:
        """Remove user from chap-secrets"""
        logger.info(f"Removing L2TP user: {username}")
        
        server_name = f"l2tp-{inbound_id}"
        
        success, output = self._run_vpn_ctl(
            "remove-l2tp-user",
            username,
            server_name
        )
        
        if not success:
            logger.error(f"Failed to remove user: {output}")
            return False
        
        logger.info(f"L2TP user {username} removed")
        return True
    
    def update_user_password(self, username: str, new_password: str, inbound_id: int) -> bool:
        """Update user password"""
        logger.info(f"Updating password for L2TP user: {username}")
        
        # Remove and re-add (simplest approach)
        self.remove_user(username, inbound_id)
        return self.add_user(username, new_password, inbound_id)
    
    def get_instance_status(self, inbound_id: int) -> Dict:
        """Get status of L2TP instance"""
        service_name = f"xl2tpd@{inbound_id}"
        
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
        """Restart L2TP instance"""
        logger.info(f"Restarting L2TP instance {inbound_id}")
        
        service_name = f"xl2tpd@{inbound_id}"
        
        success, output = self._run_vpn_ctl(
            "service-control",
            "restart",
            service_name
        )
        
        if not success:
            logger.error(f"Failed to restart: {output}")
            return False
        
        logger.info(f"L2TP instance {inbound_id} restarted")
        return True
    
    def get_connected_users(self, inbound_id: int) -> List[Dict]:
        """
        Get list of connected users
        Parse /var/run/xl2tpd/l2tp-control or use xl2tpd-control
        """
        # This is complex and depends on xl2tpd internals
        # For v1, we'll return empty list and implement later
        logger.debug("get_connected_users not fully implemented in v1")
        return []
    
    def test_connection(self, inbound_id: int) -> tuple[bool, str]:
        """Test if L2TP server is accepting connections"""
        # Check if service is running
        status = self.get_instance_status(inbound_id)
        
        if not status['running']:
            return False, "Service not running"
        
        # Check if port is listening
        config_path = self.config_dir / f"xl2tpd-{inbound_id}.conf"
        
        if not config_path.exists():
            return False, "Config file not found"
        
        # Read port from config
        try:
            with open(config_path) as f:
                for line in f:
                    if line.startswith("port"):
                        port = line.split("=")[1].strip()
                        
                        # Check if port is listening
                        result = subprocess.run(
                            ["ss", "-ulnp", f"sport = :{port}"],
                            capture_output=True,
                            text=True,
                            timeout=5
                        )
                        
                        if "xl2tpd" in result.stdout:
                            return True, f"L2TP listening on port {port}"
                        else:
                            return False, f"Port {port} not listening"
        except Exception as e:
            logger.error(f"Test failed: {e}")
            return False, str(e)
        
        return False, "Could not determine status"
    
    def allocate_ip_for_user(self, inbound_id: int, subnet_third_octet: int, offset: int) -> str:
        """
        Allocate IP address for a user
        
        Args:
            inbound_id: Inbound ID
            subnet_third_octet: Third octet of subnet
            offset: User offset (1-250)
        
        Returns:
            IP address (e.g., "10.10.10.11")
        """
        # Start from .10 to avoid gateway (.1) and reserved IPs
        ip_offset = 10 + offset
        
        if ip_offset > 250:
            raise ValueError(f"IP offset {ip_offset} exceeds limit (250)")
        
        return f"{self.base_subnet}.{subnet_third_octet}.{ip_offset}"
    
    def get_subnet_info(self, inbound_id: int) -> Optional[Dict]:
        """Get subnet information from config"""
        config_path = self.config_dir / f"xl2tpd-{inbound_id}.conf"
        
        if not config_path.exists():
            return None
        
        try:
            with open(config_path) as f:
                content = f.read()
                
                # Parse IP range
                for line in content.split('\n'):
                    if line.startswith("ip range"):
                        ip_range = line.split("=")[1].strip()
                        start_ip, end_ip = ip_range.split("-")
                        
                        return {
                            "start_ip": start_ip.strip(),
                            "end_ip": end_ip.strip(),
                            "config_path": str(config_path)
                        }
        except Exception as e:
            logger.error(f"Failed to parse config: {e}")
        
        return None
