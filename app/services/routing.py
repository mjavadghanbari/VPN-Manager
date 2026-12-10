"""
Policy Routing Module
مدیریت مسیریابی پیشرفته با iptables marks و ip rule
"""

import subprocess
import logging
from typing import Optional, List, Dict
from pathlib import Path

logger = logging.getLogger(__name__)


class RoutingManager:
    """Manages policy-based routing for VPN traffic"""
    
    def __init__(self, vpn_ctl_path: str = "/usr/local/bin/vpn-ctl"):
        self.vpn_ctl = vpn_ctl_path
        self.routing_table = 100
        self.table_name = "vpn_routing"
        self.mark_base = 0x100  # Starting mark for outbounds
    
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
    
    def initialize_routing(self) -> bool:
        """Initialize routing table and base rules"""
        logger.info("Initializing policy routing")
        
        # Setup routing table
        success, output = self._run_vpn_ctl(
            "setup-routing-table",
            str(self.routing_table),
            self.table_name
        )
        
        if not success:
            logger.error(f"Failed to setup routing table: {output}")
            return False
        
        logger.info("Policy routing initialized")
        return True
    
    def get_mark_for_outbound(self, outbound_id: int) -> int:
        """Calculate iptables mark for outbound"""
        return self.mark_base + outbound_id
    
    def add_user_routing_rule(self, user_ip: str, outbound_id: Optional[int]) -> bool:
        """
        Add routing rule for a user
        - If outbound_id is None: direct routing (no mark)
        - Otherwise: mark traffic and route via table 100
        """
        logger.info(f"Adding routing rule for {user_ip} -> outbound {outbound_id}")
        
        if outbound_id is None:
            # Direct routing - no special rules needed
            # Just make sure we don't have old marks
            self.remove_user_routing_rule(user_ip)
            return True
        
        # Calculate mark
        mark = self.get_mark_for_outbound(outbound_id)
        mark_hex = f"0x{mark:x}"
        
        # Add mangle rule to mark packets from this user
        success, output = self._run_vpn_ctl(
            "add-iptables-rule",
            "mangle",
            "PREROUTING",
            "-s", user_ip,
            "-j", "MARK",
            "--set-mark", mark_hex
        )
        
        if not success:
            logger.error(f"Failed to add mark rule: {output}")
            return False
        
        # Add policy routing rule (mark -> table 100)
        success, output = self._run_vpn_ctl(
            "add-ip-rule",
            "fwmark", mark_hex,
            "table", str(self.routing_table)
        )
        
        if not success:
            logger.error(f"Failed to add ip rule: {output}")
            # Cleanup mark rule
            self._run_vpn_ctl(
                "delete-iptables-rule",
                "mangle",
                "PREROUTING",
                "-s", user_ip,
                "-j", "MARK",
                "--set-mark", mark_hex
            )
            return False
        
        logger.info(f"Routing rule added: {user_ip} -> mark {mark_hex} -> table {self.routing_table}")
        return True
    
    def remove_user_routing_rule(self, user_ip: str) -> bool:
        """Remove routing rules for a user"""
        logger.info(f"Removing routing rule for {user_ip}")
        
        # Remove all mark rules for this IP
        success, output = self._run_vpn_ctl(
            "delete-iptables-rule",
            "mangle",
            "PREROUTING",
            "-s", user_ip,
            "-j", "MARK"
        )
        
        # Note: ip rules are per-mark, not per-IP, so we don't remove them
        # They'll be reused by other users with same outbound
        
        return success
    
    def setup_outbound_route(self, outbound_id: int, interface: str, gateway: Optional[str] = None) -> bool:
        """
        Setup route in table 100 for an outbound
        """
        logger.info(f"Setting up route for outbound {outbound_id} via {interface}")
        
        # Set default route in routing table
        if gateway:
            route_spec = f"default via {gateway} dev {interface}"
        else:
            route_spec = f"default dev {interface}"
        
        success, output = self._run_vpn_ctl(
            "set-route",
            str(self.routing_table),
            *route_spec.split()
        )
        
        if not success:
            logger.error(f"Failed to set route: {output}")
            return False
        
        # Setup masquerading for this interface
        success, output = self._run_vpn_ctl(
            "add-iptables-rule",
            "nat",
            "POSTROUTING",
            "-o", interface,
            "-j", "MASQUERADE"
        )
        
        if not success:
            logger.warning(f"Failed to add masquerade rule: {output}")
        
        logger.info(f"Route configured for outbound {outbound_id}")
        return True
    
    def add_traffic_accounting(self, user_ip: str, user_id: int) -> bool:
        """Add iptables rules for traffic accounting"""
        logger.info(f"Adding traffic accounting for {user_ip} (user {user_id})")
        
        # Create user-specific chain if not exists
        chain_name = f"VPN_USER_{user_id}"
        
        # Add rules to count traffic
        # Input (download)
        success1, _ = self._run_vpn_ctl(
            "add-iptables-rule",
            "mangle",
            "VPN_ACCOUNTING",
            "-d", user_ip,
            "-j", "RETURN"
        )
        
        # Output (upload)
        success2, _ = self._run_vpn_ctl(
            "add-iptables-rule",
            "mangle",
            "VPN_ACCOUNTING",
            "-s", user_ip,
            "-j", "RETURN"
        )
        
        if not success1 or not success2:
            logger.error("Failed to add accounting rules")
            return False
        
        logger.info(f"Traffic accounting enabled for {user_ip}")
        return True
    
    def remove_traffic_accounting(self, user_ip: str) -> bool:
        """Remove traffic accounting rules"""
        logger.info(f"Removing traffic accounting for {user_ip}")
        
        # Remove input rule
        self._run_vpn_ctl(
            "delete-iptables-rule",
            "mangle",
            "VPN_ACCOUNTING",
            "-d", user_ip,
            "-j", "RETURN"
        )
        
        # Remove output rule
        self._run_vpn_ctl(
            "delete-iptables-rule",
            "mangle",
            "VPN_ACCOUNTING",
            "-s", user_ip,
            "-j", "RETURN"
        )
        
        return True
    
    def get_user_traffic(self, user_ip: str) -> Dict[str, int]:
        """
        Get traffic counters for a user
        Returns: {"bytes_in": int, "bytes_out": int}
        """
        success, output = self._run_vpn_ctl(
            "get-iptables-counters",
            "VPN_ACCOUNTING"
        )
        
        if not success:
            logger.error("Failed to get traffic counters")
            return {"bytes_in": 0, "bytes_out": 0}
        
        bytes_in = 0
        bytes_out = 0
        
        # Parse output: rule_num src_ip bytes packets
        for line in output.strip().split('\n'):
            if not line.strip():
                continue
            
            parts = line.split()
            if len(parts) >= 4:
                direction_ip = parts[1]
                bytes_count = int(parts[2])
                
                if direction_ip == user_ip:
                    # Check if it's input or output by rule position
                    # This is simplified - in real implementation we'd need better parsing
                    bytes_out += bytes_count
                elif user_ip in line:
                    bytes_in += bytes_count
        
        return {
            "bytes_in": bytes_in,
            "bytes_out": bytes_out,
            "total": bytes_in + bytes_out
        }
    
    def reset_user_traffic(self, user_ip: str) -> bool:
        """Reset traffic counters for a user"""
        # Note: We reset the entire chain, not per-user
        # This is acceptable since we read and store counters every minute
        success, output = self._run_vpn_ctl(
            "reset-iptables-counters",
            "VPN_ACCOUNTING"
        )
        
        if not success:
            logger.error("Failed to reset counters")
            return False
        
        return True
    
    def apply_speed_limit(self, interface: str, download_kbps: Optional[int], 
                         upload_kbps: Optional[int]) -> bool:
        """
        Apply traffic shaping (speed limit) to interface
        Note: Per-user speed limits require more complex tc setup
        This is interface-level for now
        """
        if download_kbps is None and upload_kbps is None:
            # Remove any existing limits
            success, _ = self._run_vpn_ctl("remove-tc-limit", interface)
            return success
        
        # For simplicity, use download limit as the main constraint
        rate = download_kbps or upload_kbps or 1024
        
        success, output = self._run_vpn_ctl(
            "setup-tc-limit",
            interface,
            str(rate)
        )
        
        if not success:
            logger.error(f"Failed to apply speed limit: {output}")
            return False
        
        logger.info(f"Speed limit applied: {interface} -> {rate} kbps")
        return True
    
    def test_outbound_connectivity(self, interface: str, test_target: str = "1.1.1.1") -> tuple[bool, str]:
        """Test if outbound is working"""
        logger.info(f"Testing connectivity: {interface} -> {test_target}")
        
        success, output = self._run_vpn_ctl(
            "test-ping",
            interface,
            test_target
        )
        
        if success and "OK" in output:
            return True, "Connection successful"
        else:
            return False, f"Connection failed: {output}"
    
    def backup_iptables(self) -> Optional[str]:
        """Create iptables backup"""
        success, output = self._run_vpn_ctl("backup-iptables")
        
        if success:
            # Output contains backup filename
            backup_id = output.strip().split('/')[-1].replace('iptables.', '').replace('.rules', '')
            logger.info(f"IPTables backed up: {backup_id}")
            return backup_id
        
        logger.error("Failed to backup iptables")
        return None
    
    def restore_iptables(self, backup_id: str) -> bool:
        """Restore iptables from backup"""
        logger.warning(f"Restoring iptables from backup: {backup_id}")
        
        success, output = self._run_vpn_ctl("restore-iptables", backup_id)
        
        if not success:
            logger.error(f"Failed to restore iptables: {output}")
            return False
        
        logger.info("IPTables restored successfully")
        return True
    
    def list_backups(self) -> List[str]:
        """List available iptables backups"""
        success, output = self._run_vpn_ctl("list-backups")
        
        if not success:
            return []
        
        return [line.strip() for line in output.strip().split('\n') if line.strip()]
    
    def get_routing_info(self) -> Dict:
        """Get current routing information"""
        try:
            # Get ip rules
            result = subprocess.run(
                ["ip", "rule", "list"],
                capture_output=True,
                text=True,
                timeout=5
            )
            rules = result.stdout
            
            # Get routes in table 100
            result = subprocess.run(
                ["ip", "route", "show", "table", str(self.routing_table)],
                capture_output=True,
                text=True,
                timeout=5
            )
            routes = result.stdout
            
            return {
                "rules": rules,
                "routes": routes,
                "table": self.routing_table
            }
        except Exception as e:
            logger.error(f"Failed to get routing info: {e}")
            return {}
