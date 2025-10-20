#!/usr/bin/env python3
"""
Integration tests for NeuroLinux NIS Bridge
"""

import asyncio
import pytest
from nis_bridge_enhanced import (
    EnhancedNISBridge,
    ServiceOrchestrator,
    ServiceStatus,
    ServiceMetrics
)


class TestServiceOrchestrator:
    """Test suite for service orchestrator"""
    
    @pytest.mark.asyncio
    async def test_start_service(self):
        """Test starting a service"""
        orchestrator = ServiceOrchestrator()
        result = await orchestrator.start_service("test_service")
        
        assert result is True
        assert "test_service" in orchestrator.services
        assert orchestrator.services["test_service"].status == ServiceStatus.RUNNING
    
    @pytest.mark.asyncio
    async def test_stop_service(self):
        """Test stopping a service"""
        orchestrator = ServiceOrchestrator()
        await orchestrator.start_service("test_service")
        result = await orchestrator.stop_service("test_service")
        
        assert result is True
        assert orchestrator.services["test_service"].status == ServiceStatus.STOPPED
    
    @pytest.mark.asyncio
    async def test_restart_service(self):
        """Test restarting a service"""
        orchestrator = ServiceOrchestrator()
        await orchestrator.start_service("test_service")
        result = await orchestrator.restart_service("test_service")
        
        assert result is True
        assert orchestrator.services["test_service"].status == ServiceStatus.RUNNING
        assert orchestrator.services["test_service"].restart_count == 1
    
    @pytest.mark.asyncio
    async def test_health_check(self):
        """Test health check"""
        orchestrator = ServiceOrchestrator()
        await orchestrator.start_service("test_service")
        result = await orchestrator.health_check("test_service")
        
        assert result is True
        assert orchestrator.services["test_service"].health_check_passed is True
    
    def test_get_metrics(self):
        """Test metrics collection"""
        orchestrator = ServiceOrchestrator()
        metrics = orchestrator.get_metrics()
        
        assert isinstance(metrics, ServiceMetrics)
        assert metrics.total_services == 0
        assert metrics.running_services == 0


class TestEnhancedNISBridge:
    """Test suite for enhanced NIS bridge"""
    
    @pytest.mark.asyncio
    async def test_bridge_initialization(self):
        """Test bridge initialization"""
        bridge = EnhancedNISBridge(use_zeromq=False)
        await bridge.initialize()
        
        assert bridge.initialized is True
        
        await bridge.shutdown()
    
    @pytest.mark.asyncio
    async def test_start_all_services(self):
        """Test starting multiple services"""
        bridge = EnhancedNISBridge(use_zeromq=False)
        await bridge.initialize()
        
        services = ["vision", "memory", "reasoning"]
        await bridge.start_all_services(services)
        
        for service_name in services:
            service = bridge.orchestrator.get_service_status(service_name)
            assert service is not None
            assert service.status == ServiceStatus.RUNNING
        
        await bridge.shutdown()
    
    @pytest.mark.asyncio
    async def test_publish_event(self):
        """Test event publishing"""
        bridge = EnhancedNISBridge(use_zeromq=False)
        await bridge.initialize()
        
        # Should not raise exception
        await bridge.publish_event("test/topic", {"data": "test"})
        
        await bridge.shutdown()


def run_tests():
    """Run all tests"""
    print("=" * 70)
    print("Running NeuroLinux Bridge Integration Tests")
    print("=" * 70)
    
    # Run pytest
    pytest.main([__file__, "-v", "--tb=short"])


if __name__ == "__main__":
    run_tests()
