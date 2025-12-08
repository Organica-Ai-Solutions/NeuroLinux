#!/usr/bin/env python3
"""
NIS Car - Data Logger
Records telemetry sessions for analysis and playback

Features:
- SQLite storage for telemetry data
- Session management (start/stop/list)
- CSV/JSON export
- Trip statistics
"""

import asyncio
import json
import logging
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DB_PATH = os.getenv('DATA_LOGGER_DB', '/home/pi/NeuroLinux/data/telemetry.db')


class DataLogger:
    """Telemetry data logger with SQLite storage"""
    
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None
        self.current_session_id: Optional[int] = None
        self.redis_client = None
        
    def init_db(self):
        """Initialize database schema"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        
        cursor = self.conn.cursor()
        
        # Sessions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_time TEXT NOT NULL,
                end_time TEXT,
                vehicle_id TEXT,
                description TEXT,
                distance_km REAL DEFAULT 0,
                max_speed REAL DEFAULT 0,
                avg_speed REAL DEFAULT 0,
                fuel_used REAL DEFAULT 0
            )
        ''')
        
        # Telemetry data table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                speed REAL,
                rpm REAL,
                engine_load REAL,
                coolant_temp REAL,
                intake_temp REAL,
                throttle REAL,
                maf REAL,
                fuel_level REAL,
                battery_voltage REAL,
                latitude REAL,
                longitude REAL,
                altitude REAL,
                heading REAL,
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
        ''')
        
        # Alerts table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                timestamp TEXT NOT NULL,
                type TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                data TEXT,
                acknowledged INTEGER DEFAULT 0,
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
        ''')
        
        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_telemetry_session ON telemetry(session_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp ON telemetry(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_session ON alerts(session_id)')
        
        self.conn.commit()
        logger.info(f"Database initialized: {self.db_path}")
    
    async def connect_redis(self) -> bool:
        """Connect to Redis for subscribing to telemetry"""
        try:
            import redis.asyncio as redis
            self.redis_client = redis.Redis(
                host=os.getenv('REDIS_HOST', 'localhost'),
                port=int(os.getenv('REDIS_PORT', 6379)),
                decode_responses=True
            )
            await self.redis_client.ping()
            logger.info("Connected to Redis")
            return True
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}")
            return False
    
    def start_session(self, vehicle_id: str = "nis-car-001", description: str = "") -> int:
        """Start a new recording session"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO sessions (start_time, vehicle_id, description)
            VALUES (?, ?, ?)
        ''', (datetime.utcnow().isoformat(), vehicle_id, description))
        self.conn.commit()
        
        self.current_session_id = cursor.lastrowid
        logger.info(f"Started session {self.current_session_id}")
        return self.current_session_id
    
    def end_session(self) -> Optional[Dict]:
        """End current recording session and calculate stats"""
        if not self.current_session_id:
            return None
        
        session_id = self.current_session_id
        cursor = self.conn.cursor()
        
        # Calculate session statistics
        cursor.execute('''
            SELECT 
                COUNT(*) as samples,
                MAX(speed) as max_speed,
                AVG(speed) as avg_speed,
                MIN(fuel_level) as min_fuel,
                MAX(fuel_level) as max_fuel
            FROM telemetry WHERE session_id = ?
        ''', (session_id,))
        
        stats = cursor.fetchone()
        
        # Update session with end time and stats
        cursor.execute('''
            UPDATE sessions SET
                end_time = ?,
                max_speed = ?,
                avg_speed = ?,
                fuel_used = ?
            WHERE id = ?
        ''', (
            datetime.utcnow().isoformat(),
            stats['max_speed'] or 0,
            stats['avg_speed'] or 0,
            (stats['max_fuel'] or 0) - (stats['min_fuel'] or 0),
            session_id
        ))
        self.conn.commit()
        
        self.current_session_id = None
        logger.info(f"Ended session {session_id}")
        
        return self.get_session(session_id)
    
    def record_telemetry(self, data: Dict) -> bool:
        """Record a telemetry data point"""
        if not self.current_session_id:
            return False
        
        telemetry = data.get('telemetry', {})
        location = data.get('location', {})
        
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO telemetry (
                session_id, timestamp, speed, rpm, engine_load,
                coolant_temp, intake_temp, throttle, maf,
                fuel_level, battery_voltage,
                latitude, longitude, altitude, heading
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            self.current_session_id,
            data.get('timestamp', datetime.utcnow().isoformat()),
            telemetry.get('speed'),
            telemetry.get('rpm'),
            telemetry.get('engine_load'),
            telemetry.get('coolant_temp'),
            telemetry.get('intake_temp'),
            telemetry.get('throttle'),
            telemetry.get('maf'),
            telemetry.get('fuel_level'),
            telemetry.get('control_voltage'),
            location.get('latitude'),
            location.get('longitude'),
            location.get('altitude'),
            location.get('heading'),
        ))
        self.conn.commit()
        return True
    
    def record_alert(
        self,
        alert_type: str,
        severity: str,
        message: str,
        data: Optional[Dict] = None
    ) -> int:
        """Record an alert"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO alerts (session_id, timestamp, type, severity, message, data)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            self.current_session_id,
            datetime.utcnow().isoformat(),
            alert_type,
            severity,
            message,
            json.dumps(data) if data else None
        ))
        self.conn.commit()
        return cursor.lastrowid
    
    def get_session(self, session_id: int) -> Optional[Dict]:
        """Get session details"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM sessions WHERE id = ?', (session_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    
    def list_sessions(self, limit: int = 50) -> List[Dict]:
        """List recent sessions"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM sessions ORDER BY start_time DESC LIMIT ?
        ''', (limit,))
        return [dict(row) for row in cursor.fetchall()]
    
    def get_session_telemetry(
        self,
        session_id: int,
        start: Optional[str] = None,
        end: Optional[str] = None
    ) -> List[Dict]:
        """Get telemetry data for a session"""
        cursor = self.conn.cursor()
        
        query = 'SELECT * FROM telemetry WHERE session_id = ?'
        params = [session_id]
        
        if start:
            query += ' AND timestamp >= ?'
            params.append(start)
        if end:
            query += ' AND timestamp <= ?'
            params.append(end)
        
        query += ' ORDER BY timestamp'
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]
    
    def get_alerts(
        self,
        session_id: Optional[int] = None,
        unacknowledged_only: bool = False,
        limit: int = 100
    ) -> List[Dict]:
        """Get alerts"""
        cursor = self.conn.cursor()
        
        query = 'SELECT * FROM alerts WHERE 1=1'
        params = []
        
        if session_id:
            query += ' AND session_id = ?'
            params.append(session_id)
        if unacknowledged_only:
            query += ' AND acknowledged = 0'
        
        query += ' ORDER BY timestamp DESC LIMIT ?'
        params.append(limit)
        
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]
    
    def export_session_csv(self, session_id: int, output_path: str) -> str:
        """Export session telemetry to CSV"""
        import csv
        
        data = self.get_session_telemetry(session_id)
        if not data:
            raise ValueError(f"No data for session {session_id}")
        
        with open(output_path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
        
        logger.info(f"Exported {len(data)} records to {output_path}")
        return output_path
    
    def export_session_json(self, session_id: int, output_path: str) -> str:
        """Export session to JSON"""
        session = self.get_session(session_id)
        telemetry = self.get_session_telemetry(session_id)
        alerts = self.get_alerts(session_id)
        
        export_data = {
            "session": session,
            "telemetry": telemetry,
            "alerts": alerts,
            "exported_at": datetime.utcnow().isoformat(),
        }
        
        with open(output_path, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        logger.info(f"Exported session {session_id} to {output_path}")
        return output_path
    
    async def subscribe_and_record(self):
        """Subscribe to Redis and record telemetry"""
        if not self.redis_client:
            logger.error("Redis not connected")
            return
        
        pubsub = self.redis_client.pubsub()
        await pubsub.subscribe("vehicle.telemetry")
        
        logger.info("Subscribed to vehicle.telemetry")
        
        async for message in pubsub.listen():
            if message["type"] == "message":
                try:
                    data = json.loads(message["data"])
                    self.record_telemetry(data)
                    
                    # Check for alert conditions
                    self.check_alerts(data)
                    
                except json.JSONDecodeError:
                    pass
    
    def check_alerts(self, data: Dict):
        """Check telemetry for alert conditions"""
        telemetry = data.get('telemetry', {})
        
        # High temperature alert
        coolant_temp = telemetry.get('coolant_temp', 0)
        if coolant_temp > 105:
            self.record_alert(
                'high_temp',
                'critical',
                f'Engine temperature critical: {coolant_temp}°C',
                {'coolant_temp': coolant_temp}
            )
        elif coolant_temp > 95:
            self.record_alert(
                'high_temp',
                'warning',
                f'Engine temperature high: {coolant_temp}°C',
                {'coolant_temp': coolant_temp}
            )
        
        # Low fuel alert
        fuel_level = telemetry.get('fuel_level', 100)
        if fuel_level < 10:
            self.record_alert(
                'low_fuel',
                'warning',
                f'Fuel level low: {fuel_level}%',
                {'fuel_level': fuel_level}
            )
        
        # Low battery alert
        voltage = telemetry.get('control_voltage', 12.6)
        if voltage < 11.5:
            self.record_alert(
                'low_battery',
                'warning',
                f'Battery voltage low: {voltage}V',
                {'voltage': voltage}
            )
        
        # Over-rev alert
        rpm = telemetry.get('rpm', 0)
        if rpm > 6500:
            self.record_alert(
                'over_rev',
                'warning',
                f'Engine over-revving: {rpm} RPM',
                {'rpm': rpm}
            )
    
    async def run(self):
        """Main logger loop"""
        logger.info("Starting NIS Car Data Logger")
        
        self.init_db()
        redis_connected = await self.connect_redis()
        
        if not redis_connected:
            logger.error("Cannot run without Redis connection")
            return
        
        # Auto-start a session
        self.start_session(description="Auto-started session")
        
        try:
            await self.subscribe_and_record()
        except KeyboardInterrupt:
            logger.info("Shutting down...")
        finally:
            self.end_session()
            if self.conn:
                self.conn.close()
            if self.redis_client:
                await self.redis_client.close()


async def main():
    logger = DataLogger()
    await logger.run()


if __name__ == '__main__':
    asyncio.run(main())
