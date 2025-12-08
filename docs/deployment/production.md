# Production Deployment Checklist

Ensure your NeuroLinux deployment is production-ready.

## Pre-Deployment Checklist

### Hardware

- [ ] Adequate cooling (active cooler for Pi 5)
- [ ] Reliable power supply (5V/5A for Pi, 15W for Jetson)
- [ ] UPS/battery backup for graceful shutdown
- [ ] Secure mounting (vibration-resistant for automotive)
- [ ] Proper enclosure (IP54+ for outdoor/automotive)

### Storage

- [ ] NVMe SSD for reliability (not microSD)
- [ ] Adequate space (32GB+ for OS, models, data)
- [ ] Regular backup strategy
- [ ] Log rotation configured

### Network

- [ ] Static IP or DHCP reservation
- [ ] Firewall rules configured
- [ ] VPN for remote access (if needed)
- [ ] LTE failover (for automotive)

## Security Checklist

### System Security

- [ ] Change default passwords
- [ ] Disable root SSH login
- [ ] Use SSH keys (not passwords)
- [ ] Enable automatic security updates
- [ ] Configure fail2ban

```bash
# Disable password auth
sudo sed -i 's/PasswordAuthentication yes/PasswordAuthentication no/' /etc/ssh/sshd_config
sudo systemctl restart sshd

# Install fail2ban
sudo apt install fail2ban
sudo systemctl enable fail2ban
```

### Application Security

- [ ] API authentication enabled
- [ ] HTTPS/TLS for external APIs
- [ ] Secrets in environment variables (not code)
- [ ] Rate limiting configured
- [ ] Input validation on all endpoints

### Network Security

- [ ] Firewall enabled (ufw)
- [ ] Only required ports open
- [ ] Internal services on localhost only

```bash
# Configure firewall
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 8000/tcp  # Core API (if external)
sudo ufw enable
```

## Monitoring Checklist

### Health Monitoring

- [ ] Health endpoints accessible
- [ ] Uptime monitoring configured
- [ ] Alert notifications set up

```bash
# Health check script
#!/bin/bash
SERVICES=("http://localhost:8000/health" "http://localhost:8001/health")
for url in "${SERVICES[@]}"; do
    if ! curl -sf "$url" > /dev/null; then
        echo "ALERT: $url is down"
        # Send notification
    fi
done
```

### Resource Monitoring

- [ ] CPU/memory monitoring
- [ ] Disk space alerts
- [ ] Temperature monitoring
- [ ] Docker container health

```bash
# Install monitoring
sudo apt install prometheus-node-exporter

# Or use simple script
watch -n 5 'echo "CPU: $(top -bn1 | grep Cpu | awk "{print \$2}")% | MEM: $(free -m | awk "/Mem:/ {print \$3}")MB | TEMP: $(vcgencmd measure_temp)"'
```

### Logging

- [ ] Centralized logging configured
- [ ] Log rotation enabled
- [ ] Log retention policy set

```bash
# Configure log rotation
sudo tee /etc/logrotate.d/neurolinux << EOF
/var/log/neurolinux/*.log {
    daily
    rotate 7
    compress
    delaycompress
    missingok
    notifempty
}
EOF
```

## Reliability Checklist

### Auto-Recovery

- [ ] Systemd services with restart policy
- [ ] Docker restart policy (always)
- [ ] Watchdog timer enabled
- [ ] Health check-based restarts

```yaml
# Docker Compose restart policy
services:
  core:
    restart: always
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 30s
```

### Data Persistence

- [ ] Volumes for persistent data
- [ ] Database backups scheduled
- [ ] Configuration backed up
- [ ] Model files on persistent storage

### Graceful Shutdown

- [ ] Power manager installed (UPS HAT)
- [ ] Shutdown scripts configured
- [ ] Data sync before shutdown

## Performance Checklist

### Optimization

- [ ] Appropriate model sizes selected
- [ ] Memory limits configured
- [ ] Swap configured (if needed)
- [ ] CPU governor set to performance

```bash
# Performance mode
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor

# Docker memory limits
docker run --memory=2g --memory-swap=2g ...
```

### Caching

- [ ] Redis for caching enabled
- [ ] Model preloading configured (if RAM allows)
- [ ] Static assets cached

## Update Strategy

### OTA Updates

- [ ] OTA updater installed
- [ ] Update channel configured (stable/beta)
- [ ] Rollback tested
- [ ] Update schedule set

```bash
# Check for updates
python scripts/ota_updater.py check

# Configure auto-updates (cron)
0 3 * * * /usr/bin/python3 /opt/neurolinux/scripts/ota_updater.py update
```

### Manual Updates

```bash
# Pull latest code
cd ~/NeuroLinux
git pull

# Rebuild images
./docker/build-modular.sh core

# Restart services
docker compose -f docker/docker-compose.modular.yml up -d
```

## Backup Strategy

### What to Backup

- Configuration files (`/etc/neurolinux/`)
- Data directory (`/opt/neurolinux/data/`)
- Models (if custom trained)
- Logs (for compliance)

### Backup Script

```bash
#!/bin/bash
BACKUP_DIR="/backup/neurolinux"
DATE=$(date +%Y%m%d)

mkdir -p $BACKUP_DIR

# Backup config
tar -czf $BACKUP_DIR/config-$DATE.tar.gz /etc/neurolinux/

# Backup data
tar -czf $BACKUP_DIR/data-$DATE.tar.gz /opt/neurolinux/data/

# Cleanup old backups (keep 7 days)
find $BACKUP_DIR -mtime +7 -delete
```

## Documentation

- [ ] Network diagram documented
- [ ] Service dependencies documented
- [ ] Runbook for common issues
- [ ] Contact info for escalation

## Final Verification

```bash
# System health
curl http://localhost:8000/status

# All services running
docker ps

# No errors in logs
docker logs neurolinux-core --tail=50

# Disk space OK
df -h

# Memory OK
free -h

# Temperature OK
vcgencmd measure_temp  # Pi only
```

## Post-Deployment

### First 24 Hours

- [ ] Monitor for errors
- [ ] Check resource usage
- [ ] Verify data collection
- [ ] Test alert notifications

### First Week

- [ ] Review logs for issues
- [ ] Tune resource limits
- [ ] Verify backup restoration
- [ ] Document any issues found

### Ongoing

- [ ] Weekly health review
- [ ] Monthly security updates
- [ ] Quarterly backup test
- [ ] Annual hardware inspection
