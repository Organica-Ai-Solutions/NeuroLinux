#!/usr/bin/env python3
"""
NeuroLinux Sensor Hub - Real Hardware Sensor Interface
Supports: IMU (MPU6050/BNO055), GPS (NEO-6M), Ultrasonic, Battery ADC
"""

import time
import struct
import math
from typing import Dict, Any, Optional
from dataclasses import dataclass

@dataclass
class SensorConfig:
    imu_address: int = 0x68  # MPU6050 default
    gps_port: str = "/dev/ttyAMA0"
    gps_baud: int = 9600
    ultrasonic_trigger: int = 18
    ultrasonic_echo: int = 25
    battery_adc_channel: int = 0
    i2c_bus: int = 1

class IMUSensor:
    """IMU sensor (MPU6050/BNO055)"""
    
    MPU6050_ADDR = 0x68
    PWR_MGMT_1 = 0x6B
    ACCEL_XOUT_H = 0x3B
    GYRO_XOUT_H = 0x43
    TEMP_OUT_H = 0x41
    
    def __init__(self, address: int = 0x68, bus: int = 1):
        self.address = address
        self.bus_num = bus
        self._bus = None
        self._init_imu()
    
    def _init_imu(self):
        try:
            import smbus2
            self._bus = smbus2.SMBus(self.bus_num)
            # Wake up MPU6050
            self._bus.write_byte_data(self.address, self.PWR_MGMT_1, 0)
            time.sleep(0.1)
            print("✅ IMU (MPU6050) initialized")
        except ImportError:
            print("⚠️ smbus2 not available - using simulation")
        except Exception as e:
            print(f"⚠️ IMU init failed: {e} - using simulation")
    
    def _read_word(self, reg: int) -> int:
        """Read 16-bit signed value"""
        if not self._bus:
            return 0
        high = self._bus.read_byte_data(self.address, reg)
        low = self._bus.read_byte_data(self.address, reg + 1)
        value = (high << 8) + low
        if value >= 0x8000:
            value = -((65535 - value) + 1)
        return value
    
    def read(self) -> Dict[str, Any]:
        """Read IMU data"""
        if self._bus:
            try:
                # Accelerometer (±2g scale = 16384 LSB/g)
                ax = self._read_word(self.ACCEL_XOUT_H) / 16384.0 * 9.81
                ay = self._read_word(self.ACCEL_XOUT_H + 2) / 16384.0 * 9.81
                az = self._read_word(self.ACCEL_XOUT_H + 4) / 16384.0 * 9.81
                
                # Gyroscope (±250°/s scale = 131 LSB/°/s)
                gx = self._read_word(self.GYRO_XOUT_H) / 131.0
                gy = self._read_word(self.GYRO_XOUT_H + 2) / 131.0
                gz = self._read_word(self.GYRO_XOUT_H + 4) / 131.0
                
                # Temperature
                temp_raw = self._read_word(self.TEMP_OUT_H)
                temp = temp_raw / 340.0 + 36.53
                
                return {
                    "accel": {"x": round(ax, 3), "y": round(ay, 3), "z": round(az, 3)},
                    "gyro": {"x": round(gx, 2), "y": round(gy, 2), "z": round(gz, 2)},
                    "temperature": round(temp, 1),
                    "source": "hardware"
                }
            except Exception as e:
                print(f"IMU read error: {e}")
        
        # Simulation fallback
        import random
        return {
            "accel": {"x": round(random.uniform(-0.1, 0.1), 3), 
                     "y": round(random.uniform(-0.1, 0.1), 3), 
                     "z": round(9.81 + random.uniform(-0.05, 0.05), 3)},
            "gyro": {"x": round(random.uniform(-0.5, 0.5), 2),
                    "y": round(random.uniform(-0.5, 0.5), 2),
                    "z": round(random.uniform(-0.5, 0.5), 2)},
            "temperature": round(30 + random.uniform(-2, 2), 1),
            "source": "simulated"
        }


class GPSSensor:
    """GPS sensor (NEO-6M/NEO-M8N via UART)"""
    
    def __init__(self, port: str = "/dev/ttyAMA0", baud: int = 9600):
        self.port = port
        self.baud = baud
        self._serial = None
        self._last_fix = None
        self._init_gps()
    
    def _init_gps(self):
        try:
            import serial
            self._serial = serial.Serial(self.port, self.baud, timeout=1)
            print(f"✅ GPS initialized on {self.port}")
        except ImportError:
            print("⚠️ pyserial not available - using simulation")
        except Exception as e:
            print(f"⚠️ GPS init failed: {e} - using simulation")
    
    def _parse_nmea(self, sentence: str) -> Optional[Dict]:
        """Parse NMEA sentence"""
        if not sentence.startswith('$GPGGA') and not sentence.startswith('$GNGGA'):
            return None
        
        try:
            parts = sentence.split(',')
            if len(parts) < 10:
                return None
            
            # Parse latitude
            lat_raw = parts[2]
            lat_dir = parts[3]
            if lat_raw:
                lat_deg = float(lat_raw[:2])
                lat_min = float(lat_raw[2:])
                lat = lat_deg + lat_min / 60
                if lat_dir == 'S':
                    lat = -lat
            else:
                lat = 0
            
            # Parse longitude
            lon_raw = parts[4]
            lon_dir = parts[5]
            if lon_raw:
                lon_deg = float(lon_raw[:3])
                lon_min = float(lon_raw[3:])
                lon = lon_deg + lon_min / 60
                if lon_dir == 'W':
                    lon = -lon
            else:
                lon = 0
            
            # Fix quality and satellites
            fix = int(parts[6]) if parts[6] else 0
            sats = int(parts[7]) if parts[7] else 0
            alt = float(parts[9]) if parts[9] else 0
            
            return {
                "latitude": round(lat, 6),
                "longitude": round(lon, 6),
                "altitude": round(alt, 1),
                "satellites": sats,
                "fix": fix > 0
            }
        except:
            return None
    
    def read(self) -> Dict[str, Any]:
        """Read GPS data"""
        if self._serial:
            try:
                for _ in range(10):  # Try up to 10 lines
                    line = self._serial.readline().decode('ascii', errors='ignore').strip()
                    result = self._parse_nmea(line)
                    if result:
                        result["source"] = "hardware"
                        result["speed"] = 0  # Would need GPRMC for speed
                        self._last_fix = result
                        return result
                
                if self._last_fix:
                    return self._last_fix
            except Exception as e:
                print(f"GPS read error: {e}")
        
        # Simulation fallback
        return {
            "latitude": 37.7749,
            "longitude": -122.4194,
            "altitude": 15.2,
            "speed": 0,
            "satellites": 8,
            "fix": True,
            "source": "simulated"
        }


class UltrasonicSensor:
    """Ultrasonic distance sensor (HC-SR04)"""
    
    def __init__(self, trigger_pin: int = 18, echo_pin: int = 25):
        self.trigger_pin = trigger_pin
        self.echo_pin = echo_pin
        self._gpio_available = False
        self._init_ultrasonic()
    
    def _init_ultrasonic(self):
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.trigger_pin, GPIO.OUT)
            GPIO.setup(self.echo_pin, GPIO.IN)
            GPIO.output(self.trigger_pin, GPIO.LOW)
            self._gpio_available = True
            print("✅ Ultrasonic sensor initialized")
        except:
            print("⚠️ Ultrasonic init failed - using simulation")
    
    def read(self) -> Dict[str, Any]:
        """Read distance in cm"""
        if self._gpio_available:
            try:
                import RPi.GPIO as GPIO
                
                # Send trigger pulse
                GPIO.output(self.trigger_pin, GPIO.HIGH)
                time.sleep(0.00001)
                GPIO.output(self.trigger_pin, GPIO.LOW)
                
                # Wait for echo
                timeout = time.time() + 0.1
                while GPIO.input(self.echo_pin) == 0:
                    pulse_start = time.time()
                    if pulse_start > timeout:
                        break
                
                timeout = time.time() + 0.1
                while GPIO.input(self.echo_pin) == 1:
                    pulse_end = time.time()
                    if pulse_end > timeout:
                        break
                
                # Calculate distance
                duration = pulse_end - pulse_start
                distance = duration * 17150  # Speed of sound / 2
                
                return {
                    "front": round(min(distance, 400), 1),
                    "unit": "cm",
                    "source": "hardware"
                }
            except Exception as e:
                print(f"Ultrasonic error: {e}")
        
        # Simulation
        import random
        return {
            "front": round(random.uniform(20, 200), 1),
            "unit": "cm",
            "source": "simulated"
        }


class BatterySensor:
    """Battery voltage/percentage via ADC"""
    
    def __init__(self, channel: int = 0, vref: float = 3.3, divider_ratio: float = 4.0):
        self.channel = channel
        self.vref = vref
        self.divider_ratio = divider_ratio
        self._adc = None
        self._init_adc()
    
    def _init_adc(self):
        try:
            import spidev
            self._adc = spidev.SpiDev()
            self._adc.open(0, 0)
            self._adc.max_speed_hz = 1000000
            print("✅ Battery ADC initialized")
        except:
            print("⚠️ ADC init failed - using simulation")
    
    def _read_adc(self, channel: int) -> int:
        """Read MCP3008 ADC channel"""
        if not self._adc:
            return 512
        cmd = [1, (8 + channel) << 4, 0]
        result = self._adc.xfer2(cmd)
        return ((result[1] & 3) << 8) + result[2]
    
    def read(self) -> Dict[str, Any]:
        """Read battery status"""
        if self._adc:
            try:
                raw = self._read_adc(self.channel)
                voltage = (raw / 1023.0) * self.vref * self.divider_ratio
                
                # Estimate percentage (assuming 3S LiPo: 9V-12.6V)
                min_v, max_v = 9.0, 12.6
                percentage = max(0, min(100, (voltage - min_v) / (max_v - min_v) * 100))
                
                return {
                    "voltage": round(voltage, 2),
                    "percentage": round(percentage),
                    "charging": False,
                    "source": "hardware"
                }
            except Exception as e:
                print(f"Battery read error: {e}")
        
        # Simulation
        import random
        return {
            "voltage": round(11.1 + random.uniform(-0.5, 0.5), 2),
            "percentage": round(75 + random.uniform(-5, 5)),
            "charging": False,
            "source": "simulated"
        }


class SensorHub:
    """Central sensor hub managing all sensors"""
    
    def __init__(self, config: SensorConfig = None):
        self.config = config or SensorConfig()
        self.imu = IMUSensor(self.config.imu_address, self.config.i2c_bus)
        self.gps = GPSSensor(self.config.gps_port, self.config.gps_baud)
        self.ultrasonic = UltrasonicSensor(self.config.ultrasonic_trigger, self.config.ultrasonic_echo)
        self.battery = BatterySensor(self.config.battery_adc_channel)
    
    def read_all(self) -> Dict[str, Any]:
        """Read all sensors"""
        return {
            "imu": self.imu.read(),
            "gps": self.gps.read(),
            "distance": self.ultrasonic.read(),
            "battery": self.battery.read(),
            "timestamp": time.time()
        }
    
    def read_imu(self) -> Dict[str, Any]:
        return self.imu.read()
    
    def read_gps(self) -> Dict[str, Any]:
        return self.gps.read()
    
    def read_distance(self) -> Dict[str, Any]:
        return self.ultrasonic.read()
    
    def read_battery(self) -> Dict[str, Any]:
        return self.battery.read()


# Singleton
_sensor_hub = None

def get_sensor_hub() -> SensorHub:
    global _sensor_hub
    if _sensor_hub is None:
        _sensor_hub = SensorHub()
    return _sensor_hub
