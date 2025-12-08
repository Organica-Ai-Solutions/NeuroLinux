#!/usr/bin/env python3
"""
NeuroLinux LTE Agent
4G/LTE connectivity for cloud sync using USB modems (Quectel, SIMCom, Huawei).

Supports:
- Connection management via ModemManager/NetworkManager
- Automatic reconnection with exponential backoff
- Data usage monitoring
- Cloud sync to NIS Hub
- Offline queue for intermittent connectivity
"""

import os
import sys
import json
import time
import asyncio
import logging
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from datetime import datetime
from collections import deque

import aiohttp
import aiofiles

# Optional Redis for message queue
try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger('lte_agent')

@dataclass
class ConnectionStatus:
    connected: bool
    signal_strength: int  # 0-100
    network_type: str  # 4G, LTE, 3G, etc.
    carrier: str
    ip_address: str
    data_used_mb: float
    uptime_seconds: int

@dataclass
class SyncMessage:
    topic: str
    payload: Dict[str, Any]
    timestamp: str
    priority: int = 1  # 1=low, 2=medium, 3=high

class OfflineQueue:
    """Persistent queue for messages when offline."""
    
    def __init__(self, queue_file: str = "/var/lib/neurolinux/offline_queue.json"):
        self.queue_file = Path(queue_file)
        self.queue_file.parent.mkdir(parents=True, exist_ok=True)
        self.queue: deque = deque(maxlen=10000)
        self._load()
    
    def _load(self):
        if self.queue_file.exists():
            try:
                with open(self.queue_file) as f:
                    data = json.load(f)
                    self.queue = deque([SyncMessage(**m) for m in data], maxlen=10000)
                logger.info(f"Loaded {len(self.queue)} messages from offline queue")
            except Exception as e:
                logger.error(f"Failed to load queue: {e}")
    
    def _save(self):
        try:
            with open(self.queue_file, 'w') as f:
                json.dump([asdict(m) for m in self.queue], f)
        except Exception as e:
            logger.error(f"Failed to save queue: {e}")
    
    def push(self, message: SyncMessage):
        self.queue.append(message)
        self._save()
    
    def pop_batch(self, count: int = 100) -> List[SyncMessage]:
        batch = []
        for _ in range(min(count, len(self.queue))):
            batch.append(self.queue.popleft())
        if batch:
            self._save()
        return batch
    
    def __len__(self):
        return len(self.queue)

class ModemManager:
    """Interface to ModemManager D-Bus API via mmcli."""
    
    def __init__(self):
        self.modem_index: Optional[int] = None
    
    async def find_modem(self) -> bool:
        """Find available LTE modem."""
        try:
            result = await asyncio.create_subprocess_exec(
                'mmcli', '-L',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await result.communicate()
            output = stdout.decode()
            
            # Parse modem index from output like "/org/freedesktop/ModemManager1/Modem/0"
            if '/Modem/' in output:
                for line in output.split('\n'):
                    if '/Modem/' in line:
                        idx = line.split('/Modem/')[-1].split()[0]
                        self.modem_index = int(idx)
                        logger.info(f"Found modem at index {self.modem_index}")
                        return True
            
            logger.warning("No LTE modem found")
            return False
        except Exception as e:
            logger.error(f"Error finding modem: {e}")
            return False
    
    async def get_status(self) -> Optional[ConnectionStatus]:
        """Get modem connection status."""
        if self.modem_index is None:
            await self.find_modem()
        
        if self.modem_index is None:
            return None
        
        try:
            result = await asyncio.create_subprocess_exec(
                'mmcli', '-m', str(self.modem_index), '-J',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await result.communicate()
            data = json.loads(stdout.decode())
            
            modem = data.get('modem', {})
            generic = modem.get('generic', {})
            
            # Get signal strength
            signal = 0
            signal_data = modem.get('signal', {})
            if signal_data:
                # Use LTE signal if available
                lte = signal_data.get('lte', {})
                signal = int(lte.get('rssi', 0)) if lte else 0
                # Convert dBm to percentage (rough approximation)
                if signal < 0:
                    signal = max(0, min(100, (signal + 110) * 2))
            
            # Get IP address
            ip = "0.0.0.0"
            bearers = modem.get('bearer', [])
            if bearers:
                bearer_path = bearers[0] if isinstance(bearers, list) else bearers
                # Would need to query bearer for IP
            
            return ConnectionStatus(
                connected=generic.get('state') == 'connected',
                signal_strength=signal,
                network_type=generic.get('access-technologies', ['unknown'])[0] if generic.get('access-technologies') else 'unknown',
                carrier=modem.get('3gpp', {}).get('operator-name', 'Unknown'),
                ip_address=ip,
                data_used_mb=0.0,  # Would need to track separately
                uptime_seconds=0
            )
        except Exception as e:
            logger.error(f"Error getting modem status: {e}")
            return None
    
    async def connect(self, apn: str = "internet") -> bool:
        """Connect to cellular network."""
        if self.modem_index is None:
            if not await self.find_modem():
                return False
        
        try:
            # Create simple connection
            result = await asyncio.create_subprocess_exec(
                'mmcli', '-m', str(self.modem_index),
                '--simple-connect', f'apn={apn}',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await result.communicate()
            
            if result.returncode == 0:
                logger.info("LTE connection established")
                return True
            else:
                logger.error(f"Connection failed: {stderr.decode()}")
                return False
        except Exception as e:
            logger.error(f"Error connecting: {e}")
            return False
    
    async def disconnect(self) -> bool:
        """Disconnect from cellular network."""
        if self.modem_index is None:
            return True
        
        try:
            result = await asyncio.create_subprocess_exec(
                'mmcli', '-m', str(self.modem_index),
                '--simple-disconnect',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await result.communicate()
            return result.returncode == 0
        except Exception as e:
            logger.error(f"Error disconnecting: {e}")
            return False

class CloudSync:
    """Sync data to NIS Hub cloud."""
    
    def __init__(self, hub_url: str, api_key: str, device_id: str):
        self.hub_url = hub_url.rstrip('/')
        self.api_key = api_key
        self.device_id = device_id
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'X-Device-ID': self.device_id,
                'Content-Type': 'application/json'
            },
            timeout=aiohttp.ClientTimeout(total=30)
        )
        return self
    
    async def __aexit__(self, *args):
        if self.session:
            await self.session.close()
    
    async def push_telemetry(self, data: Dict[str, Any]) -> bool:
        """Push telemetry data to cloud."""
        if not self.session:
            return False
        
        try:
            async with self.session.post(
                f'{self.hub_url}/api/v1/telemetry',
                json={
                    'device_id': self.device_id,
                    'timestamp': datetime.utcnow().isoformat(),
                    'data': data
                }
            ) as resp:
                return resp.status == 200
        except Exception as e:
            logger.error(f"Telemetry push failed: {e}")
            return False
    
    async def push_batch(self, messages: List[SyncMessage]) -> int:
        """Push batch of messages, return count of successful."""
        if not self.session or not messages:
            return 0
        
        try:
            async with self.session.post(
                f'{self.hub_url}/api/v1/batch',
                json={
                    'device_id': self.device_id,
                    'messages': [asdict(m) for m in messages]
                }
            ) as resp:
                if resp.status == 200:
                    return len(messages)
                return 0
        except Exception as e:
            logger.error(f"Batch push failed: {e}")
            return 0
    
    async def pull_commands(self) -> List[Dict[str, Any]]:
        """Pull pending commands from cloud."""
        if not self.session:
            return []
        
        try:
            async with self.session.get(
                f'{self.hub_url}/api/v1/commands/{self.device_id}'
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get('commands', [])
                return []
        except Exception as e:
            logger.error(f"Command pull failed: {e}")
            return []

class LTEAgent:
    """Main LTE connectivity agent."""
    
    def __init__(self):
        self.modem = ModemManager()
        self.offline_queue = OfflineQueue()
        self.cloud: Optional[CloudSync] = None
        
        # Configuration
        self.hub_url = os.environ.get('NIS_HUB_URL', 'https://hub.neurolinux.io')
        self.api_key = os.environ.get('NIS_HUB_API_KEY', '')
        self.device_id = os.environ.get('NIS_DEVICE_ID', self._get_device_id())
        self.apn = os.environ.get('LTE_APN', 'internet')
        
        # Redis for local message bus
        self.redis: Optional[redis.Redis] = None
        if REDIS_AVAILABLE:
            redis_host = os.environ.get('REDIS_HOST', 'localhost')
            redis_port = int(os.environ.get('REDIS_PORT', 6379))
            try:
                self.redis = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)
                self.redis.ping()
                logger.info("Connected to Redis")
            except Exception as e:
                logger.warning(f"Redis not available: {e}")
                self.redis = None
        
        # State
        self.connected = False
        self.reconnect_delay = 5
        self.max_reconnect_delay = 300
        self.running = False
    
    def _get_device_id(self) -> str:
        """Generate device ID from hardware."""
        try:
            # Try to get Pi serial number
            with open('/proc/cpuinfo') as f:
                for line in f:
                    if line.startswith('Serial'):
                        return f"pi-{line.split(':')[1].strip()[-8:]}"
        except:
            pass
        
        # Fallback to hostname
        import socket
        return f"neurolinux-{socket.gethostname()}"
    
    async def connect_loop(self):
        """Maintain LTE connection with exponential backoff."""
        while self.running:
            status = await self.modem.get_status()
            
            if status and status.connected:
                self.connected = True
                self.reconnect_delay = 5  # Reset backoff
                logger.debug(f"Connected: {status.carrier} ({status.network_type}), Signal: {status.signal_strength}%")
            else:
                self.connected = False
                logger.warning(f"Disconnected, attempting reconnect in {self.reconnect_delay}s...")
                
                if await self.modem.connect(self.apn):
                    self.connected = True
                    self.reconnect_delay = 5
                else:
                    # Exponential backoff
                    await asyncio.sleep(self.reconnect_delay)
                    self.reconnect_delay = min(self.reconnect_delay * 2, self.max_reconnect_delay)
                    continue
            
            await asyncio.sleep(30)  # Check every 30 seconds
    
    async def sync_loop(self):
        """Sync data to cloud when connected."""
        async with CloudSync(self.hub_url, self.api_key, self.device_id) as cloud:
            self.cloud = cloud
            
            while self.running:
                if self.connected and self.api_key:
                    # Sync offline queue
                    if len(self.offline_queue) > 0:
                        batch = self.offline_queue.pop_batch(100)
                        synced = await cloud.push_batch(batch)
                        if synced < len(batch):
                            # Re-queue failed messages
                            for msg in batch[synced:]:
                                self.offline_queue.push(msg)
                        logger.info(f"Synced {synced}/{len(batch)} queued messages")
                    
                    # Pull commands
                    commands = await cloud.pull_commands()
                    for cmd in commands:
                        await self.handle_command(cmd)
                
                await asyncio.sleep(10)
    
    async def redis_listener(self):
        """Listen for messages from local agents via Redis."""
        if not self.redis:
            return
        
        pubsub = self.redis.pubsub()
        pubsub.subscribe('neurolinux:cloud_sync')
        
        while self.running:
            try:
                message = pubsub.get_message(timeout=1)
                if message and message['type'] == 'message':
                    data = json.loads(message['data'])
                    sync_msg = SyncMessage(
                        topic=data.get('topic', 'telemetry'),
                        payload=data.get('payload', {}),
                        timestamp=datetime.utcnow().isoformat(),
                        priority=data.get('priority', 1)
                    )
                    
                    if self.connected and self.cloud:
                        # Try immediate sync
                        success = await self.cloud.push_telemetry(sync_msg.payload)
                        if not success:
                            self.offline_queue.push(sync_msg)
                    else:
                        # Queue for later
                        self.offline_queue.push(sync_msg)
            except Exception as e:
                logger.error(f"Redis listener error: {e}")
                await asyncio.sleep(1)
    
    async def handle_command(self, command: Dict[str, Any]):
        """Handle command from cloud."""
        cmd_type = command.get('type')
        logger.info(f"Received command: {cmd_type}")
        
        if cmd_type == 'reboot':
            subprocess.run(['sudo', 'reboot'])
        elif cmd_type == 'update':
            # Trigger OTA update
            if self.redis:
                self.redis.publish('neurolinux:commands', json.dumps(command))
        elif cmd_type == 'config':
            # Update configuration
            config = command.get('config', {})
            # Save to file or Redis
            if self.redis:
                self.redis.hset('neurolinux:config', mapping=config)
    
    async def status_publisher(self):
        """Publish connection status to Redis."""
        while self.running:
            status = await self.modem.get_status()
            
            if self.redis and status:
                self.redis.hset('neurolinux:lte_status', mapping={
                    'connected': str(status.connected),
                    'signal': status.signal_strength,
                    'network': status.network_type,
                    'carrier': status.carrier,
                    'queue_size': len(self.offline_queue),
                    'updated': datetime.utcnow().isoformat()
                })
            
            await asyncio.sleep(10)
    
    async def run(self):
        """Run the LTE agent."""
        self.running = True
        logger.info(f"LTE Agent starting (device: {self.device_id})")
        
        if not self.api_key:
            logger.warning("NIS_HUB_API_KEY not set - cloud sync disabled")
        
        tasks = [
            asyncio.create_task(self.connect_loop()),
            asyncio.create_task(self.sync_loop()),
            asyncio.create_task(self.status_publisher()),
        ]
        
        if self.redis:
            tasks.append(asyncio.create_task(self.redis_listener()))
        
        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            logger.info("LTE Agent shutting down")
        finally:
            self.running = False
            await self.modem.disconnect()

def main():
    agent = LTEAgent()
    
    try:
        asyncio.run(agent.run())
    except KeyboardInterrupt:
        logger.info("Interrupted")

if __name__ == '__main__':
    main()
