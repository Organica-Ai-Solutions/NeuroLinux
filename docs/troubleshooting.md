# NeuroLinux Troubleshooting Guide

This guide helps you diagnose and resolve common issues with the NeuroLinux system.

## Table of Contents

1. [General Troubleshooting](#general-troubleshooting)
2. [Phase 0: NIS Protocol Bridge Issues](#phase-0-nis-protocol-bridge-issues)
3. [Phase 2: NeuroKernel Issues](#phase-2-neurokernel-issues)
4. [Phase 3: System Layer Issues](#phase-3-system-layer-issues)
5. [Phase 4: Distributed Components Issues](#phase-4-distributed-components-issues)
6. [Hardware-Related Issues](#hardware-related-issues)
7. [Network-Related Issues](#network-related-issues)
8. [Security-Related Issues](#security-related-issues)

## General Troubleshooting

### Checking System Status

Use the following command to check the overall system status:

```bash
neuroctl system status
```

### Viewing Logs

View system logs:

```bash
journalctl -u neurokernel
journalctl -u neuronet
journalctl -u first-contact
```

### Checking Resource Usage

Monitor resource usage:

```bash
neuroctl system resources
```

### Common Error Codes

| Error Code | Description | Solution |
|------------|-------------|----------|
| E001 | Configuration error | Check configuration files in /etc/neurolinux/ |
| E002 | Permission denied | Ensure proper permissions on files and directories |
| E003 | Service unavailable | Check if the service is running and restart if needed |
| E004 | Network error | Check network connectivity and firewall settings |
| E005 | Resource exhaustion | Free up system resources or increase limits |

## Phase 0: NIS Protocol Bridge Issues

### Bridge Not Starting

**Symptoms:**
- "ZeroMQ not available" error message
- Bridge process exits immediately

**Solutions:**
1. Ensure PyZMQ is installed: `pip install pyzmq`
2. Check Python version (3.8+ required): `python3 --version`
3. Verify permissions on the bridge script: `chmod +x nis_bridge_enhanced.py`

### Service Orchestration Failures

**Symptoms:**
- Services show ERROR status
- Repeated restart attempts

**Solutions:**
1. Check service configuration
2. Increase restart backoff time
3. Check for resource constraints

### Communication Errors

**Symptoms:**
- "Failed to publish" messages in logs
- Subscribers not receiving messages

**Solutions:**
1. Verify ZeroMQ ports are not blocked by firewall
2. Check if publisher and subscriber are using the same topic string
3. Ensure network interfaces are properly configured

## Phase 2: NeuroKernel Issues

### Kernel Not Starting

**Symptoms:**
- "Error initializing NeuroKernel" message
- Process exits with non-zero status

**Solutions:**
1. Check kernel configuration file
2. Ensure all dependencies are installed
3. Verify permissions on the kernel binary

### Agent Start Failures

**Symptoms:**
- "Failed to start agent" messages
- Agents show ERROR status

**Solutions:**
1. Check agent configuration
2. Verify agent executable exists and is executable
3. Check resource limits

### Hardware Access Issues

**Symptoms:**
- "Failed to initialize HAL" message
- "Device not found" errors

**Solutions:**
1. Check hardware connections
2. Verify driver installation
3. Run with elevated privileges if needed
4. Check device permissions

### IPC Issues

**Symptoms:**
- "Failed to initialize ZeroMQ" message
- "Shared memory allocation failed" error

**Solutions:**
1. Check if ZeroMQ is installed
2. Verify shared memory limits (`sysctl -a | grep shm`)
3. Check for conflicting ZeroMQ instances

## Phase 3: System Layer Issues

### First Contact Protocol Failures

**Symptoms:**
- "Boot verification failed" message
- Security initialization errors

**Solutions:**
1. Check key files in /etc/neurolinux/security/
2. Regenerate keys: `first-contact keygen --output /etc/neurolinux/security/keys`
3. Verify file permissions

### neuroctl Command Failures

**Symptoms:**
- "Failed to connect to NeuroKernel" message
- Command timeouts

**Solutions:**
1. Check if NeuroKernel is running
2. Verify socket permissions
3. Check for network issues if using remote connection

### Service Management Issues

**Symptoms:**
- Services not starting automatically
- Services crashing repeatedly

**Solutions:**
1. Check systemd service files
2. Verify dependencies in service files
3. Check journal logs: `journalctl -u neurokernel`

## Phase 4: Distributed Components Issues

### Docker Container Issues

**Symptoms:**
- Containers not starting
- Containers exiting unexpectedly

**Solutions:**
1. Check Docker logs: `docker logs <container_name>`
2. Verify Docker Compose file
3. Check for resource constraints
4. Ensure required volumes exist

### NeuroGrid Communication Issues

**Symptoms:**
- Nodes not connecting
- DHT operations failing

**Solutions:**
1. Check network connectivity between nodes
2. Verify firewall rules allow P2P communication
3. Check node configuration

### NeuroHub API Issues

**Symptoms:**
- API endpoints returning errors
- Frontend not loading

**Solutions:**
1. Check if API server is running
2. Verify database connection
3. Check API logs
4. Test endpoints directly with curl

### NeuroStore Package Issues

**Symptoms:**
- Package uploads failing
- Security scans not completing

**Solutions:**
1. Check storage permissions
2. Verify database connection
3. Check for disk space issues
4. Ensure security scanner dependencies are installed

## Hardware-Related Issues

### Raspberry Pi Issues

**Symptoms:**
- GPIO errors
- Camera not detected

**Solutions:**
1. Check if wiringPi is installed
2. Enable camera in raspi-config
3. Check hardware connections
4. Verify permissions on /dev/gpiomem and /dev/vchiq

### Arduino Issues

**Symptoms:**
- Serial port not found
- Communication errors

**Solutions:**
1. Check if user has access to serial ports
2. Verify correct port name (/dev/ttyACM0 or /dev/ttyUSB0)
3. Check if Arduino has correct firmware
4. Try different USB cable

### Sensor Issues

**Symptoms:**
- Sensor readings showing errors
- Sensors not detected

**Solutions:**
1. Check physical connections
2. Verify I2C/SPI bus is enabled
3. Check sensor power supply
4. Test sensor with simple diagnostic tool

## Network-Related Issues

### Connectivity Issues

**Symptoms:**
- Components can't communicate
- "Connection refused" errors

**Solutions:**
1. Check if required ports are open
2. Verify network interfaces are up
3. Check DNS resolution
4. Test connectivity with ping and telnet

### P2P Network Issues

**Symptoms:**
- Peers not discovering each other
- DHT operations timing out

**Solutions:**
1. Check if UDP ports are open for discovery
2. Verify NAT traversal configuration
3. Try with explicit peer addresses
4. Check for network segmentation

### WebSocket Issues

**Symptoms:**
- WebSocket connections failing
- Real-time updates not working

**Solutions:**
1. Check if WebSocket port is open
2. Verify proxy configuration if using one
3. Check browser console for errors
4. Test with a WebSocket client tool

## Security-Related Issues

### Authentication Failures

**Symptoms:**
- "Authentication failed" messages
- Access denied errors

**Solutions:**
1. Check key files and permissions
2. Verify token expiration
3. Check clock synchronization
4. Regenerate authentication credentials

### Encryption Issues

**Symptoms:**
- "Decryption failed" errors
- Secure connections failing

**Solutions:**
1. Check if keys match between components
2. Verify TLS certificate validity
3. Check for supported cipher suites
4. Update cryptographic libraries

### Permission Issues

**Symptoms:**
- "Permission denied" errors
- Operations failing silently

**Solutions:**
1. Check file and directory permissions
2. Verify user and group assignments
3. Check SELinux/AppArmor policies
4. Run with appropriate privileges
