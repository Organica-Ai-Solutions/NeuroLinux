# NIS Car - Deployment Guide

## Quick Deploy to Raspberry Pi

### 1. Sync Files to Pi

```bash
# From your development machine
rsync -avz --exclude 'node_modules' --exclude 'target' \
  deployments/automotive/ pi@NeuroLinux.local:~/NeuroLinux/deployments/automotive/

rsync -avz scripts/ pi@NeuroLinux.local:~/NeuroLinux/scripts/
```

### 2. Install OBD-II Agent Dependencies

```bash
# SSH into Pi
ssh pi@NeuroLinux.local

# Install Python dependencies
pip3 install -r ~/NeuroLinux/deployments/automotive/requirements.txt
```

### 3. Set Up CAN Interface (when hardware ready)

```bash
# Make script executable
chmod +x ~/NeuroLinux/deployments/automotive/setup-serial-can.sh

# Run setup (requires level shifter connected!)
sudo ~/NeuroLinux/deployments/automotive/setup-serial-can.sh
```

### 4. Run OBD-II Agent

```bash
# Simulation mode (no hardware)
python3 ~/NeuroLinux/deployments/automotive/obd2_agent.py

# With CAN hardware
CAN_INTERFACE=slcan0 python3 ~/NeuroLinux/deployments/automotive/obd2_agent.py
```

### 5. Run Dashboard

```bash
cd ~/NeuroLinux/deployments/automotive/dashboard
npm install
npm run dev

# Access at http://NeuroLinux.local:3000
```

## Build Missing Binaries (neurogrid, first-contact)

```bash
# On Pi - build all Rust binaries
chmod +x ~/NeuroLinux/scripts/build-pi.sh
~/NeuroLinux/scripts/build-pi.sh

# Install binaries and services
sudo ~/NeuroLinux/scripts/install-pi.sh
```

## Service Management

```bash
# Enable services to start on boot
sudo systemctl enable neurokernel
sudo systemctl enable first-contact
sudo systemctl enable neurogrid

# Start services
sudo systemctl start neurokernel
sudo systemctl start first-contact
sudo systemctl start neurogrid

# Check status
neuroctl status
```

## Verify Deployment

```bash
# Check all services
systemctl status neurokernel first-contact neurogrid

# Check health endpoints
curl http://localhost:8000/health
curl http://localhost:8001/status

# Check Docker containers
docker ps
```
