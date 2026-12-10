"""
Traffic Accounting Service
سرویس محاسبه و کنترل کوتای ترافیک
این سرویس هر دقیقه اجرا می‌شود (via systemd timer)
"""

import sys
import time
import logging
from datetime import datetime
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.db import Database
from app.services.routing import RoutingManager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/vpn-manager/quota.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class QuotaEnforcer:
    """Enforces traffic quotas for users"""
    
    def __init__(self, db: Database, routing: RoutingManager):
        self.db = db
        self.routing = routing
    
    def collect_traffic_stats(self):
        """Collect traffic stats from iptables and update database"""
        logger.info("Collecting traffic statistics...")
        
        users = self.db.list_users(enabled_only=True)
        updated_count = 0
        
        for user in users:
            if not user.get('assigned_ip'):
                continue
            
            user_ip = user['assigned_ip']
            user_id = user['id']
            
            # Get current counters from iptables
            traffic = self.routing.get_user_traffic(user_ip)
            
            if traffic['total'] == 0:
                continue
            
            # Log to database
            self.db.log_traffic(
                user_id=user_id,
                bytes_in=traffic['bytes_in'],
                bytes_out=traffic['bytes_out']
            )
            
            # Update user's total usage
            self.db.increment_user_traffic(user_id, traffic['total'])
            
            updated_count += 1
            
            logger.debug(f"User {user['username']}: +{traffic['total']/1024/1024:.2f} MB")
        
        # Reset iptables counters after collection
        if updated_count > 0:
            self.routing.reset_user_traffic("")
        
        logger.info(f"Traffic stats collected for {updated_count} users")
    
    def check_quotas(self):
        """Check and enforce quota limits"""
        logger.info("Checking quota limits...")
        
        users = self.db.list_users(enabled_only=True)
        disabled_count = 0
        
        for user in users:
            user_id = user['id']
            username = user['username']
            
            # Skip if no limit set
            if user['traffic_limit_gb'] is None:
                continue
            
            # Check if exceeded
            used_gb = user['traffic_used_gb']
            limit_gb = user['traffic_limit_gb']
            
            if used_gb >= limit_gb:
                logger.warning(f"User {username} exceeded quota: {used_gb:.2f}/{limit_gb:.2f} GB")
                
                # Disable user
                self.db.update_user(user_id, enabled=False)
                
                # Remove routing rules
                if user.get('assigned_ip'):
                    self.routing.remove_user_routing_rule(user['assigned_ip'])
                    self.routing.remove_traffic_accounting(user['assigned_ip'])
                
                disabled_count += 1
                
                logger.info(f"User {username} disabled due to quota exceeded")
            
            # Soft warning at 90%
            elif used_gb >= limit_gb * 0.9:
                percentage = (used_gb / limit_gb) * 100
                logger.info(f"User {username} near quota limit: {percentage:.1f}%")
        
        logger.info(f"Quota check completed: {disabled_count} users disabled")
    
    def check_expirations(self):
        """Check and disable expired users"""
        logger.info("Checking user expirations...")
        
        users = self.db.list_users(enabled_only=True)
        disabled_count = 0
        
        now = datetime.now()
        
        for user in users:
            if user['expiry_date'] is None:
                continue
            
            expiry = datetime.fromisoformat(user['expiry_date'])
            
            if expiry < now:
                user_id = user['id']
                username = user['username']
                
                logger.warning(f"User {username} expired on {expiry}")
                
                # Disable user
                self.db.update_user(user_id, enabled=False)
                
                # Remove routing rules
                if user.get('assigned_ip'):
                    self.routing.remove_user_routing_rule(user['assigned_ip'])
                    self.routing.remove_traffic_accounting(user['assigned_ip'])
                
                disabled_count += 1
                
                logger.info(f"User {username} disabled due to expiration")
        
        logger.info(f"Expiration check completed: {disabled_count} users disabled")
    
    def run_once(self):
        """Run one cycle of accounting"""
        try:
            self.collect_traffic_stats()
            self.check_quotas()
            self.check_expirations()
        except Exception as e:
            logger.error(f"Error in accounting cycle: {e}", exc_info=True)
    
    def run_daemon(self, interval: int = 60):
        """Run as daemon (continuous loop)"""
        logger.info(f"Starting quota enforcer daemon (interval: {interval}s)")
        
        while True:
            try:
                self.run_once()
            except Exception as e:
                logger.error(f"Fatal error in daemon: {e}", exc_info=True)
            
            time.sleep(interval)


def main():
    """Main entry point"""
    logger.info("VPN Quota Accounting Service starting...")
    
    try:
        # Initialize components
        db = Database('/opt/vpn-manager/data/vpn.db')
        routing = RoutingManager()
        enforcer = QuotaEnforcer(db, routing)
        
        # Check if running as one-shot or daemon
        if len(sys.argv) > 1 and sys.argv[1] == '--once':
            logger.info("Running in one-shot mode")
            enforcer.run_once()
        else:
            logger.info("Running in daemon mode")
            
            # Get interval from config (default 60 seconds)
            interval = db.get_config('quota_check_interval', 60)
            enforcer.run_daemon(interval)
    
    except KeyboardInterrupt:
        logger.info("Quota service stopped by user")
    except Exception as e:
        logger.error(f"Failed to start quota service: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
