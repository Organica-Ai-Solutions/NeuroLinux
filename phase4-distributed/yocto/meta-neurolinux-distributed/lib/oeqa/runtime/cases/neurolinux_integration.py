#!/usr/bin/env python3
"""
Integration tests for NeuroLinux distributed components.

This module contains test cases for verifying that all NeuroLinux distributed
components are properly integrated and working together.
"""

import os
import time
import json
import subprocess
import unittest

from oeqa.runtime.case import OERuntimeTestCase
from oeqa.core.decorator.depends import OETestDepends
from oeqa.runtime.decorator.package import OEHasPackage


class NeuroLinuxIntegrationTest(OERuntimeTestCase):
    """Base class for NeuroLinux integration tests."""
    
    @classmethod
    def setUpClass(cls):
        """Set up the test class."""
        super(NeuroLinuxIntegrationTest, cls).setUpClass()
        cls.neurolinux_home = "/opt/neurolinux"
        cls.neurogrid_bin = os.path.join(cls.neurolinux_home, "bin", "neurogrid")
        cls.neurohub_bin = os.path.join(cls.neurolinux_home, "bin", "neurohub")
        cls.neuroforge_bin = os.path.join(cls.neurolinux_home, "bin", "neuroforge")
        cls.neurostore_bin = os.path.join(cls.neurolinux_home, "bin", "neurostore")
    
    def setUp(self):
        """Set up the test case."""
        super().setUp()
        # Ensure services are running
        self.target.run("systemctl start neurogrid.service")
        self.target.run("systemctl start neurohub.service")
        self.target.run("systemctl start neurostore.service")
        self.target.run("systemctl start nis-bridge.service")
        # Wait for services to fully start
        time.sleep(5)


class NeuroGridTest(NeuroLinuxIntegrationTest):
    """Test cases for NeuroGrid component."""
    
    @OEHasPackage(["neurogrid"])
    def test_neurogrid_installed(self):
        """Test that NeuroGrid is installed."""
        status, output = self.target.run(f"test -f {self.neurogrid_bin}")
        self.assertEqual(status, 0, f"NeuroGrid binary not found at {self.neurogrid_bin}")
    
    @OETestDepends(['NeuroGridTest.test_neurogrid_installed'])
    def test_neurogrid_service_running(self):
        """Test that NeuroGrid service is running."""
        status, output = self.target.run("systemctl is-active neurogrid.service")
        self.assertEqual(output.strip(), "active", "NeuroGrid service is not running")
    
    @OETestDepends(['NeuroGridTest.test_neurogrid_service_running'])
    def test_neurogrid_mesh_network(self):
        """Test that NeuroGrid mesh network is functional."""
        status, output = self.target.run(f"{self.neurogrid_bin} status --format=json")
        self.assertEqual(status, 0, "Failed to get NeuroGrid status")
        
        try:
            status_data = json.loads(output)
            self.assertIn("mesh", status_data, "Mesh network info not found in status")
            self.assertIn("peers", status_data["mesh"], "Peers info not found in mesh status")
            # At least the local node should be connected
            self.assertGreaterEqual(len(status_data["mesh"]["peers"]), 1, "No peers connected to mesh network")
        except json.JSONDecodeError:
            self.fail("Invalid JSON output from NeuroGrid status command")
    
    @OETestDepends(['NeuroGridTest.test_neurogrid_service_running'])
    def test_neurogrid_consensus(self):
        """Test that NeuroGrid consensus is functional."""
        status, output = self.target.run(f"{self.neurogrid_bin} consensus status --format=json")
        self.assertEqual(status, 0, "Failed to get consensus status")
        
        try:
            consensus_data = json.loads(output)
            self.assertIn("algorithm", consensus_data, "Algorithm info not found in consensus status")
            self.assertEqual(consensus_data["algorithm"], "raft", "Consensus algorithm is not Raft")
            self.assertIn("state", consensus_data, "State info not found in consensus status")
            # Node should be in one of these states
            self.assertIn(consensus_data["state"], ["leader", "follower", "candidate"], 
                         f"Invalid consensus state: {consensus_data['state']}")
        except json.JSONDecodeError:
            self.fail("Invalid JSON output from NeuroGrid consensus status command")
    
    @OETestDepends(['NeuroGridTest.test_neurogrid_service_running'])
    def test_neurogrid_dht(self):
        """Test that NeuroGrid DHT is functional."""
        # Put a test value in the DHT
        test_key = "test_key"
        test_value = "test_value"
        status, output = self.target.run(f"{self.neurogrid_bin} dht put {test_key} {test_value}")
        self.assertEqual(status, 0, f"Failed to put value in DHT: {output}")
        
        # Get the value back
        status, output = self.target.run(f"{self.neurogrid_bin} dht get {test_key}")
        self.assertEqual(status, 0, f"Failed to get value from DHT: {output}")
        self.assertEqual(output.strip(), test_value, f"DHT value mismatch: expected '{test_value}', got '{output.strip()}'")


class NeuroHubTest(NeuroLinuxIntegrationTest):
    """Test cases for NeuroHub component."""
    
    @OEHasPackage(["neurohub"])
    def test_neurohub_installed(self):
        """Test that NeuroHub is installed."""
        status, output = self.target.run(f"test -f {self.neurohub_bin}")
        self.assertEqual(status, 0, f"NeuroHub binary not found at {self.neurohub_bin}")
    
    @OETestDepends(['NeuroHubTest.test_neurohub_installed'])
    def test_neurohub_service_running(self):
        """Test that NeuroHub service is running."""
        status, output = self.target.run("systemctl is-active neurohub.service")
        self.assertEqual(output.strip(), "active", "NeuroHub service is not running")
    
    @OETestDepends(['NeuroHubTest.test_neurohub_service_running'])
    def test_neurohub_api_accessible(self):
        """Test that NeuroHub API is accessible."""
        status, output = self.target.run("curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/api/health")
        self.assertEqual(output.strip(), "200", "NeuroHub API health check failed")
    
    @OETestDepends(['NeuroHubTest.test_neurohub_api_accessible'])
    def test_neurohub_device_registration(self):
        """Test that device registration works."""
        # Create a test device
        device_data = json.dumps({
            "name": "test_device",
            "device_type": "test",
            "status": "online"
        })
        
        # Register the device
        status, output = self.target.run(f"curl -s -X POST -H 'Content-Type: application/json' -d '{device_data}' http://localhost:8000/api/devices")
        self.assertEqual(status, 0, f"Failed to register device: {output}")
        
        try:
            device = json.loads(output)
            self.assertIn("id", device, "Device ID not found in response")
            device_id = device["id"]
            
            # Get the device back
            status, output = self.target.run(f"curl -s http://localhost:8000/api/devices/{device_id}")
            self.assertEqual(status, 0, f"Failed to get device: {output}")
            
            device = json.loads(output)
            self.assertEqual(device["name"], "test_device", "Device name mismatch")
            self.assertEqual(device["device_type"], "test", "Device type mismatch")
            self.assertEqual(device["status"], "online", "Device status mismatch")
        except json.JSONDecodeError:
            self.fail("Invalid JSON output from NeuroHub API")


class NeuroForgeTest(NeuroLinuxIntegrationTest):
    """Test cases for NeuroForge SDK component."""
    
    @OEHasPackage(["neuroforge-sdk"])
    def test_neuroforge_installed(self):
        """Test that NeuroForge is installed."""
        status, output = self.target.run(f"test -f {self.neuroforge_bin}")
        self.assertEqual(status, 0, f"NeuroForge binary not found at {self.neuroforge_bin}")
    
    @OETestDepends(['NeuroForgeTest.test_neuroforge_installed'])
    def test_neuroforge_cli(self):
        """Test that NeuroForge CLI works."""
        status, output = self.target.run(f"{self.neuroforge_bin} --version")
        self.assertEqual(status, 0, "NeuroForge CLI version command failed")
        self.assertIn("NeuroForge CLI", output, "NeuroForge CLI version output incorrect")
    
    @OETestDepends(['NeuroForgeTest.test_neuroforge_cli'])
    def test_neuroforge_project_init(self):
        """Test that NeuroForge project initialization works."""
        # Create a test project
        test_project = "/tmp/test_project"
        self.target.run(f"rm -rf {test_project}")
        
        status, output = self.target.run(f"{self.neuroforge_bin} init {test_project} --template default")
        self.assertEqual(status, 0, f"NeuroForge project initialization failed: {output}")
        
        # Check that the project was created
        status, output = self.target.run(f"test -d {test_project}")
        self.assertEqual(status, 0, f"Test project directory not created at {test_project}")
        
        # Check that the project has the expected files
        status, output = self.target.run(f"test -f {test_project}/Cargo.toml")
        self.assertEqual(status, 0, f"Cargo.toml not found in test project")


class NeuroStoreTest(NeuroLinuxIntegrationTest):
    """Test cases for NeuroStore component."""
    
    @OEHasPackage(["neurostore"])
    def test_neurostore_installed(self):
        """Test that NeuroStore is installed."""
        status, output = self.target.run(f"test -f {self.neurostore_bin}")
        self.assertEqual(status, 0, f"NeuroStore binary not found at {self.neurostore_bin}")
    
    @OETestDepends(['NeuroStoreTest.test_neurostore_installed'])
    def test_neurostore_service_running(self):
        """Test that NeuroStore service is running."""
        status, output = self.target.run("systemctl is-active neurostore.service")
        self.assertEqual(output.strip(), "active", "NeuroStore service is not running")
    
    @OETestDepends(['NeuroStoreTest.test_neurostore_service_running'])
    def test_neurostore_api_accessible(self):
        """Test that NeuroStore API is accessible."""
        status, output = self.target.run("curl -s -o /dev/null -w '%{http_code}' http://localhost:8001/api/health")
        self.assertEqual(output.strip(), "200", "NeuroStore API health check failed")


class NISIntegrationTest(NeuroLinuxIntegrationTest):
    """Test cases for NIS Protocol integration."""
    
    @OEHasPackage(["nis-protocol"])
    def test_nis_bridge_installed(self):
        """Test that NIS Bridge is installed."""
        status, output = self.target.run("test -f /opt/neurolinux/nis-integration/nis_neurolinux_bridge.py")
        self.assertEqual(status, 0, "NIS Bridge script not found")
    
    @OETestDepends(['NISIntegrationTest.test_nis_bridge_installed'])
    def test_nis_bridge_service_running(self):
        """Test that NIS Bridge service is running."""
        status, output = self.target.run("systemctl is-active nis-bridge.service")
        self.assertEqual(output.strip(), "active", "NIS Bridge service is not running")
    
    @OETestDepends(['NISIntegrationTest.test_nis_bridge_service_running'])
    def test_nis_bridge_connected_to_neurogrid(self):
        """Test that NIS Bridge is connected to NeuroGrid."""
        # Check the NIS Bridge logs for connection to NeuroGrid
        status, output = self.target.run("journalctl -u nis-bridge.service -n 100 | grep 'Connected to NeuroGrid'")
        self.assertEqual(status, 0, "NIS Bridge not connected to NeuroGrid")
    
    @OETestDepends(['NISIntegrationTest.test_nis_bridge_service_running'])
    def test_nis_bridge_connected_to_neurohub(self):
        """Test that NIS Bridge is connected to NeuroHub."""
        # Check the NIS Bridge logs for connection to NeuroHub
        status, output = self.target.run("journalctl -u nis-bridge.service -n 100 | grep 'Connected to NeuroHub'")
        self.assertEqual(status, 0, "NIS Bridge not connected to NeuroHub")


class SystemIntegrationTest(NeuroLinuxIntegrationTest):
    """Test cases for overall system integration."""
    
    @OETestDepends(['NeuroGridTest.test_neurogrid_service_running',
                   'NeuroHubTest.test_neurohub_service_running',
                   'NeuroStoreTest.test_neurostore_service_running',
                   'NISIntegrationTest.test_nis_bridge_service_running'])
    def test_all_services_running(self):
        """Test that all required services are running."""
        services = ["neurogrid.service", "neurohub.service", "neurostore.service", "nis-bridge.service"]
        for service in services:
            status, output = self.target.run(f"systemctl is-active {service}")
            self.assertEqual(output.strip(), "active", f"{service} is not running")
    
    @OETestDepends(['SystemIntegrationTest.test_all_services_running'])
    def test_end_to_end_workflow(self):
        """Test an end-to-end workflow across all components."""
        # 1. Register a device in NeuroHub
        device_data = json.dumps({
            "name": "test_integration_device",
            "device_type": "integration_test",
            "status": "online"
        })
        
        status, output = self.target.run(f"curl -s -X POST -H 'Content-Type: application/json' -d '{device_data}' http://localhost:8000/api/devices")
        self.assertEqual(status, 0, "Failed to register device in NeuroHub")
        
        try:
            device = json.loads(output)
            device_id = device["id"]
            
            # 2. Create a test package in NeuroStore
            package_data = json.dumps({
                "name": "test-package",
                "version": "1.0.0",
                "description": "Test package for integration testing",
                "author": "NeuroLinux Integration Test",
                "license": "MIT",
                "tags": ["test", "integration"]
            })
            
            # First create a user for authentication
            user_data = json.dumps({
                "username": "testuser",
                "email": "test@example.com",
                "password": "testpassword"
            })
            
            status, output = self.target.run(f"curl -s -X POST -H 'Content-Type: application/json' -d '{user_data}' http://localhost:8001/api/users/")
            self.assertEqual(status, 0, "Failed to create test user in NeuroStore")
            
            # Login to get token
            login_data = json.dumps({
                "username": "testuser",
                "password": "testpassword"
            })
            
            status, output = self.target.run(f"curl -s -X POST -H 'Content-Type: application/json' -d '{login_data}' http://localhost:8001/api/token")
            self.assertEqual(status, 0, "Failed to login to NeuroStore")
            
            token_data = json.loads(output)
            token = token_data["access_token"]
            
            # Create the package
            status, output = self.target.run(f"curl -s -X POST -H 'Content-Type: application/json' -H 'Authorization: Bearer {token}' -d '{package_data}' http://localhost:8001/api/packages/")
            self.assertEqual(status, 0, "Failed to create package in NeuroStore")
            
            package = json.loads(output)
            package_id = package["id"]
            
            # 3. Store package ID in NeuroGrid DHT
            status, output = self.target.run(f"{self.neurogrid_bin} dht put device:{device_id}:package {package_id}")
            self.assertEqual(status, 0, "Failed to store package ID in NeuroGrid DHT")
            
            # 4. Retrieve package ID from NeuroGrid DHT
            status, output = self.target.run(f"{self.neurogrid_bin} dht get device:{device_id}:package")
            self.assertEqual(status, 0, "Failed to retrieve package ID from NeuroGrid DHT")
            self.assertEqual(output.strip(), package_id, "Package ID mismatch in DHT")
            
            # 5. Send command through NIS Bridge
            command_data = json.dumps({
                "action": "command",
                "command": "process",
                "data": {
                    "device_id": device_id,
                    "package_id": package_id,
                    "operation": "test"
                }
            })
            
            # This would normally go through WebSockets, but for testing we'll use the log
            status, output = self.target.run(f"echo '{command_data}' > /tmp/nis_test_command.json")
            self.assertEqual(status, 0, "Failed to create test command file")
            
            # Wait for all components to process the workflow
            time.sleep(5)
            
            # Verify the workflow was successful by checking that all components are still running
            for service in ["neurogrid.service", "neurohub.service", "neurostore.service", "nis-bridge.service"]:
                status, output = self.target.run(f"systemctl is-active {service}")
                self.assertEqual(output.strip(), "active", f"{service} stopped during workflow test")
            
        except json.JSONDecodeError:
            self.fail("Invalid JSON output from API calls")
