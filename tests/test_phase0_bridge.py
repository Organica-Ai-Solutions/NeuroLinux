"""
Comprehensive Test Suite for Phase 0 - NIS Bridge API
Tests all functionality including real process management
"""

import asyncio
import pytest
import sys
from pathlib import Path

# Add phase0 to path
sys.path.insert(0, str(Path(__file__).parent.parent / "phase0-foundation"))

from nis_bridge_api import NISBridgeAPI, ServiceStatus


@pytest.mark.asyncio
async def test_bridge_initialization():
    """Test bridge initialization"""
    bridge = NISBridgeAPI()
    await bridge.initialize()
    
    assert bridge.initialized == True
    assert len(bridge.ipc_channels) == 5  # 5 cognitive services
    print("✓ Bridge initialization test passed")


@pytest.mark.asyncio
async def test_service_lifecycle():
    """Test complete service lifecycle"""
    bridge = NISBridgeAPI()
    await bridge.initialize()
    
    # Start service
    result = await bridge.start_service("vision")
    assert result == True
    assert "vision" in bridge.services
    assert bridge.services["vision"].status == ServiceStatus.RUNNING
    assert bridge.services["vision"].pid is not None
    print(f"✓ Service started with PID: {bridge.services['vision'].pid}")
    
    # Check status
    status = bridge.get_service_status("vision")
    assert status is not None
    assert status.status == ServiceStatus.RUNNING
    print("✓ Service status check passed")
    
    # Stop service
    result = await bridge.stop_service("vision")
    assert result == True
    assert bridge.services["vision"].status == ServiceStatus.STOPPED
    assert bridge.services["vision"].pid is None
    print("✓ Service stopped successfully")
    
    await bridge.shutdown()


@pytest.mark.asyncio
async def test_multiple_services():
    """Test managing multiple services"""
    bridge = NISBridgeAPI()
    await bridge.initialize()
    
    services = ["vision", "memory", "reasoning"]
    
    # Start all services
    for service in services:
        result = await bridge.start_service(service)
        assert result == True
    
    # Verify all running
    all_services = bridge.list_services()
    assert len(all_services) == 3
    
    for service in services:
        assert all_services[service].status == ServiceStatus.RUNNING
    
    print(f"✓ Successfully started {len(services)} services")
    
    # Stop all services
    for service in services:
        await bridge.stop_service(service)
    
    await bridge.shutdown()


@pytest.mark.asyncio
async def test_request_forwarding():
    """Test request forwarding to services"""
    bridge = NISBridgeAPI()
    await bridge.initialize()
    
    await bridge.start_service("vision")
    
    # Forward request
    response = await bridge.forward_request(
        service="vision",
        method="process_image",
        params={"image_path": "/test/image.jpg"}
    )
    
    assert response is not None
    assert "status" in response
    print(f"✓ Request forwarding test passed: {response}")
    
    await bridge.stop_service("vision")
    await bridge.shutdown()


@pytest.mark.asyncio
async def test_ipc_channels():
    """Test IPC channel creation and messaging"""
    bridge = NISBridgeAPI()
    await bridge.initialize()
    
    # Verify IPC channels exist
    assert "vision" in bridge.ipc_channels
    assert "memory" in bridge.ipc_channels
    
    # Test sending message
    test_message = {"type": "test", "data": "hello"}
    await bridge.ipc_channels["vision"].put(test_message)
    
    # Retrieve message
    received = await bridge.ipc_channels["vision"].get()
    assert received == test_message
    print("✓ IPC channel messaging test passed")
    
    await bridge.shutdown()


@pytest.mark.asyncio
async def test_monitoring():
    """Test service monitoring"""
    bridge = NISBridgeAPI()
    await bridge.initialize()
    
    await bridge.start_service("vision")
    
    # Wait for monitoring to update
    await asyncio.sleep(6)
    
    # Check resource usage was tracked
    service = bridge.get_service_status("vision")
    assert service.resource_usage is not None
    assert "status" in service.resource_usage
    print(f"✓ Monitoring test passed: {service.resource_usage}")
    
    await bridge.stop_service("vision")
    await bridge.shutdown()


def run_all_tests():
    """Run all tests"""
    print("=" * 70)
    print("PHASE 0 - NIS BRIDGE API TEST SUITE")
    print("=" * 70)
    print()
    
    asyncio.run(test_bridge_initialization())
    asyncio.run(test_service_lifecycle())
    asyncio.run(test_multiple_services())
    asyncio.run(test_request_forwarding())
    asyncio.run(test_ipc_channels())
    asyncio.run(test_monitoring())
    
    print()
    print("=" * 70)
    print("✓ ALL TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    run_all_tests()
