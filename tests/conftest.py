"""
NeuroLinux Test Configuration
Pytest fixtures and configuration for all tests
"""

import sys
import os
import pytest

# Add paths for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'neurolinux-os', 'buildroot', 'board', 'neurolinux', 'overlay', 'opt', 'neurolinux'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'phase4-distributed', 'nis-integration'))

@pytest.fixture
def mock_core_url():
    """Mock core API URL"""
    return "http://localhost:8080"

@pytest.fixture
def mock_nis_url():
    """Mock NIS Protocol URL"""
    return "http://localhost:8000"

@pytest.fixture
def sample_imu_data():
    """Sample IMU sensor data"""
    return {
        "accel": {"x": 0.01, "y": -0.02, "z": 9.81},
        "gyro": {"x": 0.1, "y": -0.1, "z": 0.0},
        "temperature": 32.5,
        "source": "simulated"
    }

@pytest.fixture
def sample_gps_data():
    """Sample GPS data"""
    return {
        "latitude": 37.7749,
        "longitude": -122.4194,
        "altitude": 15.2,
        "speed": 0,
        "satellites": 8,
        "fix": True,
        "source": "simulated"
    }

@pytest.fixture
def sample_motor_command():
    """Sample motor command"""
    return {"left": 100, "right": 100}

@pytest.fixture
def sample_arm_command():
    """Sample arm command"""
    return {"joint": "shoulder", "angle": 90}
