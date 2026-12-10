"""
WireGuard Service Module
مدیریت سرویس WireGuard
"""

import subprocess
import logging
from pathlib import Path
from typing import Optional, Dict, List, Tuple
import secrets

logger = logging.getLogger(__name__)


class WireGuardService:
    """Manages WireGuard server instances"""
    
    def __init__(self, vpn_ctl_path: str = "/usr/local/bin/vpn-ctl"):
        self.vpn_ctl = vpn_ctl_path
        self.config_dir = Path("/etc/wireguard")
        self.keys_dir = Path("/opt/vpn-manager/data/wireguard-keys")
        self.base_subnet = "10.30"
    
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
    
    def generate_keypair(self) -> Optional[Tuple[str, str]]:
        """
        Generate WireGuard keypair
        
        Returns:
            (private_key, public_key) or None on failure
        """
        try:
            # Generate private key
            result = subprocess.run(
                ["wg", "genkey"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                logger.error("Failed to generate private key")
                return None
            
            private_key = result.stdout.strip()
            
            # Generate public key from private key
            result = subprocess.run(
                ["wg", "pubkey"],
                input=private_key,
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                logger.error("Failed to generate public key")
                return None
            
            public_key = result.stdout.strip()
            
            return private_key, public_key
        
        except Exception as e:
            logger.error(f"Keypair generation failed: {e}")
            return None
    
    def create_instance(self, inbound_id: int, listen_port: int,
                       subnet_third_octet: int = 30) -> tuple[bool, str]:
        """
        Create WireGuard server instance
        
        Args:
            inbound_id: Database ID
            listen_port: UDP port to listen on
            subnet_third_octet: Third octet for subnet (10.30.X.0/24)
        
        Returns:
            (success, message/error)
        """
        logger.info(f"Creating WireGuard instance {inbound_id} on port {listen_port}")
        
        # Generate server keypair
        keypair = self.generate_keypair()
        if not keypair:
            return False, "Failed to generate keypair"
        
        server_private_key, server_public_key = keypair
        
        # Store keys securely
        self.keys_dir.mkdir(parents=True, exist_ok=True)
        
        private_key_file = self.keys_dir / f"server-{inbound_id}.private"
        public_key_file = self.keys_dir / f"server-{inbound_id}.public"
        
        with open(private_key_file, 'w') as f:
            f.write(server_private_key)
        private_key_file.chmod(0o600)
        
        with open(public_key_file, 'w') as f:
            f.write(server_public_key)
        public_key_file.chmod(0o644)
        
        # Server IP
        server_ip = f"{self.base_subnet}.{subnet_third_octet}.1"
        
        # Interface name
        interface_name = f"wg{inbound_id}"
        
        # Generate config
        config_content = f"""# WireGuard Server Instance {inbound_id}
[Interface]
Address = {server_ip}/24
ListenPort = {listen_port}
PrivateKey = {server_private_key}

# Save config allows persistent peer storage
SaveConfig = false

# Forward traffic
PostUp = iptables -A FORWARD -i {interface_name} -j ACCEPT; iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
PostDown = iptables -D FORWARD -i {interface_name} -j ACCEPT; iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE

# Peers will be added below
"""
        
        # Write config
        config_path = self.config_dir / f"{interface_name}.conf"
        temp_config = f"/tmp/wg-{inbound_id}.conf"
        
        try:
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
            
            # Set proper permissions
            self._run_vpn_ctl("set-permissions", str(config_path), "600")
            
            # Enable and start interface
            success, output = self._run_vpn_ctl(
                "wireguard-control",
                "up",
                interface_name
            )
            
            if not success:
                logger.error(f"Failed to start interface: {output}")
                return False, f"Failed to start interface: {output}"
            
            # Enable systemd service for persistence
            service_name = f"wg-quick@{interface_name}"
            
            self._run_vpn_ctl("service-control", "enable", service_name)
            
            logger.info(f"WireGuard instance {inbound_id} created successfully")
            return True, f"WireGuard instance created on port {listen_port} (interface: {interface_name})"
        
        except Exception as e:
            logger.error(f"Failed to create WireGuard instance: {e}")
            return False, str(e)
    
    def delete_instance(self, inbound_id: int) -> bool:
        """Delete WireGuard instance"""
        logger.info(f"Deleting WireGuard instance {inbound_id}")
        
        interface_name = f"wg{inbound_id}"
        service_name = f"wg-quick@{interface_name}"
        
        # Stop and disable service
        self._run_vpn_ctl("service-control", "stop", service_name)
        self._run_vpn_ctl("service-control", "disable", service_name)
        
        # Bring down interface
        self._run_vpn_ctl("wireguard-control", "down", interface_name)
        
        # Remove config
        config_path = self.config_dir / f"{interface_name}.conf"
        self._run_vpn_ctl("delete-file", str(config_path))
        
        # Remove keys
        private_key_file = self.keys_dir / f"server-{inbound_id}.private"
        public_key_file = self.keys_dir / f"server-{inbound_id}.public"
        
        self._run_vpn_ctl("delete-file", str(private_key_file))
        self._run_vpn_ctl("delete-file", str(public_key_file))
        
        logger.info(f"WireGuard instance {inbound_id} deleted")
        return True
    
    def add_peer(self, inbound_id: int, username: str, public_key: str, 
                allowed_ip: str, preshared_key: Optional[str] = None) -> bool:
        """
        Add peer to WireGuard interface
        
        Args:
            inbound_id: Inbound ID
            username: Username (for comments)
            public_key: Client's public key
            allowed_ip: IP address to assign (e.g., "10.30.30.11/32")
            preshared_key: Optional pre-shared key for additional security
        """
        logger.info(f"Adding WireGuard peer: {username} to instance {inbound_id}")
        
        interface_name = f"wg{inbound_id}"
        
        # Add peer using wg command
        cmd_args = [
            "wireguard-control",
            "add-peer",
            interface_name,
            public_key,
            allowed_ip
        ]
        
        if preshared_key:
            cmd_args.extend(["preshared-key", preshared_key])
        
        success, output = self._run_vpn_ctl(*cmd_args)
        
        if not success:
            logger.error(f"Failed to add peer: {output}")
            return False
        
        # Also update config file for persistence
        self._update_config_add_peer(inbound_id, username, public_key, allowed_ip, preshared_key)
        
        logger.info(f"WireGuard peer {username} added")
        return True
    
    def remove_peer(self, inbound_id: int, public_key: str) -> bool:
        """Remove peer from WireGuard interface"""
        logger.info(f"Removing WireGuard peer with key {public_key[:16]}...")
        
        interface_name = f"wg{inbound_id}"
        
        success, output = self._run_vpn_ctl(
            "wireguard-control",
            "remove-peer",
            interface_name,
            public_key
        )
        
        if not success:
            logger.error(f"Failed to remove peer: {output}")
            return False
        
        # Update config file
        self._update_config_remove_peer(inbound_id, public_key)
        
        logger.info(f"WireGuard peer removed")
        return True
    
    def _update_config_add_peer(self, inbound_id: int, username: str, 
                               public_key: str, allowed_ip: str, 
                               preshared_key: Optional[str] = None):
        """Update config file to add peer (for persistence)"""
        interface_name = f"wg{inbound_id}"
        config_path = self.config_dir / f"{interface_name}.conf"
        
        try:
            with open(config_path, 'a') as f:
                f.write(f"\n# Peer: {username}\n")
                f.write("[Peer]\n")
                f.write(f"PublicKey = {public_key}\n")
                f.write(f"AllowedIPs = {allowed_ip}\n")
                
                if preshared_key:
                    f.write(f"PresharedKey = {preshared_key}\n")
                
                f.write("\n")
        except Exception as e:
            logger.error(f"Failed to update config: {e}")
    
    def _update_config_remove_peer(self, inbound_id: int, public_key: str):
        """Update config file to remove peer"""
        interface_name = f"wg{inbound_id}"
        config_path = self.config_dir / f"{interface_name}.conf"
        
        try:
            with open(config_path, 'r') as f:
                lines = f.readlines()
            
            # Find and remove peer section
            new_lines = []
            skip = False
            
            for line in lines:
                if f"PublicKey = {public_key}" in line:
                    skip = True
                    # Also remove the comment line before [Peer]
                    if new_lines and new_lines[-1].startswith("# Peer:"):
                        new_lines.pop()
                    if new_lines and new_lines[-1].strip() == "":
                        new_lines.pop()
                    continue
                
                if skip and line.strip() == "":
                    skip = False
                    continue
                
                if not skip:
                    new_lines.append(line)
            
            with open(config_path, 'w') as f:
                f.writelines(new_lines)
        
        except Exception as e:
            logger.error(f"Failed to update config: {e}")
    
    def generate_client_config(self, inbound_id: int, username: str, 
                              server_public_key: str, server_endpoint: str, 
                              server_port: int, client_private_key: str, 
                              client_ip: str) -> str:
        """
        Generate WireGuard client configuration
        
        Args:
            inbound_id: Inbound ID
            username: Username
            server_public_key: Server's public key
            server_endpoint: Server IP/hostname
            server_port: Server port
            client_private_key: Client's private key
            client_ip: Client's tunnel IP (e.g., "10.30.30.11")
        
        Returns:
            Client config content
        """
        logger.info(f"Generating WireGuard client config for {username}")
        
        client_config = f"""# WireGuard Client Config
# User: {username}
# Instance: {inbound_id}

[Interface]
PrivateKey = {client_private_key}
Address = {client_ip}/24
DNS = 8.8.8.8, 1.1.1.1

[Peer]
PublicKey = {server_public_key}
Endpoint = {server_endpoint}:{server_port}
AllowedIPs = 0.0.0.0/0
PersistentKeepalive = 25
"""
        
        return client_config
    
    def get_server_public_key(self, inbound_id: int) -> Optional[str]:
        """Get server's public key"""
        public_key_file = self.keys_dir / f"server-{inbound_id}.public"
        
        try:
            with open(public_key_file) as f:
                return f.read().strip()
        except Exception as e:
            logger.error(f"Failed to read public key: {e}")
            return None
    
    def get_instance_status(self, inbound_id: int) -> Dict:
        """Get status of WireGuard instance"""
        interface_name = f"wg{inbound_id}"
        
        # Check if interface exists
        result = subprocess.run(
            ["ip", "link", "show", interface_name],
            capture_output=True,
            text=True
        )
        
        is_running = result.returncode == 0
        
        # Get WireGuard status
        peers_info = []
        if is_running:
            try:
                result = subprocess.run(
                    ["sudo", "wg", "show", interface_name],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                peers_info = result.stdout
            except Exception as e:
                logger.error(f"Failed to get wg status: {e}")
        
        return {
            "running": is_running,
            "interface": interface_name,
            "peers_info": peers_info
        }
    
    def restart_instance(self, inbound_id: int) -> bool:
        """Restart WireGuard instance"""
        logger.info(f"Restarting WireGuard instance {inbound_id}")
        
        interface_name = f"wg{inbound_id}"
        
        # Bring down
        self._run_vpn_ctl("wireguard-control", "down", interface_name)
        
        # Bring up
        success, output = self._run_vpn_ctl("wireguard-control", "up", interface_name)
        
        if not success:
            logger.error(f"Failed to restart: {output}")
            return False
        
        logger.info(f"WireGuard instance {inbound_id} restarted")
        return True
    
    def get_connected_peers(self, inbound_id: int) -> List[Dict]:
        """
        Get list of connected peers with traffic stats
        """
        interface_name = f"wg{inbound_id}"
        
        try:
            result = subprocess.run(
                ["sudo", "wg", "show", interface_name, "dump"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                return []
            
            peers = []
            lines = result.stdout.strip().split('\n')[1:]  # Skip header
            
            for line in lines:
                parts = line.split('\t')
                if len(parts) >= 6:
                    peers.append({
                        "public_key": parts[0],
                        "preshared_key": parts[1] != "(none)",
                        "endpoint": parts[2],
                        "allowed_ips": parts[3],
                        "latest_handshake": int(parts[4]) if parts[4] != "0" else None,
                        "transfer_rx": int(parts[5]),
                        "transfer_tx": int(parts[6]) if len(parts) > 6 else 0
                    })
            
            return peers
        
        except Exception as e:
            logger.error(f"Failed to get connected peers: {e}")
            return []
    
    def test_connection(self, inbound_id: int) -> tuple[bool, str]:
        """Test if WireGuard interface is working"""
        status = self.get_instance_status(inbound_id)
        
        if not status['running']:
            return False, "Interface not running"
        
        interface_name = f"wg{inbound_id}"
        
        # Check if interface has IP
        result = subprocess.run(
            ["ip", "addr", "show", interface_name],
            capture_output=True,
            text=True
        )
        
        if "inet " in result.stdout:
            return True, f"WireGuard interface {interface_name} is up"
        else:
            return False, f"Interface {interface_name} has no IP"
    
    def allocate_ip_for_user(self, inbound_id: int, subnet_third_octet: int, offset: int) -> str:
        """
        Allocate IP address for a user
        
        Args:
            inbound_id: Inbound ID
            subnet_third_octet: Third octet of subnet
            offset: User offset (1-250)
        
        Returns:
            IP address (e.g., "10.30.30.11")
        """
        ip_offset = 10 + offset
        
        if ip_offset > 250:
            raise ValueError(f"IP offset {ip_offset} exceeds limit (250)")
        
        return f"{self.base_subnet}.{subnet_third_octet}.{ip_offset}"
