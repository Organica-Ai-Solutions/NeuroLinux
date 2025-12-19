#!/bin/bash
# Fix NeuroLinux service files on Pi

# Cognitive service
cat > /tmp/cognitive.service << 'EOFSERVICE'
[Unit]
Description=NIS Cognitive AI Service
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/opt/neurolinux
ExecStart=/usr/bin/python3 /opt/neurolinux/cognitive_service.py
Restart=on-failure
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOFSERVICE

# Vision service
cat > /tmp/vision.service << 'EOFSERVICE'
[Unit]
Description=NeuroLinux Vision Service
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/opt/neurolinux
ExecStart=/usr/bin/python3 /opt/neurolinux/vision_service.py
Restart=on-failure
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOFSERVICE

# Voice service
cat > /tmp/voice.service << 'EOFSERVICE'
[Unit]
Description=NeuroLinux Voice Service
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/opt/neurolinux
ExecStart=/usr/bin/python3 /opt/neurolinux/voice_service.py
Restart=on-failure
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOFSERVICE

# Copy and reload
sudo cp /tmp/cognitive.service /etc/systemd/system/
sudo cp /tmp/vision.service /etc/systemd/system/
sudo cp /tmp/voice.service /etc/systemd/system/
sudo systemctl daemon-reload

echo "Services fixed!"
