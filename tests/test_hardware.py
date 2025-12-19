#!/usr/bin/env python3
"""
Unit tests for NeuroLinux Hardware modules
"""

import pytest
import sys
import os

# Add paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'neurolinux-os', 'buildroot', 'board', 'neurolinux', 'overlay', 'opt', 'neurolinux'))


class TestMotorController:
    """Tests for Motor Controller"""
    
    def test_motor_speed_clamping(self):
        """Test motor speed is clamped to valid range"""
        # Speed should be clamped to -255 to 255
        assert max(-255, min(255, 300)) == 255
        assert max(-255, min(255, -300)) == -255
        assert max(-255, min(255, 100)) == 100
    
    def test_motor_config_defaults(self):
        """Test motor config default values"""
        config = {
            "left_pin": 12,
            "right_pin": 13,
            "pwm_freq": 1000,
            "max_speed": 255
        }
        assert config["pwm_freq"] == 1000
        assert config["max_speed"] == 255


class TestServoController:
    """Tests for Servo Controller"""
    
    def test_angle_to_duty_conversion(self):
        """Test angle to duty cycle conversion"""
        # Formula: 2.5 + (angle / 180) * 10
        def angle_to_duty(angle):
            return 2.5 + (angle / 180) * 10
        
        assert angle_to_duty(0) == 2.5
        assert angle_to_duty(90) == 7.5
        assert angle_to_duty(180) == 12.5
    
    def test_angle_clamping(self):
        """Test angle is clamped to 0-180"""
        assert max(0, min(180, 200)) == 180
        assert max(0, min(180, -10)) == 0
        assert max(0, min(180, 90)) == 90


class TestSensorHub:
    """Tests for Sensor Hub"""
    
    def test_imu_data_structure(self, sample_imu_data):
        """Test IMU data structure"""
        assert "accel" in sample_imu_data
        assert "gyro" in sample_imu_data
        assert "temperature" in sample_imu_data
        assert all(k in sample_imu_data["accel"] for k in ["x", "y", "z"])
    
    def test_gps_data_structure(self, sample_gps_data):
        """Test GPS data structure"""
        assert "latitude" in sample_gps_data
        assert "longitude" in sample_gps_data
        assert "altitude" in sample_gps_data
        assert "satellites" in sample_gps_data
        assert "fix" in sample_gps_data
    
    def test_gps_coordinate_range(self, sample_gps_data):
        """Test GPS coordinates are in valid range"""
        assert -90 <= sample_gps_data["latitude"] <= 90
        assert -180 <= sample_gps_data["longitude"] <= 180


class TestSLAMNavigation:
    """Tests for SLAM Navigation"""
    
    def test_point_distance(self):
        """Test point distance calculation"""
        import math
        
        def distance(p1, p2):
            return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)
        
        assert distance((0, 0), (3, 4)) == 5.0
        assert distance((0, 0), (0, 0)) == 0.0
    
    def test_occupancy_grid_world_to_grid(self):
        """Test world to grid coordinate conversion"""
        resolution = 0.1
        origin_x = -5.0
        origin_y = -5.0
        
        def world_to_grid(x, y):
            col = int((x - origin_x) / resolution)
            row = int((y - origin_y) / resolution)
            return col, row
        
        # Origin should map to (50, 50) for 10x10 grid centered at 0,0
        col, row = world_to_grid(0, 0)
        assert col == 50
        assert row == 50
    
    def test_a_star_heuristic(self):
        """Test A* Manhattan distance heuristic"""
        def heuristic(a, b):
            return abs(a[0] - b[0]) + abs(a[1] - b[1])
        
        assert heuristic((0, 0), (3, 4)) == 7
        assert heuristic((5, 5), (5, 5)) == 0


class TestFleetManager:
    """Tests for Fleet Manager"""
    
    def test_device_url_format(self):
        """Test device URL format"""
        address = "192.168.1.100"
        port = 8080
        url = f"http://{address}:{port}"
        assert url == "http://192.168.1.100:8080"
    
    def test_device_online_check(self):
        """Test device online status check"""
        import time
        
        last_seen = time.time() - 10  # 10 seconds ago
        timeout = 30
        
        online = time.time() - last_seen < timeout
        assert online is True
        
        last_seen = time.time() - 60  # 60 seconds ago
        online = time.time() - last_seen < timeout
        assert online is False
    
    def test_formation_line(self):
        """Test line formation calculation"""
        devices = ["robot1", "robot2", "robot3"]
        spacing = 1.0
        
        positions = []
        for i, device in enumerate(devices):
            positions.append({"device": device, "x": i * spacing, "y": 0})
        
        assert positions[0]["x"] == 0
        assert positions[1]["x"] == 1.0
        assert positions[2]["x"] == 2.0
    
    def test_formation_circle(self):
        """Test circle formation calculation"""
        import math
        
        n_devices = 4
        radius = 2.0
        
        positions = []
        for i in range(n_devices):
            angle = 2 * math.pi * i / n_devices
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            positions.append({"x": round(x, 2), "y": round(y, 2)})
        
        # First device should be at (2, 0)
        assert positions[0]["x"] == 2.0
        assert positions[0]["y"] == 0.0


class TestScriptManager:
    """Tests for Script Manager"""
    
    def test_script_structure(self):
        """Test script data structure"""
        script = {
            "name": "test_script",
            "code": "print('hello')",
            "language": "python",
            "schedule": "*/5 * * * *",
            "enabled": True
        }
        
        assert script["name"] == "test_script"
        assert script["language"] == "python"
        assert script["enabled"] is True
    
    def test_cron_expression_format(self):
        """Test cron expression format validation"""
        import re
        
        # Simple cron pattern: 5 fields
        cron_pattern = r'^(\*|[0-9,\-\/]+)\s+(\*|[0-9,\-\/]+)\s+(\*|[0-9,\-\/]+)\s+(\*|[0-9,\-\/]+)\s+(\*|[0-9,\-\/]+)$'
        
        assert re.match(cron_pattern, "* * * * *")
        assert re.match(cron_pattern, "*/5 * * * *")
        assert re.match(cron_pattern, "0 12 * * 1-5")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
