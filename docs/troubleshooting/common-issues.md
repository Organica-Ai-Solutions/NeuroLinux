# Common Issues and Solutions

This guide addresses common issues you might encounter when using NeuroLinux and provides step-by-step solutions.

## Table of Contents

- [Installation Issues](#installation-issues)
- [Docker Deployment Issues](#docker-deployment-issues)
- [NeuroKernel Issues](#neurokernel-issues)
- [NeuroGrid Issues](#neurogrid-issues)
- [NeuroHub Issues](#neurohub-issues)
- [NeuroStore Issues](#neurostore-issues)
- [NIS Protocol Issues](#nis-protocol-issues)
- [Performance Issues](#performance-issues)
- [Security Issues](#security-issues)

## Installation Issues

### Yocto Build Fails

**Issue**: The Yocto build process fails with errors.

**Possible Causes**:
- Insufficient system resources
- Missing dependencies
- Network connectivity issues
- Incompatible versions

**Solutions**:

1. **Check system resources**:
   ```bash
   # Check available disk space
   df -h
   
   # Check available memory
   free -h
   ```
   Ensure you have at least 100GB of free disk space and 16GB of RAM.

2. **Install required dependencies**:
   ```bash
   # For Ubuntu/Debian
   sudo apt-get update
   sudo apt-get install -y gawk wget git-core diffstat unzip texinfo gcc-multilib \
     build-essential chrpath socat cpio python3 python3-pip python3-pexpect \
     xz-utils debianutils iputils-ping python3-git python3-jinja2 libegl1-mesa \
     libsdl1.2-dev pylint3 xterm
   ```

3. **Check network connectivity**:
   ```bash
   # Test connectivity to key servers
   ping -c 3 github.com
   ping -c 3 downloads.yoctoproject.org
   ```

4. **Clean and rebuild**:
   ```bash
   # Clean the build directory
   cd build
   bitbake -c cleanall neurolinux-image
   
   # Rebuild
   bitbake neurolinux-image
   ```

### Docker Deployment Fails

**Issue**: Docker deployment fails to start or crashes.

**Possible Causes**:
- Docker not installed or running
- Insufficient permissions
- Port conflicts
- Missing environment variables

**Solutions**:

1. **Check Docker installation**:
   ```bash
   # Verify Docker is installed
   docker --version
   
   # Verify Docker is running
   systemctl status docker
   ```

2. **Check permissions**:
   ```bash
   # Add your user to the docker group
   sudo usermod -aG docker $USER
   
   # Apply changes (log out and back in, or run)
   newgrp docker
   ```

3. **Check for port conflicts**:
   ```bash
   # Check if ports are already in use
   sudo netstat -tulpn | grep -E '8000|8001|8002|80|5432|6379'
   ```
   If ports are in use, either stop the conflicting services or modify the port mappings in `docker-compose.yml`.

4. **Verify environment variables**:
   ```bash
   # Create .env file from template
   cp .env-docker-example .env
   
   # Edit .env file
   nano .env
   ```

## NeuroKernel Issues

### Agent Fails to Start

**Issue**: An agent fails to start or crashes immediately.

**Possible Causes**:
- Missing dependencies
- Configuration errors
- Resource constraints
- Permission issues

**Solutions**:

1. **Check agent logs**:
   ```bash
   neuroctl agent logs <agent-name>
   ```

2. **Verify configuration**:
   ```bash
   # Check agent configuration
   cat /etc/neurolinux/agents/<agent-name>.yaml
   
   # Validate configuration
   neuroctl config validate /etc/neurolinux/agents/<agent-name>.yaml
   ```

3. **Check resource limits**:
   ```bash
   # Check system resources
   neuroctl system resources
   
   # Increase agent resource limits in configuration
   nano /etc/neurolinux/agents/<agent-name>.yaml
   ```

4. **Check permissions**:
   ```bash
   # Verify file permissions
   ls -la /opt/neurolinux/bin/<agent-binary>
   
   # Fix permissions if needed
   chmod +x /opt/neurolinux/bin/<agent-binary>
   ```

### IPC Communication Fails

**Issue**: Agents cannot communicate with each other.

**Possible Causes**:
- IPC configuration errors
- Network issues
- Firewall blocking communication
- Mismatched topics/endpoints

**Solutions**:

1. **Check IPC configuration**:
   ```bash
   # Verify NeuroKernel IPC settings
   cat /etc/neurolinux/neurokernel.toml
   
   # Check agent IPC settings
   cat /etc/neurolinux/agents/<agent-name>.yaml
   ```

2. **Verify ZeroMQ ports are open**:
   ```bash
   # Check if ports are listening
   netstat -tulpn | grep -E '5555|5556'
   ```

3. **Test IPC manually**:
   ```bash
   # Install ZeroMQ tools
   pip install pyzmq
   
   # Run a simple subscriber
   python -c "import zmq; ctx = zmq.Context(); sock = ctx.socket(zmq.SUB); sock.connect('tcp://localhost:5555'); sock.setsockopt_string(zmq.SUBSCRIBE, ''); print('Listening...'); while True: print(sock.recv())"
   ```

## NeuroGrid Issues

### Mesh Network Connection Fails

**Issue**: Nodes cannot connect to the mesh network.

**Possible Causes**:
- Network connectivity issues
- Firewall blocking P2P ports
- Incorrect bootstrap peer configuration
- NAT traversal problems

**Solutions**:

1. **Check network connectivity**:
   ```bash
   # Verify connectivity to bootstrap peers
   ping -c 3 <bootstrap-peer-ip>
   ```

2. **Check firewall settings**:
   ```bash
   # Verify port 4001 is open
   sudo ufw status | grep 4001
   
   # Open port if needed
   sudo ufw allow 4001/tcp
   sudo ufw allow 4001/udp
   ```

3. **Verify configuration**:
   ```bash
   # Check NeuroGrid configuration
   cat /etc/neurolinux/neurogrid.toml
   
   # Ensure bootstrap peers are correct
   grep -A 5 "bootstrap_peers" /etc/neurolinux/neurogrid.toml
   ```

4. **Enable verbose logging**:
   ```bash
   # Set log level to debug
   sed -i 's/log_level = "info"/log_level = "debug"/' /etc/neurolinux/neurogrid.toml
   
   # Restart NeuroGrid
   systemctl restart neurogrid
   
   # Check logs
   journalctl -u neurogrid -f
   ```

### DHT Operations Fail

**Issue**: Cannot store or retrieve data from the DHT.

**Possible Causes**:
- Mesh network issues
- Insufficient peers
- DHT configuration errors
- Data size limits

**Solutions**:

1. **Check mesh network status**:
   ```bash
   # Verify mesh network is working
   neurogrid status
   ```

2. **Verify peer count**:
   ```bash
   # Check number of connected peers
   neurogrid peers list | wc -l
   ```
   DHT operations require at least 3 peers for reliable operation.

3. **Check DHT configuration**:
   ```bash
   # Verify DHT settings
   grep -A 10 "\[dht\]" /etc/neurolinux/neurogrid.toml
   ```

4. **Test basic DHT operations**:
   ```bash
   # Try storing a simple value
   neurogrid dht put test_key test_value
   
   # Try retrieving the value
   neurogrid dht get test_key
   ```

## NeuroHub Issues

### API Connection Fails

**Issue**: Cannot connect to the NeuroHub API.

**Possible Causes**:
- Service not running
- Network connectivity issues
- Authentication problems
- Port conflicts

**Solutions**:

1. **Check service status**:
   ```bash
   # Verify NeuroHub is running
   systemctl status neurohub
   
   # If using Docker
   docker-compose ps neurohub-backend
   ```

2. **Test API connectivity**:
   ```bash
   # Try accessing the health endpoint
   curl http://localhost:8000/api/health
   ```

3. **Check authentication**:
   ```bash
   # Verify API key
   grep -A 2 "API_SECRET_KEY" /etc/neurolinux/neurohub.env
   
   # Try logging in
   curl -X POST http://localhost:8000/api/auth/login \
     -H "Content-Type: application/json" \
     -d '{"username":"admin","password":"password"}'
   ```

4. **Check logs**:
   ```bash
   # View NeuroHub logs
   journalctl -u neurohub -f
   
   # If using Docker
   docker-compose logs -f neurohub-backend
   ```

### Dashboard Not Loading

**Issue**: NeuroHub dashboard fails to load or displays errors.

**Possible Causes**:
- Frontend server not running
- Backend API issues
- CORS configuration
- JavaScript errors

**Solutions**:

1. **Check frontend service**:
   ```bash
   # Verify frontend is running
   systemctl status neurohub-frontend
   
   # If using Docker
   docker-compose ps neurohub-frontend
   ```

2. **Test frontend server**:
   ```bash
   # Try accessing the frontend
   curl -I http://localhost
   ```

3. **Check browser console**:
   Open your browser's developer tools (F12) and check the console for errors.

4. **Verify CORS settings**:
   ```bash
   # Check CORS configuration
   grep -A 5 "cors" /etc/neurolinux/neurohub.env
   ```

5. **Restart services**:
   ```bash
   # Restart both frontend and backend
   systemctl restart neurohub-frontend neurohub-backend
   
   # If using Docker
   docker-compose restart neurohub-frontend neurohub-backend
   ```

## NeuroStore Issues

### Package Upload Fails

**Issue**: Cannot upload packages to NeuroStore.

**Possible Causes**:
- File size limits
- Authentication issues
- Storage permissions
- Invalid package format

**Solutions**:

1. **Check file size**:
   ```bash
   # Check package size
   ls -lh package.tar.gz
   
   # Verify size limit in configuration
   grep "MAX_PACKAGE_SIZE_MB" /etc/neurolinux/neurostore.env
   ```

2. **Verify authentication**:
   ```bash
   # Check if token is valid
   curl -I -H "Authorization: Bearer YOUR_TOKEN" http://localhost:8002/api/packages/
   ```

3. **Check storage permissions**:
   ```bash
   # Verify storage directory permissions
   ls -la /var/lib/neurostore/packages
   
   # Fix permissions if needed
   sudo chown -R neurostore:neurostore /var/lib/neurostore/packages
   sudo chmod -R 755 /var/lib/neurostore/packages
   ```

4. **Validate package format**:
   ```bash
   # Check package structure
   tar -tvf package.tar.gz
   
   # Verify manifest.json exists
   tar -xOf package.tar.gz manifest.json
   ```

### Security Scanning Fails

**Issue**: Package security scanning fails or times out.

**Possible Causes**:
- Large package size
- Scanner configuration issues
- Missing dependencies
- Resource constraints

**Solutions**:

1. **Check scanner logs**:
   ```bash
   # View security scanner logs
   journalctl -u neurostore-security -f
   
   # If using Docker
   docker-compose logs -f neurostore-api
   ```

2. **Verify scanner configuration**:
   ```bash
   # Check scanner settings
   grep -A 10 "SCANNER" /etc/neurolinux/neurostore.env
   ```

3. **Increase timeout**:
   ```bash
   # Set longer scanner timeout
   sed -i 's/SCANNER_TIMEOUT_SEC=300/SCANNER_TIMEOUT_SEC=600/' /etc/neurolinux/neurostore.env
   
   # Restart NeuroStore
   systemctl restart neurostore
   ```

4. **Run manual scan**:
   ```bash
   # Scan package manually
   curl -X POST http://localhost:8002/api/security/scan \
     -H "Authorization: Bearer YOUR_TOKEN" \
     -F "file=@package.tar.gz" \
     -F "package_id=test-package"
   ```

## NIS Protocol Issues

### Bridge Connection Fails

**Issue**: NIS Protocol bridge fails to connect to NeuroGrid or NeuroHub.

**Possible Causes**:
- Service not running
- Configuration errors
- API key issues
- Network connectivity problems

**Solutions**:

1. **Check service status**:
   ```bash
   # Verify NIS bridge is running
   systemctl status nis-bridge
   
   # If using Docker
   docker-compose ps nis-bridge
   ```

2. **Verify configuration**:
   ```bash
   # Check integration configuration
   cat /etc/neurolinux/nis-integration.yaml
   
   # Verify API keys are set
   grep -A 2 "api_key" /etc/neurolinux/nis-integration.yaml
   ```

3. **Test connections manually**:
   ```bash
   # Test NeuroGrid connection
   curl http://localhost:8001/api/status
   
   # Test NeuroHub connection
   curl http://localhost:8000/api/health
   ```

4. **Check logs**:
   ```bash
   # View NIS bridge logs
   journalctl -u nis-bridge -f
   
   # If using Docker
   docker-compose logs -f nis-bridge
   ```

### LLM Provider Issues

**Issue**: NIS Protocol cannot connect to LLM providers.

**Possible Causes**:
- Missing API keys
- Network connectivity issues
- Rate limiting
- Unsupported models

**Solutions**:

1. **Check API keys**:
   ```bash
   # Verify API keys are set
   grep -A 5 "api_key" /etc/neurolinux/nis-integration.yaml
   
   # Set API keys if missing
   export OPENAI_API_KEY=your_key_here
   export ANTHROPIC_API_KEY=your_key_here
   ```

2. **Test provider connectivity**:
   ```bash
   # Test OpenAI connectivity
   curl -I https://api.openai.com/v1/models \
     -H "Authorization: Bearer $OPENAI_API_KEY"
   
   # Test Anthropic connectivity
   curl -I https://api.anthropic.com/v1/messages \
     -H "x-api-key: $ANTHROPIC_API_KEY"
   ```

3. **Check for rate limiting**:
   Look for HTTP 429 status codes in the logs, which indicate rate limiting.

4. **Verify model availability**:
   ```bash
   # Check configured models
   grep -A 10 "default_model" /etc/neurolinux/nis-integration.yaml
   ```

## Performance Issues

### High CPU Usage

**Issue**: System exhibits high CPU usage.

**Possible Causes**:
- Resource-intensive agents
- Inefficient configurations
- Background processes
- Hardware limitations

**Solutions**:

1. **Identify high CPU processes**:
   ```bash
   # Check CPU usage
   top -o %CPU
   
   # Alternative with more details
   htop
   ```

2. **Adjust agent resource limits**:
   ```bash
   # Modify agent configuration
   nano /etc/neurolinux/agents/<agent-name>.yaml
   
   # Set lower CPU limit
   # resources:
   #   cpu_limit: 30  # percentage
   ```

3. **Check system load**:
   ```bash
   # View system load average
   uptime
   
   # More detailed load information
   cat /proc/loadavg
   ```

4. **Monitor with NeuroHub**:
   Use the NeuroHub dashboard to monitor CPU usage over time and identify patterns.

### Memory Leaks

**Issue**: System memory usage grows over time.

**Possible Causes**:
- Memory leaks in agents
- Improper resource cleanup
- Cache growth
- Configuration issues

**Solutions**:

1. **Monitor memory usage**:
   ```bash
   # Check memory usage
   free -h
   
   # Monitor memory over time
   watch -n 5 free -h
   ```

2. **Identify memory-hungry processes**:
   ```bash
   # Sort by memory usage
   ps aux --sort=-%mem | head -n 10
   ```

3. **Restart problematic agents**:
   ```bash
   # Restart agent
   neuroctl agent restart <agent-name>
   ```

4. **Adjust memory limits**:
   ```bash
   # Modify agent configuration
   nano /etc/neurolinux/agents/<agent-name>.yaml
   
   # Set stricter memory limit
   # resources:
   #   memory_limit_mb: 128
   ```

## Security Issues

### Authentication Failures

**Issue**: Cannot authenticate with services.

**Possible Causes**:
- Incorrect credentials
- Expired tokens
- Misconfigured authentication
- Permission issues

**Solutions**:

1. **Check credentials**:
   ```bash
   # Verify username and password
   grep -A 5 "admin" /etc/neurolinux/users.db
   ```

2. **Regenerate tokens**:
   ```bash
   # Login to get a new token
   curl -X POST http://localhost:8000/api/auth/login \
     -H "Content-Type: application/json" \
     -d '{"username":"admin","password":"password"}'
   ```

3. **Check token expiration**:
   ```bash
   # Verify token expiration setting
   grep "ACCESS_TOKEN_EXPIRE_MINUTES" /etc/neurolinux/neurohub.env
   ```

4. **Reset admin password**:
   ```bash
   # Use the password reset tool
   neuroctl user reset-password admin
   ```

### SSL/TLS Issues

**Issue**: SSL/TLS connections fail.

**Possible Causes**:
- Missing certificates
- Expired certificates
- Misconfigured SSL settings
- Certificate authority issues

**Solutions**:

1. **Check certificate existence**:
   ```bash
   # Verify certificate files
   ls -la /etc/neurolinux/ssl/
   ```

2. **Verify certificate validity**:
   ```bash
   # Check certificate expiration
   openssl x509 -enddate -noout -in /etc/neurolinux/ssl/server.crt
   ```

3. **Test SSL configuration**:
   ```bash
   # Test HTTPS connection
   curl -v https://localhost/api/health
   ```

4. **Regenerate certificates**:
   ```bash
   # Generate self-signed certificate
   openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
     -keyout /etc/neurolinux/ssl/server.key \
     -out /etc/neurolinux/ssl/server.crt
   ```

## Next Steps

If you're still experiencing issues after trying these solutions:

1. **Check the logs**: Most components write detailed logs that can help diagnose issues.
2. **Consult the documentation**: Review the component-specific documentation for more detailed troubleshooting.
3. **Search the community forum**: Your issue might have been discussed and solved by others.
4. **Open an issue**: If all else fails, open an issue on the NeuroLinux GitHub repository with detailed information about your problem.
