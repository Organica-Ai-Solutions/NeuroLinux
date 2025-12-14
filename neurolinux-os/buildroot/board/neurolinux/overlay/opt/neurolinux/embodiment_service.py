#!/usr/bin/env python3
"""
🤖 NeuroLinux Embodiment Service
Device onboarding, hardware detection, and configuration management

Features:
- Auto-detect hardware (cameras, CAN bus, GPIO, I2C, SPI sensors)
- Device onboarding and setup wizard
- Configuration management with persistence
- Capability registration with federation
- Hot-plug hardware detection
- Device identity and naming
"""

import os
import sys
import json
import asyncio
import logging
import subprocess
import platform
import socket
import uuid
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime
from dataclasses import dataclass, asdict, field

from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
import uvicorn
import httpx

# Learning system integration
COGNITIVE_SERVICE_URL = os.environ.get("COGNITIVE_SERVICE_URL", "http://localhost:8007")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("embodiment")

# Service configuration
SERVICE_PORT = int(os.environ.get("EMBODIMENT_SERVICE_PORT", "8005"))
CONFIG_DIR = Path(os.environ.get("NEUROLINUX_CONFIG_DIR", "/etc/neurolinux"))
DATA_DIR = Path(os.environ.get("NEUROLINUX_DATA_DIR", "/var/lib/neurolinux"))

# Ensure directories exist
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

# FastAPI app
app = FastAPI(
    title="NeuroLinux Embodiment Service",
    description="Device onboarding and hardware management",
    version="1.0.0"
)


# ============ DATA MODELS ============

@dataclass
class HardwareDevice:
    """Detected hardware device"""
    device_type: str  # camera, can, gpio, i2c, spi, usb, serial
    device_path: str
    name: str
    vendor: Optional[str] = None
    model: Optional[str] = None
    capabilities: List[str] = field(default_factory=list)
    status: str = "detected"  # detected, configured, active, error
    config: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DeviceIdentity:
    """Device identity and metadata"""
    device_id: str
    device_name: str
    hostname: str
    platform: str
    architecture: str
    created_at: str
    capabilities: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    location: Optional[str] = None
    owner: Optional[str] = None


@dataclass
class DeviceConfig:
    """Device configuration"""
    identity: DeviceIdentity
    hardware: List[HardwareDevice]
    services: Dict[str, bool]  # service_name -> enabled
    network: Dict[str, Any]
    settings: Dict[str, Any]


class SetupRequest(BaseModel):
    device_name: str
    location: Optional[str] = None
    owner: Optional[str] = None
    tags: Optional[List[str]] = None
    enable_services: Optional[List[str]] = None


class HardwareConfigRequest(BaseModel):
    device_path: str
    config: Dict[str, Any]


# ============ HARDWARE DETECTION ============

class HardwareDetector:
    """Detect and enumerate hardware devices"""
    
    def __init__(self):
        self.detected_devices: List[HardwareDevice] = []
    
    def detect_all(self) -> List[HardwareDevice]:
        """Detect all available hardware"""
        self.detected_devices = []
        
        self._detect_cameras()
        self._detect_can_interfaces()
        self._detect_gpio()
        self._detect_i2c_devices()
        self._detect_spi_devices()
        self._detect_serial_ports()
        self._detect_usb_devices()
        
        return self.detected_devices
    
    def _detect_cameras(self):
        """Detect video capture devices"""
        try:
            # Check /dev/video* devices
            video_devices = list(Path("/dev").glob("video*"))
            
            for dev in video_devices:
                device = HardwareDevice(
                    device_type="camera",
                    device_path=str(dev),
                    name=f"Camera {dev.name}",
                    capabilities=["capture", "stream"]
                )
                
                # Try to get device info via v4l2
                try:
                    result = subprocess.run(
                        ["v4l2-ctl", "-d", str(dev), "--info"],
                        capture_output=True, text=True, timeout=5
                    )
                    if result.returncode == 0:
                        for line in result.stdout.split("\n"):
                            if "Card type" in line:
                                device.model = line.split(":")[-1].strip()
                            elif "Driver name" in line:
                                device.vendor = line.split(":")[-1].strip()
                except:
                    pass
                
                self.detected_devices.append(device)
                logger.info(f"📷 Detected camera: {dev}")
                
        except Exception as e:
            logger.warning(f"Camera detection error: {e}")
    
    def _detect_can_interfaces(self):
        """Detect CAN bus interfaces"""
        try:
            # Check for socketcan interfaces
            result = subprocess.run(
                ["ip", "link", "show", "type", "can"],
                capture_output=True, text=True, timeout=5
            )
            
            if result.returncode == 0 and result.stdout.strip():
                for line in result.stdout.split("\n"):
                    if ":" in line and "can" in line.lower():
                        parts = line.split(":")
                        if len(parts) >= 2:
                            iface = parts[1].strip().split()[0]
                            device = HardwareDevice(
                                device_type="can",
                                device_path=iface,
                                name=f"CAN Interface {iface}",
                                capabilities=["can2.0", "canfd"]
                            )
                            self.detected_devices.append(device)
                            logger.info(f"🚗 Detected CAN interface: {iface}")
            
            # Check for serial CAN adapters (slcan)
            for dev in Path("/dev").glob("ttyUSB*"):
                # Could be a serial CAN adapter
                device = HardwareDevice(
                    device_type="serial_can",
                    device_path=str(dev),
                    name=f"Serial CAN {dev.name}",
                    capabilities=["slcan"],
                    status="detected"
                )
                self.detected_devices.append(device)
                
        except Exception as e:
            logger.warning(f"CAN detection error: {e}")
    
    def _detect_gpio(self):
        """Detect GPIO availability"""
        try:
            gpio_path = Path("/sys/class/gpio")
            if gpio_path.exists():
                # Check for gpiochip devices
                gpiochips = list(gpio_path.glob("gpiochip*"))
                
                for chip in gpiochips:
                    try:
                        ngpio = int((chip / "ngpio").read_text().strip())
                        base = int((chip / "base").read_text().strip())
                        label = (chip / "label").read_text().strip() if (chip / "label").exists() else chip.name
                        
                        device = HardwareDevice(
                            device_type="gpio",
                            device_path=str(chip),
                            name=f"GPIO {label}",
                            capabilities=[f"{ngpio}_pins"],
                            config={"base": base, "ngpio": ngpio}
                        )
                        self.detected_devices.append(device)
                        logger.info(f"📍 Detected GPIO: {label} ({ngpio} pins)")
                    except:
                        pass
                        
        except Exception as e:
            logger.warning(f"GPIO detection error: {e}")
    
    def _detect_i2c_devices(self):
        """Detect I2C buses and devices"""
        try:
            i2c_buses = list(Path("/dev").glob("i2c-*"))
            
            for bus in i2c_buses:
                device = HardwareDevice(
                    device_type="i2c",
                    device_path=str(bus),
                    name=f"I2C Bus {bus.name}",
                    capabilities=["i2c"]
                )
                
                # Try to detect devices on the bus
                try:
                    result = subprocess.run(
                        ["i2cdetect", "-y", bus.name.split("-")[1]],
                        capture_output=True, text=True, timeout=10
                    )
                    if result.returncode == 0:
                        # Parse detected addresses
                        addresses = []
                        for line in result.stdout.split("\n")[1:]:
                            for part in line.split()[1:]:
                                if part != "--" and part != "UU":
                                    try:
                                        addresses.append(int(part, 16))
                                    except:
                                        pass
                        if addresses:
                            device.config["detected_addresses"] = addresses
                            device.capabilities.append(f"{len(addresses)}_devices")
                except:
                    pass
                
                self.detected_devices.append(device)
                logger.info(f"🔌 Detected I2C bus: {bus}")
                
        except Exception as e:
            logger.warning(f"I2C detection error: {e}")
    
    def _detect_spi_devices(self):
        """Detect SPI buses"""
        try:
            spi_devices = list(Path("/dev").glob("spidev*"))
            
            for dev in spi_devices:
                device = HardwareDevice(
                    device_type="spi",
                    device_path=str(dev),
                    name=f"SPI Device {dev.name}",
                    capabilities=["spi"]
                )
                self.detected_devices.append(device)
                logger.info(f"🔌 Detected SPI device: {dev}")
                
        except Exception as e:
            logger.warning(f"SPI detection error: {e}")
    
    def _detect_serial_ports(self):
        """Detect serial ports"""
        try:
            serial_patterns = ["ttyAMA*", "ttyS*", "ttyACM*"]
            
            for pattern in serial_patterns:
                for dev in Path("/dev").glob(pattern):
                    device = HardwareDevice(
                        device_type="serial",
                        device_path=str(dev),
                        name=f"Serial Port {dev.name}",
                        capabilities=["uart"]
                    )
                    self.detected_devices.append(device)
                    logger.info(f"📟 Detected serial port: {dev}")
                    
        except Exception as e:
            logger.warning(f"Serial detection error: {e}")
    
    def _detect_usb_devices(self):
        """Detect USB devices"""
        try:
            result = subprocess.run(
                ["lsusb"],
                capture_output=True, text=True, timeout=10
            )
            
            if result.returncode == 0:
                for line in result.stdout.strip().split("\n"):
                    if line:
                        # Parse: Bus 001 Device 002: ID 1234:5678 Vendor Product
                        parts = line.split("ID ")
                        if len(parts) >= 2:
                            id_and_name = parts[1]
                            usb_id = id_and_name.split()[0]
                            name = " ".join(id_and_name.split()[1:]) if len(id_and_name.split()) > 1 else "Unknown"
                            
                            device = HardwareDevice(
                                device_type="usb",
                                device_path=usb_id,
                                name=name,
                                vendor=usb_id.split(":")[0],
                                model=usb_id.split(":")[1] if ":" in usb_id else None,
                                capabilities=["usb"]
                            )
                            self.detected_devices.append(device)
                            
        except Exception as e:
            logger.warning(f"USB detection error: {e}")


# ============ DEVICE CONFIGURATION ============

class DeviceConfigManager:
    """Manage device configuration and persistence"""
    
    def __init__(self):
        self.config_file = CONFIG_DIR / "device.json"
        self.identity_file = CONFIG_DIR / "identity.json"
        self.config: Optional[DeviceConfig] = None
        self._load_config()
    
    def _load_config(self):
        """Load configuration from disk"""
        try:
            if self.config_file.exists():
                data = json.loads(self.config_file.read_text())
                self.config = DeviceConfig(
                    identity=DeviceIdentity(**data.get("identity", {})),
                    hardware=[HardwareDevice(**h) for h in data.get("hardware", [])],
                    services=data.get("services", {}),
                    network=data.get("network", {}),
                    settings=data.get("settings", {})
                )
                logger.info("Loaded device configuration")
            else:
                self._create_default_config()
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            self._create_default_config()
    
    def _create_default_config(self):
        """Create default configuration"""
        device_id = self._get_or_create_device_id()
        hostname = socket.gethostname()
        
        identity = DeviceIdentity(
            device_id=device_id,
            device_name=hostname,
            hostname=hostname,
            platform=platform.system(),
            architecture=platform.machine(),
            created_at=datetime.now().isoformat(),
            capabilities=[],
            tags=[]
        )
        
        self.config = DeviceConfig(
            identity=identity,
            hardware=[],
            services={
                "bitnet": True,
                "federation": True,
                "voice": False,
                "vision": False,
                "embodiment": True
            },
            network={
                "federation_port": 8002,
                "mdns_enabled": True
            },
            settings={
                "auto_start_services": True,
                "hardware_auto_detect": True,
                "log_level": "INFO"
            }
        )
        
        self._save_config()
        logger.info(f"Created default configuration for device: {device_id}")
    
    def _get_or_create_device_id(self) -> str:
        """Get or create a unique device ID"""
        if self.identity_file.exists():
            try:
                data = json.loads(self.identity_file.read_text())
                return data.get("device_id", str(uuid.uuid4()))
            except:
                pass
        
        # Generate new device ID
        device_id = str(uuid.uuid4())
        
        # Try to use hardware-based ID if available
        try:
            # Try machine-id
            machine_id_file = Path("/etc/machine-id")
            if machine_id_file.exists():
                device_id = machine_id_file.read_text().strip()[:32]
        except:
            pass
        
        # Save identity
        self.identity_file.write_text(json.dumps({
            "device_id": device_id,
            "created_at": datetime.now().isoformat()
        }))
        
        return device_id
    
    def _save_config(self):
        """Save configuration to disk"""
        try:
            data = {
                "identity": asdict(self.config.identity),
                "hardware": [asdict(h) for h in self.config.hardware],
                "services": self.config.services,
                "network": self.config.network,
                "settings": self.config.settings
            }
            self.config_file.write_text(json.dumps(data, indent=2))
            logger.info("Configuration saved")
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
    
    def update_identity(self, **kwargs):
        """Update device identity"""
        for key, value in kwargs.items():
            if hasattr(self.config.identity, key):
                setattr(self.config.identity, key, value)
        self._save_config()
    
    def update_hardware(self, hardware: List[HardwareDevice]):
        """Update detected hardware"""
        self.config.hardware = hardware
        self._save_config()
    
    def update_capabilities(self, capabilities: List[str]):
        """Update device capabilities"""
        self.config.identity.capabilities = capabilities
        self._save_config()
    
    def set_service_enabled(self, service: str, enabled: bool):
        """Enable or disable a service"""
        self.config.services[service] = enabled
        self._save_config()
    
    def update_settings(self, settings: Dict[str, Any]):
        """Update device settings"""
        self.config.settings.update(settings)
        self._save_config()
    
    def get_config(self) -> Dict[str, Any]:
        """Get full configuration as dict"""
        return {
            "identity": asdict(self.config.identity),
            "hardware": [asdict(h) for h in self.config.hardware],
            "services": self.config.services,
            "network": self.config.network,
            "settings": self.config.settings
        }


# ============ EMBODIMENT SERVICE ============

class EmbodimentService:
    """Main embodiment service"""
    
    def __init__(self):
        self.hardware_detector = HardwareDetector()
        self.config_manager = DeviceConfigManager()
        self.setup_complete = False
        self._check_setup_status()
    
    def _check_setup_status(self):
        """Check if initial setup is complete"""
        config = self.config_manager.config
        if config and config.identity.device_name and config.hardware:
            self.setup_complete = True
    
    def detect_hardware(self) -> List[HardwareDevice]:
        """Detect all hardware and update config"""
        hardware = self.hardware_detector.detect_all()
        self.config_manager.update_hardware(hardware)
        
        # Update capabilities based on detected hardware
        capabilities = self._derive_capabilities(hardware)
        self.config_manager.update_capabilities(capabilities)
        
        return hardware
    
    def _derive_capabilities(self, hardware: List[HardwareDevice]) -> List[str]:
        """Derive device capabilities from hardware"""
        capabilities = ["compute"]  # Base capability
        
        hardware_types = {h.device_type for h in hardware}
        
        if "camera" in hardware_types:
            capabilities.append("vision")
        if "can" in hardware_types or "serial_can" in hardware_types:
            capabilities.append("can")
            capabilities.append("automotive")
        if "gpio" in hardware_types:
            capabilities.append("gpio")
            capabilities.append("robotics")
        if "i2c" in hardware_types or "spi" in hardware_types:
            capabilities.append("sensors")
        if "serial" in hardware_types:
            capabilities.append("serial")
        
        # Check for LLM capability
        try:
            import httpx
            response = httpx.get("http://localhost:8001/health", timeout=2)
            if response.status_code == 200:
                capabilities.append("llm")
        except:
            pass
        
        return capabilities
    
    def setup_device(self, request: SetupRequest) -> Dict[str, Any]:
        """Run device setup"""
        # Update identity
        self.config_manager.update_identity(
            device_name=request.device_name,
            location=request.location,
            owner=request.owner,
            tags=request.tags or []
        )
        
        # Detect hardware
        hardware = self.detect_hardware()
        
        # Enable requested services
        if request.enable_services:
            for service in request.enable_services:
                self.config_manager.set_service_enabled(service, True)
        
        self.setup_complete = True
        
        return {
            "status": "success",
            "device_id": self.config_manager.config.identity.device_id,
            "device_name": request.device_name,
            "hardware_detected": len(hardware),
            "capabilities": self.config_manager.config.identity.capabilities
        }
    
    async def register_with_federation(self) -> Dict[str, Any]:
        """Register device with federation service"""
        try:
            import httpx
            
            config = self.config_manager.config
            
            registration = {
                "node_id": config.identity.device_id,
                "name": config.identity.device_name,
                "capabilities": config.identity.capabilities,
                "services": {k: v for k, v in config.services.items() if v},
                "hardware": [h.device_type for h in config.hardware]
            }
            
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(
                    "http://localhost:8002/register",
                    json=registration
                )
                
                if response.status_code == 200:
                    logger.info("Registered with federation service")
                    return {"status": "registered", "data": response.json()}
                else:
                    return {"status": "failed", "error": response.text}
                    
        except Exception as e:
            logger.error(f"Federation registration failed: {e}")
            return {"status": "error", "error": str(e)}
    
    def get_status(self) -> Dict[str, Any]:
        """Get embodiment service status"""
        config = self.config_manager.config
        
        return {
            "setup_complete": self.setup_complete,
            "device_id": config.identity.device_id,
            "device_name": config.identity.device_name,
            "platform": config.identity.platform,
            "architecture": config.identity.architecture,
            "capabilities": config.identity.capabilities,
            "hardware_count": len(config.hardware),
            "services": config.services
        }


# Global service instance
embodiment_service = EmbodimentService()


# ============ API ENDPOINTS ============

@app.get("/health")
async def health():
    """Health check"""
    return {
        "status": "healthy",
        "service": "embodiment",
        "setup_complete": embodiment_service.setup_complete
    }


@app.get("/status")
async def get_status():
    """Get embodiment service status"""
    return embodiment_service.get_status()


@app.get("/identity")
async def get_identity():
    """Get device identity"""
    return asdict(embodiment_service.config_manager.config.identity)


@app.put("/identity")
async def update_identity(
    device_name: Optional[str] = None,
    location: Optional[str] = None,
    owner: Optional[str] = None,
    tags: Optional[List[str]] = None
):
    """Update device identity"""
    updates = {}
    if device_name:
        updates["device_name"] = device_name
    if location:
        updates["location"] = location
    if owner:
        updates["owner"] = owner
    if tags is not None:
        updates["tags"] = tags
    
    embodiment_service.config_manager.update_identity(**updates)
    return {"status": "updated", "identity": asdict(embodiment_service.config_manager.config.identity)}


# ============ HARDWARE ENDPOINTS ============

@app.get("/hardware")
async def get_hardware():
    """Get detected hardware"""
    return {
        "hardware": [asdict(h) for h in embodiment_service.config_manager.config.hardware]
    }


@app.post("/hardware/detect")
async def detect_hardware():
    """Trigger hardware detection"""
    hardware = embodiment_service.detect_hardware()
    return {
        "status": "detected",
        "count": len(hardware),
        "hardware": [asdict(h) for h in hardware]
    }


@app.post("/hardware/configure")
async def configure_hardware(request: HardwareConfigRequest):
    """Configure a specific hardware device"""
    hardware = embodiment_service.config_manager.config.hardware
    
    for h in hardware:
        if h.device_path == request.device_path:
            h.config.update(request.config)
            h.status = "configured"
            embodiment_service.config_manager._save_config()
            return {"status": "configured", "device": asdict(h)}
    
    raise HTTPException(status_code=404, detail="Hardware device not found")


# ============ SETUP ENDPOINTS ============

@app.get("/setup/status")
async def get_setup_status():
    """Get setup status"""
    return {
        "setup_complete": embodiment_service.setup_complete,
        "device_id": embodiment_service.config_manager.config.identity.device_id
    }


@app.post("/setup")
async def run_setup(request: SetupRequest, background_tasks: BackgroundTasks):
    """Run device setup"""
    result = embodiment_service.setup_device(request)
    
    # Register with federation in background
    background_tasks.add_task(embodiment_service.register_with_federation)
    
    return result


@app.post("/setup/wizard")
async def setup_wizard():
    """Get setup wizard data (hardware detection + suggestions)"""
    # Detect hardware
    hardware = embodiment_service.detect_hardware()
    
    # Generate suggestions based on hardware
    suggestions = {
        "device_name": socket.gethostname(),
        "recommended_services": ["bitnet", "federation"],
        "detected_capabilities": embodiment_service.config_manager.config.identity.capabilities
    }
    
    # Add service suggestions based on hardware
    hardware_types = {h.device_type for h in hardware}
    if "camera" in hardware_types:
        suggestions["recommended_services"].append("vision")
    if "can" in hardware_types or "serial_can" in hardware_types:
        suggestions["recommended_services"].append("can_bridge")
    
    return {
        "hardware": [asdict(h) for h in hardware],
        "suggestions": suggestions,
        "current_config": embodiment_service.config_manager.get_config()
    }


# ============ SERVICES ENDPOINTS ============

@app.get("/services")
async def get_services():
    """Get service status"""
    return embodiment_service.config_manager.config.services


@app.post("/services/{service}/enable")
async def enable_service(service: str):
    """Enable a service"""
    embodiment_service.config_manager.set_service_enabled(service, True)
    return {"status": "enabled", "service": service}


@app.post("/services/{service}/disable")
async def disable_service(service: str):
    """Disable a service"""
    embodiment_service.config_manager.set_service_enabled(service, False)
    return {"status": "disabled", "service": service}


# ============ SETTINGS ENDPOINTS ============

@app.get("/settings")
async def get_settings():
    """Get device settings"""
    return embodiment_service.config_manager.config.settings


@app.put("/settings")
async def update_settings(settings: Dict[str, Any]):
    """Update device settings"""
    embodiment_service.config_manager.update_settings(settings)
    return {"status": "updated", "settings": embodiment_service.config_manager.config.settings}


# ============ CAPABILITIES ENDPOINTS ============

@app.get("/capabilities")
async def get_capabilities():
    """Get device capabilities"""
    return {
        "capabilities": embodiment_service.config_manager.config.identity.capabilities
    }


# ============ FEDERATION ENDPOINTS ============

@app.post("/federation/register")
async def register_federation():
    """Register with federation service"""
    result = await embodiment_service.register_with_federation()
    return result


@app.get("/config")
async def get_full_config():
    """Get full device configuration"""
    return embodiment_service.config_manager.get_config()


@app.post("/config/export")
async def export_config():
    """Export configuration for backup"""
    config = embodiment_service.config_manager.get_config()
    config["exported_at"] = datetime.now().isoformat()
    return config


@app.post("/config/import")
async def import_config(config: Dict[str, Any]):
    """Import configuration from backup"""
    try:
        # Validate and import
        if "identity" in config:
            for key, value in config["identity"].items():
                if key != "device_id":  # Don't overwrite device_id
                    embodiment_service.config_manager.update_identity(**{key: value})
        
        if "services" in config:
            for service, enabled in config["services"].items():
                embodiment_service.config_manager.set_service_enabled(service, enabled)
        
        if "settings" in config:
            embodiment_service.config_manager.update_settings(config["settings"])
        
        return {"status": "imported"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============================================================================
# LEARNING SYSTEM INTEGRATION
# ============================================================================

async def capture_embodiment_training(scenario: str, hardware: List[str], action: str, outcome: str):
    """Capture hardware/embodiment scenario for training"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": f"Embodiment scenario: {scenario}\nHardware involved: {', '.join(hardware)}",
                    "response": f"Action taken: {action}\nOutcome: {outcome}",
                    "domain": "robotics_safety",
                    "teacher_provider": "embodiment_system"
                }
            )
            logger.info(f"🎓 Embodiment training captured: {scenario[:30]}...")
    except Exception as e:
        logger.warning(f"Failed to capture embodiment training: {e}")


@app.post("/embodiment/train")
async def add_embodiment_training(scenario: str, hardware: List[str], action: str, outcome: str):
    """Manually add embodiment training example"""
    await capture_embodiment_training(scenario, hardware, action, outcome)
    return {"status": "captured", "scenario": scenario}


@app.post("/embodiment/learn_hardware")
async def learn_hardware_interaction(device_type: str, device_path: str, operation: str, result: str):
    """Learn from hardware interaction"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": f"Hardware interaction: {device_type} at {device_path}\nOperation: {operation}",
                    "response": f"Result: {result}",
                    "domain": "robotics_safety",
                    "teacher_provider": "hardware_interaction"
                }
            )
        return {"status": "learned", "device_type": device_type}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.post("/embodiment/learn_onboarding")
async def learn_onboarding_flow(device_name: str, steps_completed: List[str], issues: List[str], resolution: str):
    """Learn from device onboarding experience"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": f"Device onboarding: {device_name}\nSteps: {', '.join(steps_completed)}\nIssues: {', '.join(issues) if issues else 'None'}",
                    "response": f"Resolution: {resolution}",
                    "domain": "general_assistant",
                    "teacher_provider": "onboarding_flow"
                }
            )
        return {"status": "learned", "device_name": device_name}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.post("/embodiment/learn_gpio")
async def learn_gpio_control(pin: int, operation: str, context: str, outcome: str):
    """Learn from GPIO control operations"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": f"GPIO control: Pin {pin}\nOperation: {operation}\nContext: {context}",
                    "response": f"Outcome: {outcome}",
                    "domain": "smart_home",
                    "teacher_provider": "gpio_control"
                }
            )
        return {"status": "learned", "pin": pin}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.post("/embodiment/learn_can")
async def learn_can_bus(message_id: str, data: str, context: str, response: str):
    """Learn from CAN bus interactions"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": f"CAN bus message: ID={message_id}, Data={data}\nContext: {context}",
                    "response": f"System response: {response}",
                    "domain": "automotive",
                    "teacher_provider": "can_bus"
                }
            )
        return {"status": "learned", "message_id": message_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
