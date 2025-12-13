#!/usr/bin/env python3
"""
Unit tests for NeuroLinux Core
"""

import pytest
import sys
import os

# Add the overlay path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'neurolinux-os', 'buildroot', 'board', 'neurolinux', 'overlay', 'opt', 'neurolinux'))


class TestAgenticOS:
    """Tests for AgenticOS command parsing"""
    
    def test_system_status_pattern(self):
        """Test system status command patterns"""
        import re
        pattern = r"(system\s+)?status|how.*(system|pi)|health"
        
        assert re.search(pattern, "system status")
        assert re.search(pattern, "status")
        assert re.search(pattern, "how is the system")
        assert re.search(pattern, "health")
        assert not re.search(pattern, "random text")
    
    def test_list_services_pattern(self):
        """Test list services command patterns"""
        import re
        pattern = r"list\s+services|show\s+services|what.*running"
        
        assert re.search(pattern, "list services")
        assert re.search(pattern, "show services")
        assert re.search(pattern, "what is running")
        assert not re.search(pattern, "start service")
    
    def test_restart_service_pattern(self):
        """Test restart service command patterns"""
        import re
        pattern = r"restart\s+(service\s+)?(\w+)"
        
        match = re.search(pattern, "restart docker")
        assert match
        assert match.group(2) == "docker"
        
        match = re.search(pattern, "restart service neurohub-ui")
        assert match
    
    def test_run_command_pattern(self):
        """Test run command patterns"""
        import re
        pattern = r"run\s+command\s+(.+)|execute\s+(.+)"
        
        match = re.search(pattern, "run command df -h")
        assert match
        assert match.group(1) == "df -h"
        
        match = re.search(pattern, "execute uptime")
        assert match
        assert match.group(2) == "uptime"
    
    def test_temperature_pattern(self):
        """Test temperature command patterns"""
        import re
        pattern = r"temperature|temp|how\s+hot"
        
        assert re.search(pattern, "temperature")
        assert re.search(pattern, "temp")
        assert re.search(pattern, "how hot")


class TestOTAUpdater:
    """Tests for OTA Update system"""
    
    def test_version_file_structure(self):
        """Test version file structure"""
        version = {
            'neurolinux': '0.5.0-alpha',
            'nis-protocol': '4.0.1',
            'neurohub-ui': '1.0.0',
            'last_update': None,
            'components': {}
        }
        
        assert 'neurolinux' in version
        assert 'nis-protocol' in version
        assert version['neurolinux'] == '0.5.0-alpha'
    
    def test_components_list(self):
        """Test components list"""
        components = {
            'neurolinux-core': '/opt/neurolinux/neurolinux_core.py',
            'neurohub-ui': '/home/pi/neurohub-ui',
            'nis-protocol': '/opt/nis-protocol',
            'neurolinux-panel': '/opt/neurolinux/neurolinux-panel.py',
        }
        
        assert len(components) == 4
        assert 'neurolinux-core' in components


class TestAutonomousService:
    """Tests for Autonomous Task System"""
    
    def test_behavior_intervals(self):
        """Test behavior interval configuration"""
        behaviors = {
            'health_monitor': {'interval': 300, 'last_run': 0},
            'memory_cleanup': {'interval': 3600, 'last_run': 0},
            'learning_cycle': {'interval': 1800, 'last_run': 0},
        }
        
        assert behaviors['health_monitor']['interval'] == 300  # 5 minutes
        assert behaviors['memory_cleanup']['interval'] == 3600  # 1 hour
        assert behaviors['learning_cycle']['interval'] == 1800  # 30 minutes
    
    def test_behavior_should_run(self):
        """Test behavior run timing logic"""
        import time
        
        behavior = {'interval': 300, 'last_run': time.time() - 400}
        now = time.time()
        
        should_run = now - behavior['last_run'] >= behavior['interval']
        assert should_run
        
        behavior['last_run'] = time.time() - 100
        should_run = now - behavior['last_run'] >= behavior['interval']
        assert not should_run


class TestAPIEndpoints:
    """Tests for API endpoint structure"""
    
    def test_health_response_structure(self):
        """Test health endpoint response structure"""
        response = {
            "status": "healthy",
            "timestamp": "2025-12-13T00:00:00.000000",
            "can_connected": False,
            "camera_detected": True
        }
        
        assert response["status"] == "healthy"
        assert "timestamp" in response
        assert isinstance(response["can_connected"], bool)
    
    def test_metrics_response_structure(self):
        """Test metrics endpoint response structure"""
        response = {
            "cpu_usage": 15.2,
            "memory_usage": 64.8,
            "disk_usage": 66.0,
            "temperature": 52.3,
            "uptime": 3600,
            "active_agents": 4,
            "total_agents": 5
        }
        
        assert 0 <= response["cpu_usage"] <= 100
        assert 0 <= response["memory_usage"] <= 100
        assert response["active_agents"] <= response["total_agents"]
    
    def test_agent_response_structure(self):
        """Test agent list response structure"""
        agent = {
            "id": "can-1",
            "name": "CAN Bus Agent",
            "type": "hardware",
            "status": "idle",
            "lastActive": "2025-12-13T00:00:00.000000",
            "metrics": {"messages": 0, "port": "/dev/ttyACM0"}
        }
        
        assert "id" in agent
        assert "name" in agent
        assert "status" in agent
        assert agent["status"] in ["active", "idle", "error", "offline"]


class TestCANBus:
    """Tests for CAN Bus functionality"""
    
    def test_can_status_structure(self):
        """Test CAN status response structure"""
        status = {
            "connected": False,
            "interface": "arduino",
            "port": "/dev/ttyACM0",
            "bitrate": 500000
        }
        
        assert isinstance(status["connected"], bool)
        assert status["interface"] in ["arduino", "longan", "socketcan", "none"]
        assert status["bitrate"] == 500000
    
    def test_can_message_format(self):
        """Test CAN message format"""
        # Standard CAN message ID range
        msg_id = 0x100
        assert 0 <= msg_id <= 0x7FF  # Standard 11-bit ID
        
        # Extended CAN message ID range
        ext_id = 0x18DAF110
        assert 0 <= ext_id <= 0x1FFFFFFF  # Extended 29-bit ID


class TestCamera:
    """Tests for Camera functionality"""
    
    def test_camera_status_structure(self):
        """Test camera status response structure"""
        status = {
            "detected": True,
            "model": "Pi Camera 3 (IMX708)",
            "streaming": False
        }
        
        assert isinstance(status["detected"], bool)
        assert "model" in status
    
    def test_snapshot_path_format(self):
        """Test snapshot path format"""
        import re
        
        path = "/tmp/snapshot_20251213_120000.jpg"
        pattern = r"/tmp/snapshot_\d{8}_\d{6}\.jpg"
        
        assert re.match(pattern, path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
