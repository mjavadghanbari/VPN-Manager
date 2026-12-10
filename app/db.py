"""
Database Layer with SQLite + WAL mode
همه عملیات‌های پایگاه داده با transaction-safety
"""

import sqlite3
import json
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path
import logging
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_path: str = "/opt/vpn-manager/data/vpn.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Create connection with proper settings"""
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        
        # Enable WAL mode for better concurrency
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        
        return conn
    
    @contextmanager
    def transaction(self):
        """Context manager for transactions"""
        conn = self._get_connection()
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Transaction failed: {e}")
            raise
        finally:
            conn.close()
    
    def _init_db(self):
        """Initialize database schema"""
        with self.transaction() as conn:
            # Inbounds table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS inbounds (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    protocol TEXT NOT NULL,
                    name TEXT NOT NULL UNIQUE,
                    port INTEGER NOT NULL UNIQUE,
                    subnet TEXT NOT NULL UNIQUE,
                    enabled INTEGER DEFAULT 1,
                    config TEXT NOT NULL DEFAULT '{}',
                    service_status TEXT DEFAULT 'inactive',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Outbounds table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS outbounds (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    type TEXT NOT NULL,
                    enabled INTEGER DEFAULT 1,
                    priority INTEGER DEFAULT 100,
                    config TEXT NOT NULL DEFAULT '{}',
                    connection_status TEXT DEFAULT 'inactive',
                    last_test_at TIMESTAMP,
                    last_test_result TEXT,
                    interface_name TEXT,
                    public_ip TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Users table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password TEXT NOT NULL,
                    inbound_id INTEGER NOT NULL,
                    traffic_limit_gb REAL,
                    expiry_date TIMESTAMP,
                    download_speed INTEGER,
                    upload_speed INTEGER,
                    outbound_id INTEGER,
                    description TEXT,
                    enabled INTEGER DEFAULT 1,
                    assigned_ip TEXT,
                    traffic_used_gb REAL DEFAULT 0.0,
                    last_connected_at TIMESTAMP,
                    total_connections INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (inbound_id) REFERENCES inbounds(id) ON DELETE CASCADE,
                    FOREIGN KEY (outbound_id) REFERENCES outbounds(id) ON DELETE SET NULL
                )
            """)
            
            # Traffic logs table (for accounting)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS traffic_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    bytes_in INTEGER NOT NULL,
                    bytes_out INTEGER NOT NULL,
                    total_bytes INTEGER NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            """)
            
            # Connection logs table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS connection_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    inbound_id INTEGER NOT NULL,
                    connected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    disconnected_at TIMESTAMP,
                    client_ip TEXT,
                    bytes_transferred INTEGER DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (inbound_id) REFERENCES inbounds(id) ON DELETE CASCADE
                )
            """)
            
            # System logs table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    level TEXT NOT NULL,
                    component TEXT NOT NULL,
                    message TEXT NOT NULL,
                    details TEXT
                )
            """)
            
            # Backups table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS backups (
                    id TEXT PRIMARY KEY,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    description TEXT,
                    size_bytes INTEGER,
                    includes TEXT NOT NULL
                )
            """)
            
            # System config table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_config (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Indexes for performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_inbound ON users(inbound_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_outbound ON users(outbound_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_traffic_logs_user ON traffic_logs(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_traffic_logs_timestamp ON traffic_logs(timestamp)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_connection_logs_user ON connection_logs(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_system_logs_timestamp ON system_logs(timestamp)")
            
            logger.info("Database initialized successfully")
    
    # ==================== Helper Methods ====================
    
    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        """Convert sqlite3.Row to dict"""
        if row is None:
            return None
        return dict(row)
    
    def _parse_json_field(self, row: Dict, field: str):
        """Parse JSON field in row"""
        if row and field in row and row[field]:
            try:
                row[field] = json.loads(row[field])
            except (json.JSONDecodeError, TypeError):
                row[field] = {}
        return row
    
    # ==================== Inbound Operations ====================
    
    def create_inbound(self, protocol: str, name: str, port: int, subnet: str, 
                       config: dict = None, enabled: bool = True) -> int:
        """Create new inbound"""
        with self.transaction() as conn:
            cursor = conn.execute("""
                INSERT INTO inbounds (protocol, name, port, subnet, config, enabled)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (protocol, name, port, subnet, json.dumps(config or {}), int(enabled)))
            
            self._log_system("info", "inbound", f"Created inbound: {name} ({protocol}:{port})")
            return cursor.lastrowid
    
    def get_inbound(self, inbound_id: int) -> Optional[Dict]:
        """Get inbound by ID"""
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM inbounds WHERE id = ?", (inbound_id,)).fetchone()
            if row:
                result = self._row_to_dict(row)
                return self._parse_json_field(result, 'config')
            return None
    
    def get_inbound_by_name(self, name: str) -> Optional[Dict]:
        """Get inbound by name"""
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM inbounds WHERE name = ?", (name,)).fetchone()
            if row:
                result = self._row_to_dict(row)
                return self._parse_json_field(result, 'config')
            return None
    
    def list_inbounds(self, enabled_only: bool = False) -> List[Dict]:
        """List all inbounds"""
        with self.transaction() as conn:
            query = "SELECT * FROM inbounds"
            if enabled_only:
                query += " WHERE enabled = 1"
            query += " ORDER BY created_at DESC"
            
            rows = conn.execute(query).fetchall()
            results = [self._row_to_dict(row) for row in rows]
            return [self._parse_json_field(r, 'config') for r in results]
    
    def update_inbound(self, inbound_id: int, **kwargs) -> bool:
        """Update inbound"""
        allowed_fields = ['name', 'port', 'subnet', 'config', 'enabled', 'service_status']
        updates = []
        values = []
        
        for key, value in kwargs.items():
            if key in allowed_fields:
                if key == 'config':
                    value = json.dumps(value)
                elif key == 'enabled':
                    value = int(value)
                updates.append(f"{key} = ?")
                values.append(value)
        
        if not updates:
            return False
        
        updates.append("updated_at = CURRENT_TIMESTAMP")
        values.append(inbound_id)
        
        with self.transaction() as conn:
            conn.execute(f"""
                UPDATE inbounds 
                SET {', '.join(updates)}
                WHERE id = ?
            """, values)
            
            return conn.total_changes > 0
    
    def delete_inbound(self, inbound_id: int) -> bool:
        """Delete inbound"""
        with self.transaction() as conn:
            # Check if any users are using this inbound
            count = conn.execute("SELECT COUNT(*) FROM users WHERE inbound_id = ?", 
                               (inbound_id,)).fetchone()[0]
            if count > 0:
                raise ValueError(f"Cannot delete inbound: {count} users are using it")
            
            conn.execute("DELETE FROM inbounds WHERE id = ?", (inbound_id,))
            self._log_system("warning", "inbound", f"Deleted inbound ID: {inbound_id}")
            return conn.total_changes > 0
    
    def get_inbound_stats(self, inbound_id: int) -> Dict:
        """Get statistics for an inbound"""
        with self.transaction() as conn:
            stats = conn.execute("""
                SELECT 
                    COUNT(*) as total_users,
                    SUM(CASE WHEN enabled = 1 THEN 1 ELSE 0 END) as active_users,
                    SUM(traffic_used_gb) as total_traffic_gb
                FROM users
                WHERE inbound_id = ?
            """, (inbound_id,)).fetchone()
            
            return self._row_to_dict(stats) if stats else {}
    
    # ==================== Outbound Operations ====================
    
    def create_outbound(self, name: str, type: str, config: dict = None, 
                       enabled: bool = True, priority: int = 100) -> int:
        """Create new outbound"""
        with self.transaction() as conn:
            cursor = conn.execute("""
                INSERT INTO outbounds (name, type, config, enabled, priority)
                VALUES (?, ?, ?, ?, ?)
            """, (name, type, json.dumps(config or {}), int(enabled), priority))
            
            self._log_system("info", "outbound", f"Created outbound: {name} ({type})")
            return cursor.lastrowid
    
    def get_outbound(self, outbound_id: int) -> Optional[Dict]:
        """Get outbound by ID"""
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM outbounds WHERE id = ?", (outbound_id,)).fetchone()
            if row:
                result = self._row_to_dict(row)
                return self._parse_json_field(result, 'config')
            return None
    
    def get_outbound_by_name(self, name: str) -> Optional[Dict]:
        """Get outbound by name"""
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM outbounds WHERE name = ?", (name,)).fetchone()
            if row:
                result = self._row_to_dict(row)
                return self._parse_json_field(result, 'config')
            return None
    
    def list_outbounds(self, enabled_only: bool = False) -> List[Dict]:
        """List all outbounds"""
        with self.transaction() as conn:
            query = "SELECT * FROM outbounds"
            if enabled_only:
                query += " WHERE enabled = 1"
            query += " ORDER BY priority ASC, created_at DESC"
            
            rows = conn.execute(query).fetchall()
            results = [self._row_to_dict(row) for row in rows]
            return [self._parse_json_field(r, 'config') for r in results]
    
    def update_outbound(self, outbound_id: int, **kwargs) -> bool:
        """Update outbound"""
        allowed_fields = ['name', 'type', 'config', 'enabled', 'priority', 
                         'connection_status', 'last_test_result', 'interface_name', 'public_ip']
        updates = []
        values = []
        
        for key, value in kwargs.items():
            if key in allowed_fields:
                if key == 'config':
                    value = json.dumps(value)
                elif key == 'enabled':
                    value = int(value)
                updates.append(f"{key} = ?")
                values.append(value)
        
        if 'last_test_result' in kwargs:
            updates.append("last_test_at = CURRENT_TIMESTAMP")
        
        if not updates:
            return False
        
        updates.append("updated_at = CURRENT_TIMESTAMP")
        values.append(outbound_id)
        
        with self.transaction() as conn:
            conn.execute(f"""
                UPDATE outbounds 
                SET {', '.join(updates)}
                WHERE id = ?
            """, values)
            
            return conn.total_changes > 0
    
    def delete_outbound(self, outbound_id: int) -> bool:
        """Delete outbound"""
        with self.transaction() as conn:
            # Set users using this outbound to NULL (direct routing)
            conn.execute("UPDATE users SET outbound_id = NULL WHERE outbound_id = ?", 
                        (outbound_id,))
            
            conn.execute("DELETE FROM outbounds WHERE id = ?", (outbound_id,))
            self._log_system("warning", "outbound", f"Deleted outbound ID: {outbound_id}")
            return conn.total_changes > 0
    
    # ==================== User Operations ====================
    
    def create_user(self, username: str, password: str, inbound_id: int,
                   traffic_limit_gb: Optional[float] = None,
                   expiry_date: Optional[datetime] = None,
                   download_speed: Optional[int] = None,
                   upload_speed: Optional[int] = None,
                   outbound_id: Optional[int] = None,
                   description: Optional[str] = None,
                   enabled: bool = True,
                   assigned_ip: Optional[str] = None) -> int:
        """Create new user"""
        with self.transaction() as conn:
            cursor = conn.execute("""
                INSERT INTO users (
                    username, password, inbound_id, traffic_limit_gb, expiry_date,
                    download_speed, upload_speed, outbound_id, description, enabled, assigned_ip
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (username, password, inbound_id, traffic_limit_gb, expiry_date,
                 download_speed, upload_speed, outbound_id, description, int(enabled), assigned_ip))
            
            self._log_system("info", "user", f"Created user: {username}")
            return cursor.lastrowid
    
    def get_user(self, user_id: int) -> Optional[Dict]:
        """Get user by ID"""
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return self._row_to_dict(row) if row else None
    
    def get_user_by_username(self, username: str) -> Optional[Dict]:
        """Get user by username"""
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            return self._row_to_dict(row) if row else None
    
    def list_users(self, inbound_id: Optional[int] = None, 
                  enabled_only: bool = False) -> List[Dict]:
        """List users"""
        with self.transaction() as conn:
            query = "SELECT * FROM users WHERE 1=1"
            params = []
            
            if inbound_id is not None:
                query += " AND inbound_id = ?"
                params.append(inbound_id)
            
            if enabled_only:
                query += " AND enabled = 1"
            
            query += " ORDER BY created_at DESC"
            
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_dict(row) for row in rows]
    
    def update_user(self, user_id: int, **kwargs) -> bool:
        """Update user"""
        allowed_fields = ['password', 'traffic_limit_gb', 'expiry_date', 
                         'download_speed', 'upload_speed', 'outbound_id',
                         'description', 'enabled', 'assigned_ip', 'traffic_used_gb',
                         'last_connected_at', 'total_connections']
        updates = []
        values = []
        
        for key, value in kwargs.items():
            if key in allowed_fields:
                if key == 'enabled':
                    value = int(value)
                updates.append(f"{key} = ?")
                values.append(value)
        
        if not updates:
            return False
        
        updates.append("updated_at = CURRENT_TIMESTAMP")
        values.append(user_id)
        
        with self.transaction() as conn:
            conn.execute(f"""
                UPDATE users 
                SET {', '.join(updates)}
                WHERE id = ?
            """, values)
            
            return conn.total_changes > 0
    
    def delete_user(self, user_id: int) -> bool:
        """Delete user"""
        with self.transaction() as conn:
            user = self.get_user(user_id)
            if user:
                conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
                self._log_system("warning", "user", f"Deleted user: {user['username']}")
                return conn.total_changes > 0
            return False
    
    def increment_user_traffic(self, user_id: int, bytes_added: int):
        """Increment user's traffic usage"""
        gb_added = bytes_added / (1024 ** 3)
        with self.transaction() as conn:
            conn.execute("""
                UPDATE users 
                SET traffic_used_gb = traffic_used_gb + ?
                WHERE id = ?
            """, (gb_added, user_id))
    
    def get_user_status(self, user_id: int) -> str:
        """Calculate user status"""
        user = self.get_user(user_id)
        if not user:
            return "unknown"
        
        if not user['enabled']:
            return "disabled"
        
        # Check expiry
        if user['expiry_date']:
            expiry = datetime.fromisoformat(user['expiry_date'])
            if expiry < datetime.now():
                return "expired"
        
        # Check quota
        if user['traffic_limit_gb'] is not None:
            if user['traffic_used_gb'] >= user['traffic_limit_gb']:
                return "quota_exceeded"
        
        return "active"
    
    # ==================== Traffic Logging ====================
    
    def log_traffic(self, user_id: int, bytes_in: int, bytes_out: int):
        """Log traffic for a user"""
        total_bytes = bytes_in + bytes_out
        with self.transaction() as conn:
            conn.execute("""
                INSERT INTO traffic_logs (user_id, bytes_in, bytes_out, total_bytes)
                VALUES (?, ?, ?, ?)
            """, (user_id, bytes_in, bytes_out, total_bytes))
    
    def get_user_traffic_summary(self, user_id: int, 
                                 start_date: Optional[datetime] = None,
                                 end_date: Optional[datetime] = None) -> Dict:
        """Get traffic summary for user"""
        with self.transaction() as conn:
            query = """
                SELECT 
                    SUM(bytes_in) as total_in,
                    SUM(bytes_out) as total_out,
                    SUM(total_bytes) as total_bytes,
                    COUNT(*) as log_count
                FROM traffic_logs
                WHERE user_id = ?
            """
            params = [user_id]
            
            if start_date:
                query += " AND timestamp >= ?"
                params.append(start_date)
            
            if end_date:
                query += " AND timestamp <= ?"
                params.append(end_date)
            
            row = conn.execute(query, params).fetchone()
            return self._row_to_dict(row) if row else {}
    
    # ==================== System Logging ====================
    
    def _log_system(self, level: str, component: str, message: str, details: dict = None):
        """Internal system logging"""
        try:
            with self._get_connection() as conn:
                conn.execute("""
                    INSERT INTO system_logs (level, component, message, details)
                    VALUES (?, ?, ?, ?)
                """, (level, component, message, json.dumps(details) if details else None))
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to log to database: {e}")
    
    def get_system_logs(self, limit: int = 100, level: Optional[str] = None,
                       component: Optional[str] = None) -> List[Dict]:
        """Get system logs"""
        with self.transaction() as conn:
            query = "SELECT * FROM system_logs WHERE 1=1"
            params = []
            
            if level:
                query += " AND level = ?"
                params.append(level)
            
            if component:
                query += " AND component = ?"
                params.append(component)
            
            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)
            
            rows = conn.execute(query, params).fetchall()
            results = [self._row_to_dict(row) for row in rows]
            return [self._parse_json_field(r, 'details') for r in results]
    
    # ==================== Statistics ====================
    
    def get_dashboard_stats(self) -> Dict:
        """Get dashboard statistics"""
        with self.transaction() as conn:
            # User stats
            user_stats = conn.execute("""
                SELECT 
                    COUNT(*) as total_users,
                    SUM(CASE WHEN enabled = 1 THEN 1 ELSE 0 END) as active_users,
                    SUM(traffic_used_gb) as total_traffic_gb
                FROM users
            """).fetchone()
            
            # Inbound stats
            inbound_stats = conn.execute("""
                SELECT 
                    COUNT(*) as total_inbounds,
                    SUM(CASE WHEN enabled = 1 THEN 1 ELSE 0 END) as active_inbounds
                FROM inbounds
            """).fetchone()
            
            # Outbound stats
            outbound_stats = conn.execute("""
                SELECT 
                    COUNT(*) as total_outbounds,
                    SUM(CASE WHEN enabled = 1 THEN 1 ELSE 0 END) as active_outbounds
                FROM outbounds
            """).fetchone()
            
            return {
                **self._row_to_dict(user_stats),
                **self._row_to_dict(inbound_stats),
                **self._row_to_dict(outbound_stats)
            }
    
    # ==================== Config ====================
    
    def set_config(self, key: str, value: Any):
        """Set system config"""
        with self.transaction() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO system_config (key, value, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
            """, (key, json.dumps(value)))
    
    def get_config(self, key: str, default: Any = None) -> Any:
        """Get system config"""
        with self.transaction() as conn:
            row = conn.execute("SELECT value FROM system_config WHERE key = ?", 
                             (key,)).fetchone()
            if row:
                try:
                    return json.loads(row['value'])
                except (json.JSONDecodeError, TypeError):
                    return row['value']
            return default
    
    def get_all_config(self) -> Dict:
        """Get all system config"""
        with self.transaction() as conn:
            rows = conn.execute("SELECT key, value FROM system_config").fetchall()
            result = {}
            for row in rows:
                try:
                    result[row['key']] = json.loads(row['value'])
                except (json.JSONDecodeError, TypeError):
                    result[row['key']] = row['value']
            return result
