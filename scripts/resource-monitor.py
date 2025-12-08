#!/usr/bin/env python3
"""
NeuroLinux Resource Monitor
Real-time system monitoring with web dashboard

Features:
- CPU, Memory, Disk, Temperature monitoring
- Process/container monitoring
- Agent status tracking
- REST API + WebSocket for real-time updates
- Alerts for threshold violations
"""

import asyncio
import json
import logging
import os
import subprocess
from datetime import datetime
from typing import Dict, Any, List, Set

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import uvicorn

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("resource-monitor")

app = FastAPI(title="NeuroLinux Resource Monitor", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# WebSocket clients
clients: Set[WebSocket] = set()

# Alert thresholds
THRESHOLDS = {
    "cpu_warning": 80,
    "cpu_critical": 95,
    "memory_warning": 80,
    "memory_critical": 95,
    "disk_warning": 85,
    "disk_critical": 95,
    "temp_warning": 70,
    "temp_critical": 80,
}

# History for charts
history: List[Dict[str, Any]] = []
MAX_HISTORY = 300  # 5 minutes at 1 sample/sec


def get_cpu_info() -> Dict[str, Any]:
    """Get CPU usage and info"""
    result = {"usage": 0.0, "cores": 1, "freq": 0, "load": [0, 0, 0]}
    
    try:
        # CPU usage from /proc/stat
        with open('/proc/stat', 'r') as f:
            line = f.readline()
            times = list(map(int, line.split()[1:]))
            idle = times[3]
            total = sum(times)
            
            if hasattr(get_cpu_info, 'last'):
                last_idle, last_total = get_cpu_info.last
                idle_delta = idle - last_idle
                total_delta = total - last_total
                if total_delta > 0:
                    result["usage"] = round(100 * (1 - idle_delta / total_delta), 1)
            get_cpu_info.last = (idle, total)
        
        # Core count
        result["cores"] = os.cpu_count() or 1
        
        # Load average
        with open('/proc/loadavg', 'r') as f:
            parts = f.read().split()
            result["load"] = [float(parts[0]), float(parts[1]), float(parts[2])]
        
        # CPU frequency (Pi)
        try:
            with open('/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq', 'r') as f:
                result["freq"] = int(f.read().strip()) // 1000  # MHz
        except:
            pass
            
    except Exception as e:
        logger.error(f"CPU info error: {e}")
    
    return result


def get_memory_info() -> Dict[str, Any]:
    """Get memory usage"""
    result = {"total": 0, "used": 0, "available": 0, "percent": 0.0}
    
    try:
        with open('/proc/meminfo', 'r') as f:
            info = {}
            for line in f:
                parts = line.split()
                info[parts[0].rstrip(':')] = int(parts[1]) * 1024  # KB to bytes
            
            result["total"] = info.get('MemTotal', 0)
            result["available"] = info.get('MemAvailable', 0)
            result["used"] = result["total"] - result["available"]
            if result["total"] > 0:
                result["percent"] = round(100 * result["used"] / result["total"], 1)
    except Exception as e:
        logger.error(f"Memory info error: {e}")
    
    return result


def get_disk_info() -> Dict[str, Any]:
    """Get disk usage"""
    result = {"total": 0, "used": 0, "free": 0, "percent": 0.0}
    
    try:
        stat = os.statvfs('/')
        result["total"] = stat.f_blocks * stat.f_frsize
        result["free"] = stat.f_bfree * stat.f_frsize
        result["used"] = result["total"] - result["free"]
        if result["total"] > 0:
            result["percent"] = round(100 * result["used"] / result["total"], 1)
    except Exception as e:
        logger.error(f"Disk info error: {e}")
    
    return result


def get_temperature() -> Dict[str, Any]:
    """Get CPU temperature"""
    result = {"cpu": 0.0, "gpu": 0.0}
    
    try:
        # CPU temp (Raspberry Pi)
        with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
            result["cpu"] = round(int(f.read().strip()) / 1000, 1)
    except:
        pass
    
    try:
        # GPU temp (Raspberry Pi)
        proc = subprocess.run(
            ["vcgencmd", "measure_temp"],
            capture_output=True, text=True, timeout=2
        )
        if proc.returncode == 0:
            # temp=45.0'C
            temp_str = proc.stdout.strip()
            result["gpu"] = float(temp_str.split('=')[1].rstrip("'C"))
    except:
        pass
    
    return result


def get_network_info() -> Dict[str, Any]:
    """Get network statistics"""
    result = {"interfaces": {}, "rx_bytes": 0, "tx_bytes": 0}
    
    try:
        with open('/proc/net/dev', 'r') as f:
            lines = f.readlines()[2:]  # Skip headers
            for line in lines:
                parts = line.split()
                iface = parts[0].rstrip(':')
                if iface != 'lo':
                    rx = int(parts[1])
                    tx = int(parts[9])
                    result["interfaces"][iface] = {"rx": rx, "tx": tx}
                    result["rx_bytes"] += rx
                    result["tx_bytes"] += tx
    except Exception as e:
        logger.error(f"Network info error: {e}")
    
    return result


def get_docker_containers() -> List[Dict[str, Any]]:
    """Get Docker container status"""
    containers = []
    
    try:
        proc = subprocess.run(
            ["docker", "ps", "-a", "--format", "{{.Names}}\t{{.Status}}\t{{.Image}}"],
            capture_output=True, text=True, timeout=5
        )
        if proc.returncode == 0:
            for line in proc.stdout.strip().split('\n'):
                if line:
                    parts = line.split('\t')
                    if len(parts) >= 3:
                        containers.append({
                            "name": parts[0],
                            "status": parts[1],
                            "image": parts[2],
                            "running": "Up" in parts[1],
                        })
    except Exception as e:
        logger.debug(f"Docker info error: {e}")
    
    return containers


def get_systemd_services() -> List[Dict[str, Any]]:
    """Get NeuroLinux systemd services"""
    services = []
    service_names = ["neurokernel", "first-contact", "neurogrid", "nis-hub-client"]
    
    for name in service_names:
        try:
            proc = subprocess.run(
                ["systemctl", "is-active", f"{name}.service"],
                capture_output=True, text=True, timeout=2
            )
            status = proc.stdout.strip()
            services.append({
                "name": name,
                "status": status,
                "active": status == "active",
            })
        except:
            services.append({"name": name, "status": "unknown", "active": False})
    
    return services


def get_uptime() -> Dict[str, Any]:
    """Get system uptime"""
    result = {"seconds": 0, "formatted": "0:00:00"}
    
    try:
        with open('/proc/uptime', 'r') as f:
            seconds = int(float(f.read().split()[0]))
            result["seconds"] = seconds
            
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            secs = seconds % 60
            result["formatted"] = f"{hours}:{minutes:02d}:{secs:02d}"
    except:
        pass
    
    return result


def check_alerts(metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Check metrics against thresholds"""
    alerts = []
    
    cpu = metrics.get("cpu", {}).get("usage", 0)
    if cpu >= THRESHOLDS["cpu_critical"]:
        alerts.append({"type": "cpu", "severity": "critical", "value": cpu, "message": f"CPU critical: {cpu}%"})
    elif cpu >= THRESHOLDS["cpu_warning"]:
        alerts.append({"type": "cpu", "severity": "warning", "value": cpu, "message": f"CPU high: {cpu}%"})
    
    mem = metrics.get("memory", {}).get("percent", 0)
    if mem >= THRESHOLDS["memory_critical"]:
        alerts.append({"type": "memory", "severity": "critical", "value": mem, "message": f"Memory critical: {mem}%"})
    elif mem >= THRESHOLDS["memory_warning"]:
        alerts.append({"type": "memory", "severity": "warning", "value": mem, "message": f"Memory high: {mem}%"})
    
    disk = metrics.get("disk", {}).get("percent", 0)
    if disk >= THRESHOLDS["disk_critical"]:
        alerts.append({"type": "disk", "severity": "critical", "value": disk, "message": f"Disk critical: {disk}%"})
    elif disk >= THRESHOLDS["disk_warning"]:
        alerts.append({"type": "disk", "severity": "warning", "value": disk, "message": f"Disk high: {disk}%"})
    
    temp = metrics.get("temperature", {}).get("cpu", 0)
    if temp >= THRESHOLDS["temp_critical"]:
        alerts.append({"type": "temperature", "severity": "critical", "value": temp, "message": f"Temperature critical: {temp}°C"})
    elif temp >= THRESHOLDS["temp_warning"]:
        alerts.append({"type": "temperature", "severity": "warning", "value": temp, "message": f"Temperature high: {temp}°C"})
    
    return alerts


def collect_metrics() -> Dict[str, Any]:
    """Collect all system metrics"""
    metrics = {
        "timestamp": datetime.utcnow().isoformat(),
        "cpu": get_cpu_info(),
        "memory": get_memory_info(),
        "disk": get_disk_info(),
        "temperature": get_temperature(),
        "network": get_network_info(),
        "uptime": get_uptime(),
        "containers": get_docker_containers(),
        "services": get_systemd_services(),
    }
    
    metrics["alerts"] = check_alerts(metrics)
    
    return metrics


async def broadcast(message: Dict[str, Any]):
    """Broadcast message to all WebSocket clients"""
    if not clients:
        return
    
    data = json.dumps(message)
    disconnected = set()
    
    for client in clients:
        try:
            await client.send_text(data)
        except:
            disconnected.add(client)
    
    clients.difference_update(disconnected)


async def metrics_loop():
    """Continuous metrics collection and broadcast"""
    global history
    
    while True:
        metrics = collect_metrics()
        
        # Add to history
        history.append({
            "timestamp": metrics["timestamp"],
            "cpu": metrics["cpu"]["usage"],
            "memory": metrics["memory"]["percent"],
            "temperature": metrics["temperature"]["cpu"],
        })
        
        # Trim history
        if len(history) > MAX_HISTORY:
            history = history[-MAX_HISTORY:]
        
        # Broadcast to clients
        await broadcast({"type": "metrics", "data": metrics})
        
        await asyncio.sleep(1)


@app.on_event("startup")
async def startup():
    asyncio.create_task(metrics_loop())
    logger.info("Resource Monitor started")


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "resource-monitor"}


@app.get("/metrics")
async def get_metrics():
    """Get current metrics"""
    return collect_metrics()


@app.get("/history")
async def get_history():
    """Get metrics history"""
    return {"history": history}


@app.get("/alerts")
async def get_alerts():
    """Get current alerts"""
    metrics = collect_metrics()
    return {"alerts": metrics.get("alerts", [])}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    clients.add(websocket)
    logger.info(f"WebSocket client connected ({len(clients)} total)")
    
    try:
        # Send current metrics immediately
        await websocket.send_json({"type": "metrics", "data": collect_metrics()})
        
        while True:
            # Keep connection alive, handle incoming messages
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
            except asyncio.TimeoutError:
                # Send ping to keep alive
                await websocket.send_json({"type": "ping"})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(websocket)
        logger.info(f"WebSocket client disconnected ({len(clients)} remaining)")


@app.get("/", response_class=HTMLResponse)
async def dashboard():
    """Simple HTML dashboard"""
    return """
<!DOCTYPE html>
<html>
<head>
    <title>NeuroLinux Monitor</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, sans-serif; background: #0a0a0a; color: #fff; padding: 20px; }
        h1 { color: #22c55e; margin-bottom: 20px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; }
        .card { background: #1a1a1a; border: 1px solid #333; border-radius: 12px; padding: 20px; }
        .card h3 { color: #888; font-size: 12px; text-transform: uppercase; margin-bottom: 10px; }
        .value { font-size: 36px; font-weight: bold; }
        .unit { font-size: 14px; color: #666; }
        .bar { height: 8px; background: #333; border-radius: 4px; margin-top: 10px; overflow: hidden; }
        .bar-fill { height: 100%; background: #22c55e; transition: width 0.3s; }
        .bar-fill.warning { background: #f59e0b; }
        .bar-fill.critical { background: #ef4444; }
        .services { margin-top: 20px; }
        .service { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid #222; }
        .dot { width: 8px; height: 8px; border-radius: 50%; }
        .dot.active { background: #22c55e; }
        .dot.inactive { background: #ef4444; }
        .alerts { margin-top: 20px; }
        .alert { padding: 10px; border-radius: 8px; margin-bottom: 10px; }
        .alert.warning { background: #f59e0b20; border: 1px solid #f59e0b; }
        .alert.critical { background: #ef444420; border: 1px solid #ef4444; }
    </style>
</head>
<body>
    <h1>🧠 NeuroLinux Monitor</h1>
    <div class="grid">
        <div class="card">
            <h3>CPU</h3>
            <div class="value"><span id="cpu">0</span><span class="unit">%</span></div>
            <div class="bar"><div class="bar-fill" id="cpu-bar" style="width: 0%"></div></div>
        </div>
        <div class="card">
            <h3>Memory</h3>
            <div class="value"><span id="memory">0</span><span class="unit">%</span></div>
            <div class="bar"><div class="bar-fill" id="memory-bar" style="width: 0%"></div></div>
        </div>
        <div class="card">
            <h3>Disk</h3>
            <div class="value"><span id="disk">0</span><span class="unit">%</span></div>
            <div class="bar"><div class="bar-fill" id="disk-bar" style="width: 0%"></div></div>
        </div>
        <div class="card">
            <h3>Temperature</h3>
            <div class="value"><span id="temp">0</span><span class="unit">°C</span></div>
            <div class="bar"><div class="bar-fill" id="temp-bar" style="width: 0%"></div></div>
        </div>
    </div>
    <div class="services">
        <h3 style="color: #888; margin-bottom: 10px;">SERVICES</h3>
        <div id="services"></div>
    </div>
    <div class="alerts" id="alerts"></div>
    <script>
        const ws = new WebSocket(`ws://${location.host}/ws`);
        ws.onmessage = (e) => {
            const msg = JSON.parse(e.data);
            if (msg.type === 'metrics') update(msg.data);
        };
        function update(d) {
            document.getElementById('cpu').textContent = d.cpu.usage;
            document.getElementById('memory').textContent = d.memory.percent;
            document.getElementById('disk').textContent = d.disk.percent;
            document.getElementById('temp').textContent = d.temperature.cpu;
            setBar('cpu-bar', d.cpu.usage);
            setBar('memory-bar', d.memory.percent);
            setBar('disk-bar', d.disk.percent);
            setBar('temp-bar', d.temperature.cpu, 100);
            
            const svc = document.getElementById('services');
            svc.innerHTML = d.services.map(s => 
                `<div class="service"><div class="dot ${s.active ? 'active' : 'inactive'}"></div>${s.name}</div>`
            ).join('') + d.containers.map(c =>
                `<div class="service"><div class="dot ${c.running ? 'active' : 'inactive'}"></div>${c.name}</div>`
            ).join('');
            
            const alerts = document.getElementById('alerts');
            alerts.innerHTML = d.alerts.map(a =>
                `<div class="alert ${a.severity}">${a.message}</div>`
            ).join('');
        }
        function setBar(id, value, max=100) {
            const bar = document.getElementById(id);
            bar.style.width = Math.min(value, max) + '%';
            bar.className = 'bar-fill' + (value > 95 ? ' critical' : value > 80 ? ' warning' : '');
        }
    </script>
</body>
</html>
"""


def main():
    port = int(os.getenv("MONITOR_PORT", 8080))
    logger.info(f"Starting Resource Monitor on port {port}")
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")


if __name__ == "__main__":
    main()
