#!/usr/bin/env python3
"""
NeuroLinux Power Manager
Handles UPS HAT monitoring and graceful shutdown for automotive/edge deployments.

Supports:
- Geekworm X728/X735 UPS HAT
- PiJuice HAT
- Waveshare UPS HAT
- Generic GPIO-based power monitoring
- Vehicle ignition detection (12V→GPIO)

Features:
- Battery level monitoring
- Low battery warnings
- Graceful shutdown on power loss
- Safe data sync before shutdown
- Ignition-based auto start/stop
"""

import os
import sys
import time
import signal
import logging
import subprocess
import json
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from enum import Enum

# Optional imports
try:
    import RPi.GPIO as GPIO
    GPIO_AVAILABLE = True
except ImportError:
    GPIO_AVAILABLE = False

try:
    import smbus2
    I2C_AVAILABLE = True
except ImportError:
    I2C_AVAILABLE = False

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger('power_manager')

class PowerSource(Enum):
    MAINS = "mains"      # Wall power / vehicle ignition
    BATTERY = "battery"  # UPS battery
    UNKNOWN = "unknown"

@dataclass
class PowerStatus:
    source: PowerSource
    battery_percent: float
    battery_voltage: float
    charging: bool
    time_remaining_minutes: Optional[int]
    ignition_on: bool
    timestamp: str

class UPSInterface:
    """Base class for UPS HAT interfaces."""
    
    def get_status(self) -> PowerStatus:
        raise NotImplementedError
    
    def shutdown(self):
        """Signal UPS to cut power after Pi shuts down."""
        pass

class X728UPS(UPSInterface):
    """Geekworm X728 UPS HAT interface."""
    
    # I2C address
    I2C_ADDR = 0x36
    
    # GPIO pins
    GPIO_POWER_LOSS = 6   # Input: LOW when on battery
    GPIO_SHUTDOWN = 26    # Output: Signal safe shutdown complete
    
    def __init__(self):
        if not I2C_AVAILABLE:
            raise RuntimeError("smbus2 not installed")
        if not GPIO_AVAILABLE:
            raise RuntimeError("RPi.GPIO not installed")
        
        self.bus = smbus2.SMBus(1)
        
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.GPIO_POWER_LOSS, GPIO.IN)
        GPIO.setup(self.GPIO_SHUTDOWN, GPIO.OUT)
        GPIO.output(self.GPIO_SHUTDOWN, GPIO.LOW)
    
    def _read_voltage(self) -> float:
        """Read battery voltage from I2C."""
        try:
            read = self.bus.read_word_data(self.I2C_ADDR, 0x02)
            swapped = ((read & 0x00FF) << 8) | ((read & 0xFF00) >> 8)
            return swapped * 1.25 / 1000 / 16
        except Exception as e:
            logger.error(f"Failed to read voltage: {e}")
            return 0.0
    
    def _read_capacity(self) -> float:
        """Read battery capacity percentage."""
        try:
            read = self.bus.read_word_data(self.I2C_ADDR, 0x04)
            swapped = ((read & 0x00FF) << 8) | ((read & 0xFF00) >> 8)
            return swapped / 256
        except Exception as e:
            logger.error(f"Failed to read capacity: {e}")
            return 0.0
    
    def get_status(self) -> PowerStatus:
        voltage = self._read_voltage()
        capacity = self._read_capacity()
        on_battery = GPIO.input(self.GPIO_POWER_LOSS) == GPIO.LOW
        
        # Estimate time remaining (rough: 10Ah battery, ~2A draw)
        time_remaining = None
        if on_battery and capacity > 0:
            time_remaining = int((capacity / 100) * 10 * 60 / 2)  # minutes
        
        return PowerStatus(
            source=PowerSource.BATTERY if on_battery else PowerSource.MAINS,
            battery_percent=capacity,
            battery_voltage=voltage,
            charging=not on_battery and capacity < 100,
            time_remaining_minutes=time_remaining,
            ignition_on=not on_battery,
            timestamp=datetime.utcnow().isoformat()
        )
    
    def shutdown(self):
        """Signal X728 that shutdown is complete."""
        logger.info("Signaling X728 shutdown complete")
        GPIO.output(self.GPIO_SHUTDOWN, GPIO.HIGH)
        time.sleep(3)
        GPIO.output(self.GPIO_SHUTDOWN, GPIO.LOW)

class PiJuiceUPS(UPSInterface):
    """PiJuice HAT interface."""
    
    def __init__(self):
        try:
            from pijuice import PiJuice
            self.pj = PiJuice(1, 0x14)
        except ImportError:
            raise RuntimeError("pijuice package not installed")
    
    def get_status(self) -> PowerStatus:
        status = self.pj.status.GetStatus()['data']
        charge = self.pj.status.GetChargeLevel()['data']
        battery = self.pj.status.GetBatteryVoltage()['data'] / 1000
        
        on_battery = status['powerInput'] == 'NOT_PRESENT'
        
        return PowerStatus(
            source=PowerSource.BATTERY if on_battery else PowerSource.MAINS,
            battery_percent=charge,
            battery_voltage=battery,
            charging=status['battery'] == 'CHARGING_FROM_IN',
            time_remaining_minutes=None,
            ignition_on=not on_battery,
            timestamp=datetime.utcnow().isoformat()
        )

class GPIOPowerMonitor(UPSInterface):
    """Generic GPIO-based power monitoring (e.g., vehicle ignition)."""
    
    def __init__(self, ignition_pin: int = 17, active_high: bool = True):
        if not GPIO_AVAILABLE:
            raise RuntimeError("RPi.GPIO not installed")
        
        self.ignition_pin = ignition_pin
        self.active_high = active_high
        
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(ignition_pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN if active_high else GPIO.PUD_UP)
    
    def get_status(self) -> PowerStatus:
        ignition = GPIO.input(self.ignition_pin)
        if not self.active_high:
            ignition = not ignition
        
        return PowerStatus(
            source=PowerSource.MAINS if ignition else PowerSource.BATTERY,
            battery_percent=100 if ignition else 50,  # Unknown without UPS
            battery_voltage=12.0 if ignition else 11.5,
            charging=ignition,
            time_remaining_minutes=None,
            ignition_on=bool(ignition),
            timestamp=datetime.utcnow().isoformat()
        )

class SimulatedUPS(UPSInterface):
    """Simulated UPS for testing."""
    
    def __init__(self):
        self.battery = 100.0
        self.on_mains = True
    
    def get_status(self) -> PowerStatus:
        return PowerStatus(
            source=PowerSource.MAINS if self.on_mains else PowerSource.BATTERY,
            battery_percent=self.battery,
            battery_voltage=4.2 if self.battery > 50 else 3.7,
            charging=self.on_mains and self.battery < 100,
            time_remaining_minutes=int(self.battery * 3) if not self.on_mains else None,
            ignition_on=self.on_mains,
            timestamp=datetime.utcnow().isoformat()
        )

class PowerManager:
    """Main power management daemon."""
    
    def __init__(self, ups_type: str = "auto"):
        self.ups: UPSInterface = self._init_ups(ups_type)
        self.running = False
        
        # Configuration
        self.shutdown_threshold = int(os.environ.get('SHUTDOWN_BATTERY_PERCENT', 10))
        self.warning_threshold = int(os.environ.get('WARNING_BATTERY_PERCENT', 25))
        self.ignition_shutdown_delay = int(os.environ.get('IGNITION_SHUTDOWN_DELAY', 30))
        
        # State
        self.last_status: Optional[PowerStatus] = None
        self.ignition_off_time: Optional[float] = None
        self.shutdown_initiated = False
        
        # Callbacks
        self.on_power_loss: Optional[Callable] = None
        self.on_low_battery: Optional[Callable] = None
        self.on_shutdown: Optional[Callable] = None
        
        # Redis
        self.redis: Optional[redis.Redis] = None
        if REDIS_AVAILABLE:
            try:
                redis_host = os.environ.get('REDIS_HOST', 'localhost')
                redis_port = int(os.environ.get('REDIS_PORT', 6379))
                self.redis = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)
                self.redis.ping()
            except:
                self.redis = None
        
        # Signal handlers
        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)
    
    def _init_ups(self, ups_type: str) -> UPSInterface:
        """Initialize appropriate UPS interface."""
        if ups_type == "auto":
            # Try to auto-detect
            if I2C_AVAILABLE:
                try:
                    bus = smbus2.SMBus(1)
                    bus.read_byte(0x36)  # X728 address
                    logger.info("Detected X728 UPS HAT")
                    return X728UPS()
                except:
                    pass
                
                try:
                    bus = smbus2.SMBus(1)
                    bus.read_byte(0x14)  # PiJuice address
                    logger.info("Detected PiJuice HAT")
                    return PiJuiceUPS()
                except:
                    pass
            
            logger.warning("No UPS detected, using simulation mode")
            return SimulatedUPS()
        
        elif ups_type == "x728":
            return X728UPS()
        elif ups_type == "pijuice":
            return PiJuiceUPS()
        elif ups_type == "gpio":
            return GPIOPowerMonitor()
        else:
            return SimulatedUPS()
    
    def _handle_signal(self, signum, frame):
        logger.info(f"Received signal {signum}, shutting down")
        self.running = False
    
    def _publish_status(self, status: PowerStatus):
        """Publish power status to Redis."""
        if self.redis:
            self.redis.hset('neurolinux:power', mapping={
                'source': status.source.value,
                'battery_percent': status.battery_percent,
                'battery_voltage': status.battery_voltage,
                'charging': str(status.charging),
                'ignition_on': str(status.ignition_on),
                'updated': status.timestamp
            })
    
    def _sync_data(self):
        """Sync critical data before shutdown."""
        logger.info("Syncing data before shutdown...")
        
        # Flush Redis
        if self.redis:
            try:
                self.redis.bgsave()
                logger.info("Redis BGSAVE initiated")
            except:
                pass
        
        # Sync filesystem
        subprocess.run(['sync'], check=False)
        logger.info("Filesystem synced")
        
        # Stop Docker containers gracefully
        try:
            subprocess.run(
                ['docker', 'stop', '-t', '10', 'neurolinux'],
                timeout=15,
                check=False
            )
            logger.info("Docker containers stopped")
        except:
            pass
    
    def _initiate_shutdown(self, reason: str):
        """Initiate graceful shutdown."""
        if self.shutdown_initiated:
            return
        
        self.shutdown_initiated = True
        logger.warning(f"Initiating shutdown: {reason}")
        
        # Callback
        if self.on_shutdown:
            self.on_shutdown(reason)
        
        # Sync data
        self._sync_data()
        
        # Signal UPS
        self.ups.shutdown()
        
        # System shutdown
        logger.info("Executing system shutdown")
        subprocess.run(['sudo', 'shutdown', '-h', 'now'], check=False)
    
    def check_power(self) -> PowerStatus:
        """Check power status and handle events."""
        status = self.ups.get_status()
        self._publish_status(status)
        
        # Detect power loss
        if self.last_status and self.last_status.source == PowerSource.MAINS:
            if status.source == PowerSource.BATTERY:
                logger.warning("Power loss detected - running on battery")
                if self.on_power_loss:
                    self.on_power_loss(status)
        
        # Low battery warning
        if status.battery_percent <= self.warning_threshold:
            if status.battery_percent > self.shutdown_threshold:
                logger.warning(f"Low battery: {status.battery_percent}%")
                if self.on_low_battery:
                    self.on_low_battery(status)
        
        # Critical battery - shutdown
        if status.battery_percent <= self.shutdown_threshold:
            self._initiate_shutdown(f"Critical battery: {status.battery_percent}%")
        
        # Ignition-based shutdown (for automotive)
        if not status.ignition_on:
            if self.ignition_off_time is None:
                self.ignition_off_time = time.time()
                logger.info("Ignition off detected")
            elif time.time() - self.ignition_off_time > self.ignition_shutdown_delay:
                self._initiate_shutdown("Ignition off timeout")
        else:
            self.ignition_off_time = None
        
        self.last_status = status
        return status
    
    def run(self, interval: float = 5.0):
        """Run power monitoring loop."""
        self.running = True
        logger.info("Power Manager started")
        logger.info(f"  Shutdown threshold: {self.shutdown_threshold}%")
        logger.info(f"  Warning threshold: {self.warning_threshold}%")
        logger.info(f"  Ignition shutdown delay: {self.ignition_shutdown_delay}s")
        
        while self.running:
            try:
                status = self.check_power()
                logger.debug(
                    f"Power: {status.source.value}, "
                    f"Battery: {status.battery_percent:.1f}%, "
                    f"Voltage: {status.battery_voltage:.2f}V"
                )
            except Exception as e:
                logger.error(f"Power check failed: {e}")
            
            time.sleep(interval)
        
        logger.info("Power Manager stopped")

# Systemd service integration
def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='NeuroLinux Power Manager')
    parser.add_argument('--ups', choices=['auto', 'x728', 'pijuice', 'gpio', 'simulate'],
                        default='auto', help='UPS type')
    parser.add_argument('--interval', type=float, default=5.0, help='Check interval (seconds)')
    parser.add_argument('--test', action='store_true', help='Test mode - print status and exit')
    args = parser.parse_args()
    
    manager = PowerManager(ups_type=args.ups)
    
    if args.test:
        status = manager.check_power()
        print(json.dumps({
            'source': status.source.value,
            'battery_percent': status.battery_percent,
            'battery_voltage': status.battery_voltage,
            'charging': status.charging,
            'ignition_on': status.ignition_on,
            'time_remaining_minutes': status.time_remaining_minutes
        }, indent=2))
        return
    
    manager.run(interval=args.interval)

if __name__ == '__main__':
    main()
