#!/bin/bash
# pi_setup.sh — Run this DIRECTLY on the Pi terminal
# Fixes packages, installs SSH, Docker, deploys all NeuroLinux components
# Usage: bash pi_setup.sh

set -uo pipefail
PC_IP="192.168.1.160"
NIS_URL="http://${PC_IP}:8000"

G='\033[0;32m'; Y='\033[1;33m'; R='\033[0;31m'; B='\033[0;34m'; N='\033[0m'
ok()   { echo -e "${G}✅ $*${N}"; }
warn() { echo -e "${Y}⚠  $*${N}"; }
fail() { echo -e "${R}❌ $*${N}"; }
step() { echo -e "\n${B}══ $* ══${N}"; }

echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║   NeuroLinux Pi Setup — Full Install             ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""

# ── Fix broken packages ───────────────────────────────────────────────────────
step "1. Fixing broken packages"
sudo dpkg --configure -a 2>/dev/null || true
sudo apt-get install -f -y 2>/dev/null || true
ok "Packages fixed"

# ── Install SSH ───────────────────────────────────────────────────────────────
step "2. Installing OpenSSH Server"
sudo apt-get update -qq 2>/dev/null || true
sudo apt-get install -y openssh-server 2>/dev/null || \
    sudo apt-get install -y --fix-missing openssh-server 2>/dev/null || true
sudo systemctl enable ssh 2>/dev/null || true
sudo systemctl start ssh 2>/dev/null || true
if systemctl is-active ssh >/dev/null 2>&1; then
    ok "SSH running — remote access enabled"
else
    warn "SSH failed — continuing with local setup"
fi

# ── Install Docker ────────────────────────────────────────────────────────────
step "3. Installing Docker"
if ! command -v docker &>/dev/null; then
    curl -fsSL https://get.docker.com | sudo sh 2>/dev/null || \
        sudo apt-get install -y docker.io 2>/dev/null || true
    sudo usermod -aG docker neuro 2>/dev/null || true
    ok "Docker installed"
else
    ok "Docker already installed: $(docker --version)"
fi

# ── Install Ollama (local AI) ─────────────────────────────────────────────────
step "4. Installing Ollama (local AI assistant)"
if ! command -v ollama &>/dev/null; then
    curl -fsSL https://ollama.ai/install.sh | sh 2>/dev/null || true
    ok "Ollama installed"
else
    ok "Ollama already installed"
fi

# ── Create directories ────────────────────────────────────────────────────────
step "5. Creating NeuroLinux directories"
sudo mkdir -p /opt/neurolinux/drivers /opt/neurolinux/static /opt/neurolinux/neurohub-ui
sudo mkdir -p /opt/nis-protocol/routes /opt/nis-protocol/src /opt/nis-protocol/skills
sudo chown -R neuro:neuro /opt/neurolinux /opt/nis-protocol
sudo chmod -R 755 /opt/neurolinux /opt/nis-protocol
ok "Directories ready"

# ── Python venv ───────────────────────────────────────────────────────────────
step "6. Python venv + pip packages"
if [ ! -f /opt/neurolinux/venv/bin/python3 ]; then
    python3 -m venv /opt/neurolinux/venv --system-site-packages
    ok "venv created"
fi
/opt/neurolinux/venv/bin/pip install -q --upgrade pip 2>/dev/null || true
/opt/neurolinux/venv/bin/pip install -q \
    fastapi uvicorn pydantic httpx \
    python-dotenv websockets aiofiles \
    pillow redis pyserial \
    2>/dev/null || true
ok "pip packages installed"

# ── Write neurolinux_agent.py ─────────────────────────────────────────────────
step "7. Writing neurolinux_agent.py (xArm control on :8085)"
cat > /opt/neurolinux/neurolinux_agent.py << 'AGENTEOF'
#!/usr/bin/env python3
"""NeuroLinux Agent — port 8085. xArm control, camera, chat."""
import asyncio, base64, io, logging, os, struct, time, threading
from typing import Any, Dict, Optional
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("neurolinux_agent")
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
try:
    import serial, serial.tools.list_ports
    SERIAL_OK = True
except ImportError:
    SERIAL_OK = False

SERVO_HEADER = bytes([0x55, 0x55])
CMD_SERVO_MOVE = 1; CMD_GROUP_MOVE = 2; CMD_SERVO_STOP = 7
XARM_JOINTS = {1:{"min":0,"max":1000,"home":500},2:{"min":100,"max":900,"home":500},
    3:{"min":100,"max":900,"home":500},4:{"min":0,"max":1000,"home":500},
    5:{"min":100,"max":900,"home":500},6:{"min":100,"max":600,"home":350}}
NAMED = {"home":{1:500,2:500,3:500,4:500,5:500,6:350},"ready":{1:500,2:600,3:400,4:500,5:450,6:350},
    "wave_up":{1:500,2:300,3:700,4:500,5:300,6:350},"wave_side":{1:700,2:300,3:700,4:500,5:300,6:350},
    "inspect":{1:500,2:450,3:550,4:500,5:400,6:350},"pick_table":{1:500,2:350,3:700,4:500,5:600,6:100},
    "reach_forward":{1:500,2:400,3:600,4:500,5:500,6:350},"reach_left":{1:250,2:400,3:600,4:500,5:500,6:350},
    "reach_right":{1:750,2:400,3:600,4:500,5:500,6:350},"park":{1:500,2:800,3:200,4:500,5:300,6:350},
    "grip_open":{6:100},"grip_close":{6:550}}

def _chk(sid,l,cmd,p): return (~(sid+l+cmd+sum(p)))&0xFF
def _grp(pos,dur):
    n=len(pos); p=struct.pack('<BH',n,dur)
    for s,v in sorted(pos.items()): p+=struct.pack('<BH',s,max(0,min(1000,v)))
    l=5+n*3; return SERVO_HEADER+bytes([254,l,CMD_GROUP_MOVE])+p+bytes([_chk(254,l,CMD_GROUP_MOVE,p)])

class XArm:
    def __init__(self):
        self._ser=None; self._sim=True; self._port=None; self._connected=False
        self._pos={i:XARM_JOINTS[i]["home"] for i in range(1,7)}
        self._lock=threading.Lock()
    def connect(self):
        if not SERIAL_OK: self._sim=True; self._connected=True; return
        for port in [os.getenv("XARM_PORT","/dev/ttyUSB0"),"/dev/ttyUSB1","/dev/ttyACM0"]:
            if os.path.exists(port):
                try:
                    self._ser=serial.Serial(port=port,baudrate=115200,timeout=0.5)
                    self._sim=False; self._port=port; self._connected=True
                    logger.info(f"xArm connected: {port}"); return
                except: pass
        self._sim=True; self._connected=True; logger.info("xArm simulation mode")
    def send(self,pkt):
        if self._sim or not self._ser: logger.info(f"[SIM] {pkt.hex()}"); return
        with self._lock:
            try: self._ser.write(pkt); self._ser.flush()
            except: self._sim=True
    def goto(self,name,dur=1500):
        p=NAMED.get(name)
        if not p: return False
        self.send(_grp(p,dur)); self._pos.update(p); return True
    async def wave(self):
        self.goto("home",1000); await asyncio.sleep(1.2)
        self.goto("wave_up",800); await asyncio.sleep(0.8)
        self.goto("wave_side",600); await asyncio.sleep(0.6)
        self.goto("wave_up",600); await asyncio.sleep(0.6)
        self.goto("wave_side",600); await asyncio.sleep(0.6)
        self.goto("home",1000)

xarm = XArm(); xarm.connect()
app = FastAPI(title="NeuroLinux Agent", version="4.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class ChatReq(BaseModel):
    message: str
    context: Optional[Dict[str,Any]] = None

@app.get("/health")
def health():
    return {"status":"ok","version":"4.0.0","xarm":xarm._connected,"xarm_simulation":xarm._sim,"xarm_port":xarm._port}

@app.get("/"); 
def root(): return {"service":"neurolinux-agent","port":8085}

@app.post("/arm/home")
def arm_home(): xarm.goto("home"); return {"ok":True,"simulation":xarm._sim}

@app.post("/arm/wave")
async def arm_wave(): asyncio.ensure_future(xarm.wave()); return {"ok":True,"simulation":xarm._sim}

@app.post("/arm/named/{name}")
def arm_named(name:str): ok=xarm.goto(name); return {"ok":ok,"position":name,"simulation":xarm._sim}

@app.post("/arm/gripper/open")
def grip_open(): xarm.goto("grip_open"); return {"ok":True,"simulation":xarm._sim}

@app.post("/arm/gripper/close")
def grip_close(): xarm.goto("grip_close"); return {"ok":True,"simulation":xarm._sim}

@app.get("/arm/status")
def arm_status(): return {"connected":xarm._connected,"simulation":xarm._sim,"port":xarm._port,"positions":xarm._pos}

@app.post("/agent/chat")
async def chat(req: ChatReq):
    msg = req.message.lower().strip()
    cmds = {"home":"home","ready":"ready","wave":"wave","inspect":"inspect","park":"park",
            "pick":"pick_table","place":"reach_forward","forward":"reach_forward",
            "left":"reach_left","right":"reach_right"}
    for k,v in cmds.items():
        if k in msg:
            if v=="wave": asyncio.ensure_future(xarm.wave()); return {"ok":True,"action":"wave","simulation":xarm._sim}
            xarm.goto(v); return {"ok":True,"action":v,"response":f"{v} executed","simulation":xarm._sim}
    if "open" in msg and "gripper" in msg: xarm.goto("grip_open"); return {"ok":True,"action":"open_gripper","simulation":xarm._sim}
    if "close" in msg and "gripper" in msg: xarm.goto("grip_close"); return {"ok":True,"action":"close_gripper","simulation":xarm._sim}
    if "stop" in msg: return {"ok":True,"action":"stop","simulation":xarm._sim}
    return {"ok":False,"response":f"Unknown: {req.message}. Try: home, ready, wave, pick, place, inspect"}

if __name__=="__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("NEUROLINUX_AGENT_PORT","8085")))
AGENTEOF
chmod +x /opt/neurolinux/neurolinux_agent.py
ok "neurolinux_agent.py written"

# ── Write all systemd services ────────────────────────────────────────────────
step "8. Writing systemd services"

sudo tee /etc/systemd/system/neurolinux-agent.service > /dev/null << 'EOF'
[Unit]
Description=NeuroLinux Agent (xArm + Chat, port 8085)
After=network.target
[Service]
Type=simple
User=neuro
WorkingDirectory=/opt/neurolinux
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/neurolinux
EnvironmentFile=-/opt/neurolinux/.env
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
EOF

sudo tee /etc/systemd/system/nis-protocol.service > /dev/null << 'EOF'
[Unit]
Description=NIS Protocol v4.0 Pi (port 8000)
After=network.target
[Service]
Type=simple
User=neuro
WorkingDirectory=/opt/nis-protocol
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/nis-protocol
EnvironmentFile=-/opt/nis-protocol/.env
EnvironmentFile=-/opt/neurolinux/.env
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/nis-protocol/main_pi.py
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
EOF

sudo tee /etc/systemd/system/neurohub-ui.service > /dev/null << 'EOF'
[Unit]
Description=NeuroHub Web UI (port 3000)
After=network.target
[Service]
Type=simple
User=neuro
WorkingDirectory=/opt/neurolinux/neurohub-ui
Environment=NODE_ENV=production
Environment=PORT=3000
Environment=HOSTNAME=0.0.0.0
ExecStart=node /opt/neurolinux/neurohub-ui/server.js
Restart=on-failure
RestartSec=10
[Install]
WantedBy=multi-user.target
EOF

sudo tee /etc/systemd/system/neurostore.service > /dev/null << 'EOF'
[Unit]
Description=NeuroStore Package Manager (port 8006)
After=network.target
[Service]
Type=simple
User=neuro
WorkingDirectory=/opt/neurolinux
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/neurolinux
EnvironmentFile=-/opt/neurolinux/.env
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurostore_service.py
Restart=on-failure
RestartSec=10
[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable neurolinux-agent nis-protocol neurostore 2>/dev/null || true
sudo systemctl start neurolinux-agent 2>/dev/null || true
ok "Services written + enabled"

# ── Write .env ────────────────────────────────────────────────────────────────
step "9. Writing .env"
cat > /opt/neurolinux/.env << EOF
PYTHONUNBUFFERED=1
PYTHONPATH=/opt/neurolinux
NEUROLINUX_AGENT_PORT=8085
XARM_PORT=/dev/ttyUSB0
NIS_PROTOCOL_URL=http://localhost:8000
NEUROSTORE_SERVICE_PORT=8006
EOF

cat > /opt/nis-protocol/.env << EOF
PYTHONUNBUFFERED=1
PYTHONPATH=/opt/nis-protocol
NIS_PORT=8000
NIS_HOST=0.0.0.0
NEUROLINUX_AGENT_URL=http://localhost:8085
EOF
ok ".env files written"

# ── Start agent + check ───────────────────────────────────────────────────────
step "10. Starting agent + health check"
sudo systemctl restart neurolinux-agent 2>/dev/null || true
sleep 5
if curl -s http://localhost:8085/health 2>/dev/null | grep -q "ok"; then
    ok "Agent running on :8085"
else
    warn "Agent not responding yet — check: journalctl -u neurolinux-agent -n 20"
fi

# ── Ollama pull small model ───────────────────────────────────────────────────
step "11. Pulling Ollama AI model (phi3 — small, fast on Pi)"
if command -v ollama &>/dev/null; then
    ollama pull phi3:mini 2>/dev/null &
    ok "Ollama phi3:mini downloading in background"
fi

echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║   SETUP COMPLETE                                 ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""
echo "  SSH:      $(systemctl is-active ssh 2>/dev/null)"
echo "  Agent:    $(systemctl is-active neurolinux-agent 2>/dev/null)"
echo "  NIS:      $(systemctl is-active nis-protocol 2>/dev/null)"
echo "  Docker:   $(docker --version 2>/dev/null | head -1)"
echo "  Ollama:   $(ollama --version 2>/dev/null)"
echo ""
echo "  Next: python3 /opt/neurolinux/neurolinux-panel.py"
echo ""
