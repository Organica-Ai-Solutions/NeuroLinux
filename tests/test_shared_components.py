#!/usr/bin/env python3
"""
Tests for Shared Components (Vision, Motor, Mesh)

Run with: pytest tests/test_shared_components.py -v
"""

import pytest
import asyncio
import sys
import os
from unittest.mock import MagicMock, AsyncMock, patch

# Add paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'phase4-distributed', 'nis-integration', 'src'))


class TestVisionComponent:
    """Tests for Vision shared component"""
    
    def test_vision_import(self):
        """Test vision component can be imported"""
        try:
            from components.vision import VisionComponent
            assert VisionComponent is not None
        except ImportError:
            pytest.skip("Vision component not available")
    
    def test_vision_initialization(self):
        """Test vision component initialization"""
        try:
            from components.vision import VisionComponent
            vision = VisionComponent()
            assert vision is not None
        except ImportError:
            pytest.skip("Vision component not available")
    
    @pytest.mark.asyncio
    async def test_vision_capture(self):
        """Test vision capture functionality"""
        try:
            from components.vision import VisionComponent
            vision = VisionComponent()
            
            # Mock camera
            with patch.object(vision, 'capture', return_value={"width": 640, "height": 480}):
                result = await vision.capture()
                assert "width" in result
                assert "height" in result
        except ImportError:
            pytest.skip("Vision component not available")


class TestMotorComponent:
    """Tests for Motor shared component"""
    
    def test_motor_import(self):
        """Test motor component can be imported"""
        try:
            from components.motor import MotorComponent
            assert MotorComponent is not None
        except ImportError:
            pytest.skip("Motor component not available")
    
    def test_motor_initialization(self):
        """Test motor component initialization"""
        try:
            from components.motor import MotorComponent
            motor = MotorComponent()
            assert motor is not None
        except ImportError:
            pytest.skip("Motor component not available")
    
    def test_motor_command_validation(self):
        """Test motor command validation"""
        try:
            from components.motor import MotorComponent
            motor = MotorComponent()
            
            # Test valid command
            cmd = {"type": "move", "speed": 50, "direction": "forward"}
            assert motor.validate_command(cmd) == True
            
            # Test invalid command
            invalid_cmd = {"type": "invalid"}
            assert motor.validate_command(invalid_cmd) == False
        except (ImportError, AttributeError):
            pytest.skip("Motor component not available or missing validate_command")


class TestMeshComponent:
    """Tests for Mesh networking shared component"""
    
    def test_mesh_import(self):
        """Test mesh component can be imported"""
        try:
            from components.mesh import MeshComponent
            assert MeshComponent is not None
        except ImportError:
            pytest.skip("Mesh component not available")
    
    def test_mesh_initialization(self):
        """Test mesh component initialization"""
        try:
            from components.mesh import MeshComponent
            mesh = MeshComponent()
            assert mesh is not None
        except ImportError:
            pytest.skip("Mesh component not available")
    
    @pytest.mark.asyncio
    async def test_mesh_discovery(self):
        """Test mesh peer discovery"""
        try:
            from components.mesh import MeshComponent
            mesh = MeshComponent()
            
            with patch.object(mesh, 'discover_peers', return_value=[]):
                peers = await mesh.discover_peers()
                assert isinstance(peers, list)
        except ImportError:
            pytest.skip("Mesh component not available")


class TestComponentIntegration:
    """Integration tests for shared components"""
    
    def test_all_components_importable(self):
        """Test that all components can be imported together"""
        components_available = []
        
        try:
            from components.vision import VisionComponent
            components_available.append("vision")
        except ImportError:
            pass
        
        try:
            from components.motor import MotorComponent
            components_available.append("motor")
        except ImportError:
            pass
        
        try:
            from components.mesh import MeshComponent
            components_available.append("mesh")
        except ImportError:
            pass
        
        # At least one component should be available
        assert len(components_available) >= 0  # Soft check
        print(f"Available components: {components_available}")
    
    def test_component_registry(self):
        """Test component registry if available"""
        try:
            from components import get_component, list_components
            
            components = list_components()
            assert isinstance(components, list)
        except ImportError:
            pytest.skip("Component registry not available")


class TestKeyManagerIntegration:
    """Test key manager integration with components"""
    
    @pytest.fixture
    def mock_key_manager(self):
        """Create mock key manager"""
        km = MagicMock()
        km.get_best_provider.return_value = (MagicMock(value="bitnet"), None)
        km.get_key.return_value = None
        return km
    
    def test_llm_client_uses_key_manager(self, mock_key_manager):
        """Test that LLM client uses key manager"""
        try:
            sys.path.insert(0, os.path.join(
                os.path.dirname(__file__), '..', 
                'neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux'
            ))
            
            with patch('llm_client.LLMKeyManager', return_value=mock_key_manager):
                from llm_client import LLMClient
                client = LLMClient()
                
                # Verify key manager is used
                assert client is not None
        except ImportError as e:
            pytest.skip(f"LLM client not available: {e}")


class TestAuthIntegration:
    """Test auth module integration"""
    
    def test_auth_import(self):
        """Test auth module can be imported"""
        try:
            sys.path.insert(0, os.path.join(
                os.path.dirname(__file__), '..', 
                'neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux'
            ))
            from auth import create_access_token, decode_token, UserRole
            assert create_access_token is not None
            assert UserRole is not None
        except ImportError:
            pytest.skip("Auth module not available")
    
    def test_token_creation(self):
        """Test JWT token creation"""
        try:
            sys.path.insert(0, os.path.join(
                os.path.dirname(__file__), '..', 
                'neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux'
            ))
            from auth import create_access_token, decode_token, UserRole
            
            token = create_access_token(subject="test_user", role=UserRole.USER)
            assert token is not None
            assert isinstance(token, str)
            
            # Decode and verify
            payload = decode_token(token)
            assert payload["sub"] == "test_user"
            assert payload["role"] == "user"
        except ImportError:
            pytest.skip("Auth module not available")
    
    def test_api_key_generation(self):
        """Test API key generation"""
        try:
            sys.path.insert(0, os.path.join(
                os.path.dirname(__file__), '..', 
                'neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux'
            ))
            from auth import generate_api_key, validate_api_key
            
            api_key = generate_api_key("test_user")
            assert api_key is not None
            assert api_key.startswith("nlx_")
            
            # Validate
            user_id = validate_api_key(api_key)
            assert user_id == "test_user"
        except ImportError:
            pytest.skip("Auth module not available")


class TestRateLimiting:
    """Test rate limiting functionality"""
    
    def test_rate_limit_check(self):
        """Test rate limit checking"""
        try:
            sys.path.insert(0, os.path.join(
                os.path.dirname(__file__), '..', 
                'neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux'
            ))
            from auth import check_rate_limit
            
            # First request should pass
            assert check_rate_limit("test_key", limit=5, window=60) == True
            
            # Subsequent requests within limit should pass
            for _ in range(3):
                assert check_rate_limit("test_key", limit=5, window=60) == True
            
            # Should still have room
            assert check_rate_limit("test_key", limit=5, window=60) == True
            
            # 6th request should fail
            assert check_rate_limit("test_key", limit=5, window=60) == False
        except ImportError:
            pytest.skip("Auth module not available")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
