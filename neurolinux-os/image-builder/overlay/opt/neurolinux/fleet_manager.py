#!/usr/bin/env python3
"""
NeuroLinux Fleet Manager - Multi-device coordination via mDNS
Discover, coordinate, and control multiple NeuroLinux robots
"""

import asyncio
import json
import time
import socket
import threading
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import requests

try:
    from zeroconf import ServiceBrowser, ServiceListener, Zeroconf, ServiceInfo
    ZEROCONF_AVAILABLE = True
except ImportError:
    ZEROCONF_AVAILABLE = False
    print("⚠️ zeroconf not available - fleet discovery disabled")

SERVICE_TYPE = "_neurolinux._tcp.local."
DEFAULT_PORT = 8080

@dataclass
class FleetDevice:
    """Represents a NeuroLinux device in the fleet"""
    device_id: str
    name: str
    address: str
    port: int = 8080
    capabilities: List[str] = field(default_factory=list)
    status: str = "unknown"
    last_seen: float = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def url(self) -> str:
        return f"http://{self.address}:{self.port}"
    
    @property
    def online(self) -> bool:
        return time.time() - self.last_seen < 30
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "device_id": self.device_id,
            "name": self.name,
            "address": self.address,
            "port": self.port,
            "url": self.url,
            "capabilities": self.capabilities,
            "status": self.status,
            "online": self.online,
            "last_seen": self.last_seen,
            "metadata": self.metadata
        }


class FleetListener(ServiceListener if ZEROCONF_AVAILABLE else object):
    """mDNS service listener for fleet discovery"""
    
    def __init__(self, fleet_manager: 'FleetManager'):
        self.fleet_manager = fleet_manager
    
    def add_service(self, zc: 'Zeroconf', type_: str, name: str) -> None:
        info = zc.get_service_info(type_, name)
        if info:
            self.fleet_manager._on_device_found(info)
    
    def remove_service(self, zc: 'Zeroconf', type_: str, name: str) -> None:
        device_id = name.replace(f".{SERVICE_TYPE}", "")
        self.fleet_manager._on_device_lost(device_id)
    
    def update_service(self, zc: 'Zeroconf', type_: str, name: str) -> None:
        info = zc.get_service_info(type_, name)
        if info:
            self.fleet_manager._on_device_found(info)


class FleetManager:
    """Manages fleet of NeuroLinux devices"""
    
    def __init__(self, device_id: str = None, device_name: str = None):
        self.device_id = device_id or socket.gethostname()
        self.device_name = device_name or f"NeuroLinux-{self.device_id}"
        self.devices: Dict[str, FleetDevice] = {}
        self._zeroconf = None
        self._browser = None
        self._service_info = None
        self._callbacks: List[Callable] = []
        self._running = False
    
    def start(self):
        """Start fleet discovery and advertisement"""
        if not ZEROCONF_AVAILABLE:
            print("⚠️ Fleet manager requires zeroconf package")
            return
        
        self._zeroconf = Zeroconf()
        self._running = True
        
        # Advertise this device
        self._advertise()
        
        # Start discovery
        listener = FleetListener(self)
        self._browser = ServiceBrowser(self._zeroconf, SERVICE_TYPE, listener)
        
        # Start health check thread
        threading.Thread(target=self._health_check_loop, daemon=True).start()
        
        print(f"✅ Fleet manager started as {self.device_name}")
    
    def stop(self):
        """Stop fleet manager"""
        self._running = False
        if self._service_info and self._zeroconf:
            self._zeroconf.unregister_service(self._service_info)
        if self._zeroconf:
            self._zeroconf.close()
    
    def _advertise(self):
        """Advertise this device via mDNS"""
        try:
            local_ip = self._get_local_ip()
            self._service_info = ServiceInfo(
                SERVICE_TYPE,
                f"{self.device_id}.{SERVICE_TYPE}",
                addresses=[socket.inet_aton(local_ip)],
                port=DEFAULT_PORT,
                properties={
                    "id": self.device_id,
                    "name": self.device_name,
                    "version": "2.0.0",
                    "capabilities": "motor,arm,sensors,vision,voice"
                }
            )
            self._zeroconf.register_service(self._service_info)
            print(f"📡 Advertising on {local_ip}:{DEFAULT_PORT}")
        except Exception as e:
            print(f"⚠️ Failed to advertise: {e}")
    
    def _get_local_ip(self) -> str:
        """Get local IP address"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"
    
    def _on_device_found(self, info: 'ServiceInfo'):
        """Handle discovered device"""
        try:
            device_id = info.properties.get(b'id', b'').decode()
            if not device_id or device_id == self.device_id:
                return
            
            address = socket.inet_ntoa(info.addresses[0]) if info.addresses else None
            if not address:
                return
            
            device = FleetDevice(
                device_id=device_id,
                name=info.properties.get(b'name', b'Unknown').decode(),
                address=address,
                port=info.port,
                capabilities=info.properties.get(b'capabilities', b'').decode().split(','),
                last_seen=time.time(),
                metadata={
                    "version": info.properties.get(b'version', b'').decode()
                }
            )
            
            self.devices[device_id] = device
            print(f"🤖 Discovered: {device.name} at {device.url}")
            
            for callback in self._callbacks:
                callback("discovered", device)
        except Exception as e:
            print(f"Error processing device: {e}")
    
    def _on_device_lost(self, device_id: str):
        """Handle lost device"""
        if device_id in self.devices:
            device = self.devices[device_id]
            device.status = "offline"
            print(f"📴 Lost: {device.name}")
            for callback in self._callbacks:
                callback("lost", device)
    
    def _health_check_loop(self):
        """Periodic health check of fleet devices"""
        while self._running:
            for device_id, device in list(self.devices.items()):
                try:
                    resp = requests.get(f"{device.url}/health", timeout=3)
                    if resp.status_code == 200:
                        device.status = "healthy"
                        device.last_seen = time.time()
                    else:
                        device.status = "unhealthy"
                except:
                    if time.time() - device.last_seen > 60:
                        device.status = "offline"
            time.sleep(10)
    
    def on_device_change(self, callback: Callable):
        """Register callback for device changes"""
        self._callbacks.append(callback)
    
    def get_devices(self) -> List[Dict[str, Any]]:
        """Get all discovered devices"""
        return [d.to_dict() for d in self.devices.values()]
    
    def get_device(self, device_id: str) -> Optional[FleetDevice]:
        """Get specific device"""
        return self.devices.get(device_id)
    
    def send_command(self, device_id: str, endpoint: str, method: str = "POST", **kwargs) -> Dict[str, Any]:
        """Send command to a fleet device"""
        device = self.devices.get(device_id)
        if not device:
            return {"error": f"Device not found: {device_id}"}
        
        try:
            url = f"{device.url}{endpoint}"
            if method == "GET":
                resp = requests.get(url, timeout=10, **kwargs)
            else:
                resp = requests.post(url, timeout=10, **kwargs)
            return resp.json()
        except Exception as e:
            return {"error": str(e)}
    
    def broadcast_command(self, endpoint: str, method: str = "POST", **kwargs) -> Dict[str, Any]:
        """Broadcast command to all fleet devices"""
        results = {}
        for device_id in self.devices:
            results[device_id] = self.send_command(device_id, endpoint, method, **kwargs)
        return results
    
    # === FLEET COORDINATION ===
    
    def sync_action(self, action: str, delay: float = 0) -> Dict[str, Any]:
        """Execute synchronized action across fleet"""
        # Send prepare command
        for device in self.devices.values():
            self.send_command(device.device_id, "/mcp/tools/call", 
                            json={"tool": "execute_action", "arguments": {"action": action}})
        return {"action": action, "devices": len(self.devices)}
    
    def formation(self, formation_type: str, spacing: float = 1.0) -> Dict[str, Any]:
        """Arrange fleet in formation"""
        formations = {
            "line": self._line_formation,
            "circle": self._circle_formation,
            "grid": self._grid_formation,
            "follow": self._follow_formation
        }
        
        if formation_type not in formations:
            return {"error": f"Unknown formation: {formation_type}"}
        
        return formations[formation_type](spacing)
    
    def _line_formation(self, spacing: float) -> Dict[str, Any]:
        """Arrange in line formation"""
        commands = []
        for i, device in enumerate(self.devices.values()):
            target_x = i * spacing
            commands.append({
                "device": device.device_id,
                "target": {"x": target_x, "y": 0}
            })
        return {"formation": "line", "commands": commands}
    
    def _circle_formation(self, radius: float) -> Dict[str, Any]:
        """Arrange in circle formation"""
        import math
        commands = []
        n = len(self.devices)
        for i, device in enumerate(self.devices.values()):
            angle = 2 * math.pi * i / n
            target_x = radius * math.cos(angle)
            target_y = radius * math.sin(angle)
            commands.append({
                "device": device.device_id,
                "target": {"x": target_x, "y": target_y}
            })
        return {"formation": "circle", "commands": commands}
    
    def _grid_formation(self, spacing: float) -> Dict[str, Any]:
        """Arrange in grid formation"""
        import math
        commands = []
        n = len(self.devices)
        cols = int(math.ceil(math.sqrt(n)))
        for i, device in enumerate(self.devices.values()):
            row = i // cols
            col = i % cols
            commands.append({
                "device": device.device_id,
                "target": {"x": col * spacing, "y": row * spacing}
            })
        return {"formation": "grid", "commands": commands}
    
    def _follow_formation(self, spacing: float) -> Dict[str, Any]:
        """Follow the leader formation"""
        devices = list(self.devices.values())
        if not devices:
            return {"formation": "follow", "commands": []}
        
        leader = devices[0]
        commands = [{"device": leader.device_id, "role": "leader"}]
        for i, device in enumerate(devices[1:], 1):
            commands.append({
                "device": device.device_id,
                "role": "follower",
                "follow": devices[i-1].device_id,
                "distance": spacing
            })
        return {"formation": "follow", "commands": commands}


# Singleton
_fleet_manager = None

def get_fleet_manager() -> FleetManager:
    global _fleet_manager
    if _fleet_manager is None:
        _fleet_manager = FleetManager()
    return _fleet_manager
