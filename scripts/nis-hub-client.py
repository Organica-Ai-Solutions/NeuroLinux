#!/usr/bin/env python3
"""
NIS-HUB Client for NeuroLinux
Handles device registration, heartbeats, and command execution from NIS-HUB

Features:
- Auto-registration with NIS-HUB
- Periodic heartbeat with system metrics
- WebSocket connection for real-time commands
- Task execution from hub
"""

import asyncio
import json
import logging
import os
import platform
import socket
import subprocess
import sys
import time
from datetime import datetime
from typing import Dict, Any, Optional, List

import aiohttp

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s'
)
logger = logging.getLogger("nis-hub-client")

# Configuration
HUB_URL = os.getenv("NIS_HUB_URL", "http://192.168.1.100:8003")
DEVICE_ID = os.getenv("DEVICE_ID", f"neurolinux-{socket.gethostname()}")
DEVICE_NAME = os.getenv("DEVICE_NAME", f"NeuroLinux {socket.gethostname()}")
PRODUCT_TYPE = os.getenv("PRODUCT_TYPE", "nis-generic")
LOCAL_NIS_PORT = int(os.getenv("LOCAL_NIS_PORT", 8000))
HEARTBEAT_INTERVAL = int(os.getenv("HEARTBEAT_INTERVAL", 30))


def get_ip_address() -> str:
    """Get the device's IP address"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_system_metrics() -> Dict[str, Any]:
    """Collect system metrics"""
    metrics = {
        "cpu": 0.0,
        "memory": 0.0,
        "disk": 0.0,
        "temperature": 0.0,
        "uptime": 0,
    }
    
    try:
        # CPU usage
        with open('/proc/stat', 'r') as f:
            cpu_line = f.readline()
            cpu_times = list(map(int, cpu_line.split()[1:]))
            idle = cpu_times[3]
            total = sum(cpu_times)
            # Store for next calculation
            if hasattr(get_system_metrics, 'last_cpu'):
                last_idle, last_total = get_system_metrics.last_cpu
                idle_delta = idle - last_idle
                total_delta = total - last_total
                if total_delta > 0:
                    metrics["cpu"] = round(100 * (1 - idle_delta / total_delta), 1)
            get_system_metrics.last_cpu = (idle, total)
    except Exception:
        pass
    
    try:
        # Memory usage
        with open('/proc/meminfo', 'r') as f:
            mem_info = {}
            for line in f:
                parts = line.split()
                mem_info[parts[0].rstrip(':')] = int(parts[1])
            total = mem_info.get('MemTotal', 1)
            available = mem_info.get('MemAvailable', 0)
            metrics["memory"] = round(100 * (1 - available / total), 1)
    except Exception:
        pass
    
    try:
        # Disk usage
        stat = os.statvfs('/')
        total = stat.f_blocks * stat.f_frsize
        free = stat.f_bfree * stat.f_frsize
        metrics["disk"] = round(100 * (1 - free / total), 1)
    except Exception:
        pass
    
    try:
        # CPU temperature (Raspberry Pi)
        with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
            temp = int(f.read().strip()) / 1000
            metrics["temperature"] = round(temp, 1)
    except Exception:
        pass
    
    try:
        # Uptime
        with open('/proc/uptime', 'r') as f:
            metrics["uptime"] = int(float(f.read().split()[0]))
    except Exception:
        pass
    
    return metrics


def get_running_agents() -> List[str]:
    """Get list of running NeuroLinux agents"""
    agents = []
    
    # Check neurokernel agents
    try:
        result = subprocess.run(
            ["neuroctl", "agents", "list", "--format", "json"],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            agents = [a["name"] for a in data.get("agents", [])]
    except Exception:
        pass
    
    # Check Docker containers
    try:
        result = subprocess.run(
            ["docker", "ps", "--format", "{{.Names}}"],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            containers = result.stdout.strip().split('\n')
            agents.extend([c for c in containers if c])
    except Exception:
        pass
    
    # Check systemd services
    try:
        services = ["neurokernel", "first-contact", "neurogrid"]
        for svc in services:
            result = subprocess.run(
                ["systemctl", "is-active", f"{svc}.service"],
                capture_output=True, text=True, timeout=2
            )
            if result.stdout.strip() == "active":
                agents.append(svc)
    except Exception:
        pass
    
    return list(set(agents))


def get_capabilities() -> Dict[str, Any]:
    """Detect device capabilities"""
    caps = {
        "neurokernel": False,
        "docker": False,
        "nis_protocol": False,
        "can_bus": False,
        "camera": False,
        "gpio": False,
    }
    
    # Check neurokernel
    try:
        result = subprocess.run(["which", "neurokernel"], capture_output=True)
        caps["neurokernel"] = result.returncode == 0
    except Exception:
        pass
    
    # Check Docker
    try:
        result = subprocess.run(["docker", "info"], capture_output=True, timeout=5)
        caps["docker"] = result.returncode == 0
    except Exception:
        pass
    
    # Check NIS Protocol
    try:
        import aiohttp
        # Will be checked during registration
        caps["nis_protocol"] = True
    except Exception:
        pass
    
    # Check CAN bus
    try:
        if os.path.exists('/sys/class/net/can0') or os.path.exists('/sys/class/net/slcan0'):
            caps["can_bus"] = True
    except Exception:
        pass
    
    # Check camera
    try:
        if os.path.exists('/dev/video0'):
            caps["camera"] = True
    except Exception:
        pass
    
    # Check GPIO (Raspberry Pi)
    try:
        if os.path.exists('/sys/class/gpio'):
            caps["gpio"] = True
    except Exception:
        pass
    
    return caps


def get_nis_protocol_version() -> str:
    """Get NIS Protocol version from local instance"""
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://localhost:{LOCAL_NIS_PORT}/health", timeout=2) as resp:
            data = json.loads(resp.read())
            return data.get("version", "unknown")
    except Exception:
        return "unknown"


class NISHubClient:
    """Client for connecting to NIS-HUB"""
    
    def __init__(self, hub_url: str, device_id: str):
        self.hub_url = hub_url.rstrip('/')
        self.device_id = device_id
        self.session: Optional[aiohttp.ClientSession] = None
        self.registered = False
        self.ws: Optional[aiohttp.ClientWebSocketResponse] = None
        
    async def start(self):
        """Start the client"""
        self.session = aiohttp.ClientSession()
        
        # Register with hub
        await self.register()
        
        # Start background tasks
        await asyncio.gather(
            self.heartbeat_loop(),
            self.websocket_loop(),
            self.command_listener(),
        )
    
    async def register(self) -> bool:
        """Register device with NIS-HUB"""
        ip = get_ip_address()
        caps = get_capabilities()
        nis_version = get_nis_protocol_version()
        
        payload = {
            "device_id": self.device_id,
            "name": DEVICE_NAME,
            "ip_address": ip,
            "port": LOCAL_NIS_PORT,
            "product_type": PRODUCT_TYPE,
            "capabilities": caps,
            "neurolinux_version": "0.5.0",
            "nis_protocol_version": nis_version,
            "tags": ["raspberry-pi", "edge", platform.machine()],
        }
        
        try:
            async with self.session.post(
                f"{self.hub_url}/api/v1/fleet/devices/register",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    self.registered = True
                    logger.info(f"Registered with NIS-HUB: {data.get('device_id')}")
                    return True
                else:
                    logger.error(f"Registration failed: {resp.status}")
                    return False
        except Exception as e:
            logger.error(f"Registration error: {e}")
            return False
    
    async def send_heartbeat(self) -> bool:
        """Send heartbeat to NIS-HUB"""
        metrics = get_system_metrics()
        agents = get_running_agents()
        
        payload = {
            "device_id": self.device_id,
            "status": "online",
            "metrics": metrics,
            "agents": agents,
        }
        
        try:
            async with self.session.post(
                f"{self.hub_url}/api/v1/fleet/devices/heartbeat",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status == 200:
                    logger.debug(f"Heartbeat sent: CPU={metrics['cpu']}%, Mem={metrics['memory']}%, Temp={metrics['temperature']}°C")
                    return True
                else:
                    logger.warning(f"Heartbeat failed: {resp.status}")
                    return False
        except Exception as e:
            logger.warning(f"Heartbeat error: {e}")
            return False
    
    async def heartbeat_loop(self):
        """Continuous heartbeat loop"""
        while True:
            if self.registered:
                await self.send_heartbeat()
            else:
                # Try to re-register
                await self.register()
            
            await asyncio.sleep(HEARTBEAT_INTERVAL)
    
    async def websocket_loop(self):
        """Maintain WebSocket connection to hub"""
        while True:
            try:
                ws_url = self.hub_url.replace('http', 'ws') + '/ws'
                async with self.session.ws_connect(ws_url) as ws:
                    self.ws = ws
                    logger.info("WebSocket connected to NIS-HUB")
                    
                    # Send device identification
                    await ws.send_json({
                        "type": "device_connect",
                        "device_id": self.device_id,
                    })
                    
                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            await self.handle_ws_message(json.loads(msg.data))
                        elif msg.type == aiohttp.WSMsgType.ERROR:
                            logger.error(f"WebSocket error: {ws.exception()}")
                            break
                            
            except Exception as e:
                logger.warning(f"WebSocket connection failed: {e}")
            
            self.ws = None
            await asyncio.sleep(5)  # Reconnect delay
    
    async def handle_ws_message(self, message: Dict[str, Any]):
        """Handle incoming WebSocket message"""
        msg_type = message.get("type")
        
        if msg_type == "command":
            await self.execute_command(message)
        elif msg_type == "task":
            await self.execute_task(message)
        elif msg_type == "ping":
            if self.ws:
                await self.ws.send_json({"type": "pong"})
        else:
            logger.debug(f"Unknown message type: {msg_type}")
    
    async def execute_command(self, message: Dict[str, Any]):
        """Execute a command from NIS-HUB"""
        command = message.get("command")
        args = message.get("args", [])
        
        logger.info(f"Executing command: {command}")
        
        result = {"success": False, "output": ""}
        
        try:
            if command == "neuroctl":
                proc = await asyncio.create_subprocess_exec(
                    "neuroctl", *args,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, stderr = await proc.communicate()
                result = {
                    "success": proc.returncode == 0,
                    "output": stdout.decode() if stdout else stderr.decode(),
                }
            elif command == "restart_service":
                service = args[0] if args else "neurokernel"
                proc = await asyncio.create_subprocess_exec(
                    "sudo", "systemctl", "restart", f"{service}.service",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                await proc.communicate()
                result = {"success": proc.returncode == 0}
            elif command == "get_logs":
                service = args[0] if args else "neurokernel"
                lines = args[1] if len(args) > 1 else 50
                proc = await asyncio.create_subprocess_exec(
                    "journalctl", "-u", f"{service}.service", "-n", str(lines), "--no-pager",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, _ = await proc.communicate()
                result = {"success": True, "output": stdout.decode()}
            else:
                result = {"success": False, "error": f"Unknown command: {command}"}
        except Exception as e:
            result = {"success": False, "error": str(e)}
        
        # Send result back
        if self.ws:
            await self.ws.send_json({
                "type": "command_result",
                "command_id": message.get("command_id"),
                "result": result,
            })
    
    async def execute_task(self, message: Dict[str, Any]):
        """Execute a task from NIS-HUB"""
        task_id = message.get("task_id")
        task_type = message.get("task_type")
        payload = message.get("payload", {})
        
        logger.info(f"Executing task {task_id}: {task_type}")
        
        # Forward to local NIS Protocol
        try:
            async with self.session.post(
                f"http://localhost:{LOCAL_NIS_PORT}/v4/tasks/execute",
                json={"task_type": task_type, "payload": payload},
                timeout=aiohttp.ClientTimeout(total=60)
            ) as resp:
                result = await resp.json()
                
                if self.ws:
                    await self.ws.send_json({
                        "type": "task_result",
                        "task_id": task_id,
                        "result": result,
                    })
        except Exception as e:
            logger.error(f"Task execution failed: {e}")
            if self.ws:
                await self.ws.send_json({
                    "type": "task_result",
                    "task_id": task_id,
                    "result": {"success": False, "error": str(e)},
                })
    
    async def command_listener(self):
        """Listen for local commands (e.g., from neuroctl)"""
        # Could implement a local socket for neuroctl to send commands
        while True:
            await asyncio.sleep(60)
    
    async def stop(self):
        """Stop the client"""
        if self.ws:
            await self.ws.close()
        if self.session:
            await self.session.close()


async def main():
    logger.info(f"Starting NIS-HUB Client")
    logger.info(f"  Device ID: {DEVICE_ID}")
    logger.info(f"  Hub URL: {HUB_URL}")
    logger.info(f"  Product Type: {PRODUCT_TYPE}")
    
    client = NISHubClient(HUB_URL, DEVICE_ID)
    
    try:
        await client.start()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        await client.stop()


if __name__ == "__main__":
    asyncio.run(main())
