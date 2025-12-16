#!/usr/bin/env python3
"""
NeuroLinux Control Panel - Native Terminal UI

A lightweight, native control panel for NeuroLinux that runs directly
in the terminal without requiring a browser or Node.js.

Features:
- System status monitoring
- Service management
- CAN bus control
- Camera preview
- Agent management
"""

import curses
import subprocess
import json
import time
import os
import sys
from datetime import datetime

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


class NeuroLinuxPanel:
    """Native terminal control panel for NeuroLinux"""
    
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.current_tab = 0
        self.tabs = ["Dashboard", "Services", "CAN Bus", "Camera", "Agents", "AI Chat", "System"]
        self.chat_input = ""
        self.chat_history = []
        self.running = True
        self.selected_service = 0
        self.services = [
            {"name": "nis-protocol", "type": "systemd", "display": "NIS Protocol API"},
            {"name": "docker", "type": "systemd", "display": "Docker Engine"},
            {"name": "neurolinux", "type": "docker", "display": "NeuroLinux Container"},
            {"name": "neurolinux-redis", "type": "docker", "display": "Redis (Docker)"},
            {"name": "ssh", "type": "systemd", "display": "SSH Server"},
        ]
        self.selected_agent = 0
        self.agents_list = []
        self.status_cache = {}
        self.last_update = 0
        
        # Colors
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_GREEN, -1)   # OK
        curses.init_pair(2, curses.COLOR_RED, -1)     # Error
        curses.init_pair(3, curses.COLOR_YELLOW, -1)  # Warning
        curses.init_pair(4, curses.COLOR_CYAN, -1)    # Header
        curses.init_pair(5, curses.COLOR_MAGENTA, -1) # Highlight
        
        self.GREEN = curses.color_pair(1)
        self.RED = curses.color_pair(2)
        self.YELLOW = curses.color_pair(3)
        self.CYAN = curses.color_pair(4)
        self.MAGENTA = curses.color_pair(5)
        
        curses.curs_set(0)
        self.stdscr.timeout(1000)  # 1 second refresh
        
    def run(self):
        """Main loop"""
        while self.running:
            self.draw()
            self.handle_input()
            
    def draw(self):
        """Draw the interface"""
        try:
            self.stdscr.clear()
            height, width = self.stdscr.getmaxyx()
            
            # Minimum terminal size check
            if height < 20 or width < 60:
                self.stdscr.addstr(0, 0, "Terminal too small. Need 60x20 minimum.")
                self.stdscr.refresh()
                return
            
            # Header
            self.draw_header(width)
            
            # Tabs
            self.draw_tabs(width)
            
            # Content
            self.draw_content(height, width)
            
            # Footer
            self.draw_footer(height, width)
            
            self.stdscr.refresh()
        except curses.error:
            pass  # Ignore curses errors (terminal resize, etc.)
        
    def draw_header(self, width):
        """Draw header bar"""
        title = "  NeuroLinux Control Panel  "
        version = "NIS v4.0"
        
        try:
            self.stdscr.attron(self.CYAN | curses.A_BOLD)
            self.stdscr.addstr(0, 0, "=" * min(width - 1, 80))
            self.stdscr.addstr(1, 2, title)
            self.stdscr.addstr(1, width - len(version) - 3, version)
            self.stdscr.addstr(2, 0, "=" * min(width - 1, 80))
            self.stdscr.attroff(self.CYAN | curses.A_BOLD)
        except curses.error:
            pass
        
    def draw_tabs(self, width):
        """Draw tab bar"""
        try:
            x = 2
            for i, tab in enumerate(self.tabs):
                if x + len(tab) + 3 >= width:
                    break  # Don't overflow
                if i == self.current_tab:
                    self.stdscr.attron(curses.A_REVERSE | curses.A_BOLD)
                    self.stdscr.addstr(3, x, f" {tab} ")
                    self.stdscr.attroff(curses.A_REVERSE | curses.A_BOLD)
                else:
                    self.stdscr.addstr(3, x, f" {tab} ")
                x += len(tab) + 3
        except curses.error:
            pass
            
    def draw_content(self, height, width):
        """Draw main content based on current tab"""
        start_y = 5
        
        if self.current_tab == 0:
            self.draw_dashboard(start_y, height, width)
        elif self.current_tab == 1:
            self.draw_services(start_y, height, width)
        elif self.current_tab == 2:
            self.draw_can_bus(start_y, height, width)
        elif self.current_tab == 3:
            self.draw_camera(start_y, height, width)
        elif self.current_tab == 4:
            self.draw_agents(start_y, height, width)
        elif self.current_tab == 5:
            self.draw_ai_chat(start_y, height, width)
        elif self.current_tab == 6:
            self.draw_system(start_y, height, width)
            
    def get_api_metrics(self):
        """Fetch real metrics from NeuroLinux Core API"""
        if not HAS_REQUESTS:
            return None
        try:
            resp = requests.get("http://localhost:8080/v4/system/metrics", timeout=2)
            return resp.json()
        except:
            return None
            
    def get_api_agents(self):
        """Fetch agents from API"""
        if not HAS_REQUESTS:
            return []
        try:
            resp = requests.get("http://localhost:8080/v4/agents", timeout=2)
            return resp.json()
        except:
            return []
            
    def get_api_can_status(self):
        """Fetch CAN status from API"""
        if not HAS_REQUESTS:
            return None
        try:
            resp = requests.get("http://localhost:8080/v4/can/status", timeout=2)
            return resp.json()
        except:
            return None
            
    def get_api_camera_status(self):
        """Fetch camera status from API"""
        if not HAS_REQUESTS:
            return None
        try:
            resp = requests.get("http://localhost:8080/v4/camera/status", timeout=2)
            return resp.json()
        except:
            return None

    def draw_dashboard(self, y, height, width):
        """Dashboard overview with real API data"""
        self.stdscr.addstr(y, 2, "System Overview", curses.A_BOLD)
        y += 2
        
        # Get real metrics from API
        metrics = self.get_api_metrics()
        
        if metrics:
            # Real-time metrics
            cpu = metrics.get('cpu_usage', 0)
            mem = metrics.get('memory_usage', 0)
            disk = metrics.get('disk_usage', 0)
            temp = metrics.get('temperature', 0)
            uptime_sec = metrics.get('uptime', 0)
            
            # Format uptime
            days = uptime_sec // 86400
            hours = (uptime_sec % 86400) // 3600
            mins = (uptime_sec % 3600) // 60
            uptime_str = f"{days}d {hours}h {mins}m"
            
            hostname = subprocess.getoutput("hostname")
            ip = subprocess.getoutput("hostname -I | awk '{print $1}'")
            
            self.stdscr.addstr(y, 4, f"Hostname:    {hostname}")
            y += 1
            self.stdscr.addstr(y, 4, f"IP Address:  {ip}")
            y += 1
            self.stdscr.addstr(y, 4, f"Uptime:      {uptime_str}")
            y += 2
            
            # Metrics with color coding
            self.stdscr.addstr(y, 2, "Live Metrics", curses.A_BOLD)
            y += 1
            
            cpu_color = self.GREEN if cpu < 50 else (self.YELLOW if cpu < 80 else self.RED)
            mem_color = self.GREEN if mem < 50 else (self.YELLOW if mem < 80 else self.RED)
            disk_color = self.GREEN if disk < 50 else (self.YELLOW if disk < 80 else self.RED)
            temp_color = self.GREEN if temp < 55 else (self.YELLOW if temp < 70 else self.RED)
            
            self.stdscr.addstr(y, 4, "CPU:         ")
            self.stdscr.addstr(y, 17, f"{cpu}%", cpu_color)
            self.draw_bar(y, 25, cpu, width - 30)
            y += 1
            
            self.stdscr.addstr(y, 4, "Memory:      ")
            self.stdscr.addstr(y, 17, f"{mem}%", mem_color)
            self.draw_bar(y, 25, mem, width - 30)
            y += 1
            
            self.stdscr.addstr(y, 4, "Disk:        ")
            self.stdscr.addstr(y, 17, f"{disk}%", disk_color)
            self.draw_bar(y, 25, disk, width - 30)
            y += 1
            
            self.stdscr.addstr(y, 4, "Temperature: ")
            self.stdscr.addstr(y, 17, f"{temp}°C", temp_color)
            y += 2
        else:
            # Fallback to system commands
            hostname = subprocess.getoutput("hostname")
            uptime = subprocess.getoutput("uptime -p")
            ip = subprocess.getoutput("hostname -I | awk '{print $1}'")
            
            self.stdscr.addstr(y, 4, f"Hostname:  {hostname}")
            y += 1
            self.stdscr.addstr(y, 4, f"Uptime:    {uptime}")
            y += 1
            self.stdscr.addstr(y, 4, f"IP:        {ip}")
            y += 2
            self.stdscr.addstr(y, 4, "API: ", self.YELLOW)
            self.stdscr.addstr(y, 9, "Not responding - using fallback", self.YELLOW)
            y += 2
            
        # Services status
        self.stdscr.addstr(y, 2, "Services", curses.A_BOLD)
        y += 1
        
        for svc in self.services[:4]:  # Show first 4 on dashboard
            status = self.get_service_status(svc["type"], svc["name"])
            is_ok = status in ["running", "active"]
            color = self.GREEN if is_ok else self.RED
            self.stdscr.addstr(y, 4, f"{svc['display']}: ")
            self.stdscr.addstr(y, 22, status, color)
            y += 1
            
        y += 1
        
        # Hardware from API
        can_status = self.get_api_can_status()
        cam_status = self.get_api_camera_status()
        
        self.stdscr.addstr(y, 2, "Hardware", curses.A_BOLD)
        y += 1
        
        if can_status:
            arduino = "connected" if can_status.get('connected') else ("detected" if can_status.get('arduino_detected') else "not found")
            can_color = self.GREEN if can_status.get('connected') else (self.YELLOW if can_status.get('arduino_detected') else self.RED)
        else:
            arduino = "connected" if os.path.exists("/dev/ttyACM0") else "not found"
            can_color = self.GREEN if arduino == "connected" else self.YELLOW
            
        if cam_status:
            camera = cam_status.get('model', 'detected') if cam_status.get('detected') else "not found"
            cam_color = self.GREEN if cam_status.get('detected') else self.RED
        else:
            camera = "detected" if os.path.exists("/dev/video0") else "not found"
            cam_color = self.GREEN if camera == "detected" else self.YELLOW
        
        self.stdscr.addstr(y, 4, "CAN Bus:     ")
        self.stdscr.addstr(y, 17, arduino, can_color)
        y += 1
        self.stdscr.addstr(y, 4, "Camera:      ")
        self.stdscr.addstr(y, 17, camera, cam_color)
        
    def draw_bar(self, y, x, percent, max_width):
        """Draw a progress bar using ASCII-safe characters"""
        bar_width = min(max_width, 30)
        filled = int(bar_width * percent / 100)
        empty = bar_width - filled
        
        color = self.GREEN if percent < 50 else (self.YELLOW if percent < 80 else self.RED)
        
        try:
            self.stdscr.addstr(y, x, "[")
            self.stdscr.addstr(y, x + 1, "#" * filled, color)
            self.stdscr.addstr(y, x + 1 + filled, "-" * empty)
            self.stdscr.addstr(y, x + 1 + bar_width, "]")
        except curses.error:
            pass  # Ignore if terminal too small
        
    def draw_services(self, y, height, width):
        """Services management"""
        try:
            self.stdscr.addstr(y, 2, "Service Management", curses.A_BOLD)
            y += 2
            
            self.stdscr.addstr(y, 4, "Service", curses.A_UNDERLINE)
            self.stdscr.addstr(y, 28, "Type", curses.A_UNDERLINE)
            self.stdscr.addstr(y, 38, "Status", curses.A_UNDERLINE)
            y += 1
            
            for i, svc in enumerate(self.services):
                status = self.get_service_status(svc["type"], svc["name"])
                color = self.GREEN if status in ["active", "running"] else self.RED
                
                # Highlight selected service
                if i == self.selected_service:
                    self.stdscr.addstr(y, 2, ">", curses.A_BOLD)
                    self.stdscr.addstr(y, 4, svc["display"][:22], curses.A_REVERSE)
                else:
                    self.stdscr.addstr(y, 4, svc["display"][:22])
                self.stdscr.addstr(y, 28, svc["type"][:8])
                self.stdscr.addstr(y, 38, status, color)
                y += 1
            
            y += 1
            self.stdscr.addstr(y, 2, "Commands: [r]estart [s]top [a]ctivate | Up/Down to select", curses.A_DIM)
            
            y += 2
            self.stdscr.addstr(y, 2, "Docker Containers", curses.A_BOLD)
            y += 1
            
            containers = subprocess.getoutput("docker ps --format '{{.Names}}: {{.Status}}'")
            for line in containers.split('\n')[:5]:
                if line:
                    self.stdscr.addstr(y, 4, line)
                    y += 1
        except curses.error:
            pass
            
    def draw_can_bus(self, y, height, width):
        """CAN bus control with real API data"""
        self.stdscr.addstr(y, 2, "CAN Bus Interface", curses.A_BOLD)
        y += 2
        
        # Get status from API
        can_status = self.get_api_can_status()
        
        if can_status:
            # Connection status
            connected = can_status.get('connected', False)
            interface = can_status.get('interface_type', 'none')
            port = can_status.get('port', 'N/A')
            
            self.stdscr.addstr(y, 4, "Status:      ")
            if connected:
                self.stdscr.addstr(y, 17, "CONNECTED", self.GREEN | curses.A_BOLD)
            else:
                self.stdscr.addstr(y, 17, "DISCONNECTED", self.YELLOW)
            y += 1
            
            self.stdscr.addstr(y, 4, "Interface:   ")
            self.stdscr.addstr(y, 17, interface)
            y += 1
            
            self.stdscr.addstr(y, 4, "Port:        ")
            self.stdscr.addstr(y, 17, port or "N/A")
            y += 2
        
        # Hardware detection
        self.stdscr.addstr(y, 2, "Hardware Detection", curses.A_BOLD)
        y += 1
        
        arduino = os.path.exists("/dev/ttyACM0")
        uart = os.path.exists("/dev/serial0")
        socketcan = os.path.exists("/sys/class/net/can0")
        
        self.stdscr.addstr(y, 4, "Arduino (USB):  ")
        self.stdscr.addstr(y, 22, "/dev/ttyACM0" if arduino else "not found", 
                          self.GREEN if arduino else self.YELLOW)
        y += 1
        
        self.stdscr.addstr(y, 4, "Longan (UART):  ")
        self.stdscr.addstr(y, 22, "/dev/serial0" if uart else "not found",
                          self.GREEN if uart else self.YELLOW)
        y += 1
        
        self.stdscr.addstr(y, 4, "SocketCAN:      ")
        self.stdscr.addstr(y, 22, "can0" if socketcan else "not available",
                          self.GREEN if socketcan else self.YELLOW)
        y += 2
        
        # CAN Messages
        self.stdscr.addstr(y, 2, "Recent Messages", curses.A_BOLD)
        y += 1
        
        if HAS_REQUESTS:
            try:
                resp = requests.get("http://localhost:8080/v4/can/messages?limit=5", timeout=2)
                data = resp.json()
                messages = data.get('messages', [])
                
                if messages:
                    for msg in messages[-5:]:
                        ts = msg.get('timestamp', '')[:19]
                        msg_id = msg.get('id', '0x000')
                        msg_data = msg.get('data', '')
                        self.stdscr.addstr(y, 4, f"{ts} {msg_id}: {msg_data}", self.CYAN)
                        y += 1
                else:
                    self.stdscr.addstr(y, 4, "No messages received", self.YELLOW)
                    y += 1
            except:
                self.stdscr.addstr(y, 4, "API not available", self.RED)
                y += 1
        
        y += 1
        self.stdscr.addstr(y, 2, "Commands: [c] Connect [d] Disconnect [s] Send test message")
        y += 1
        self.stdscr.addstr(y, 2, "          [1] Arduino [2] Longan [3] SocketCAN [0] Disable")
        
    def draw_camera(self, y, height, width):
        """Camera controls with real API data"""
        self.stdscr.addstr(y, 2, "Camera", curses.A_BOLD)
        y += 2
        
        # Get camera status from API
        cam_status = self.get_api_camera_status()
        
        if cam_status and cam_status.get('detected'):
            self.stdscr.addstr(y, 4, "Status:   ")
            self.stdscr.addstr(y, 14, "DETECTED", self.GREEN | curses.A_BOLD)
            y += 1
            
            model = cam_status.get('model', 'Unknown')
            device = cam_status.get('device', '/dev/video0')
            streaming = cam_status.get('streaming', False)
            
            self.stdscr.addstr(y, 4, f"Model:    {model}")
            y += 1
            self.stdscr.addstr(y, 4, f"Device:   {device}")
            y += 1
            self.stdscr.addstr(y, 4, "Streaming: ")
            self.stdscr.addstr(y, 15, "Yes" if streaming else "No", 
                              self.GREEN if streaming else self.YELLOW)
            y += 2
            
            # Camera specs
            self.stdscr.addstr(y, 2, "Specifications", curses.A_BOLD)
            y += 1
            
            if "IMX708" in model:
                self.stdscr.addstr(y, 4, "Sensor:      Sony IMX708")
                y += 1
                self.stdscr.addstr(y, 4, "Resolution:  4608x2592 (12MP)")
                y += 1
                self.stdscr.addstr(y, 4, "Max FPS:     120fps (1536x864)")
                y += 1
                self.stdscr.addstr(y, 4, "Interface:   CSI-2")
                y += 1
            elif "IMX219" in model:
                self.stdscr.addstr(y, 4, "Sensor:      Sony IMX219")
                y += 1
                self.stdscr.addstr(y, 4, "Resolution:  3280x2464 (8MP)")
                y += 1
                self.stdscr.addstr(y, 4, "Max FPS:     90fps (1080p)")
                y += 1
            
            y += 1
            self.stdscr.addstr(y, 2, "Commands: [t] Test camera [s] Snapshot [v] Open stream in browser")
        elif os.path.exists("/dev/video0"):
            self.stdscr.addstr(y, 4, "Status: ", curses.A_BOLD)
            self.stdscr.addstr(y, 12, "Detected (API unavailable)", self.YELLOW)
            y += 2
            self.stdscr.addstr(y, 2, "Commands: [t] Test camera")
        else:
            self.stdscr.addstr(y, 4, "Status: ", curses.A_BOLD)
            self.stdscr.addstr(y, 12, "Not detected", self.RED)
            y += 2
            self.stdscr.addstr(y, 4, "Check camera connection and enable in raspi-config")
            
    def draw_agents(self, y, height, width):
        """Agent management with real API data"""
        self.stdscr.addstr(y, 2, "AI Agents", curses.A_BOLD)
        y += 2
        
        # Get agents from API
        self.agents_list = self.get_api_agents()
        
        if self.agents_list:
            # Header
            self.stdscr.addstr(y, 4, "Name", curses.A_UNDERLINE)
            self.stdscr.addstr(y, 25, "Type", curses.A_UNDERLINE)
            self.stdscr.addstr(y, 38, "Status", curses.A_UNDERLINE)
            self.stdscr.addstr(y, 50, "Actions", curses.A_UNDERLINE)
            y += 1
            
            for i, agent in enumerate(self.agents_list):
                name = agent.get('name', 'Unknown')[:18]
                agent_type = agent.get('type', 'unknown')[:10]
                status = agent.get('status', 'unknown')
                
                status_color = self.GREEN if status == 'active' else (self.YELLOW if status == 'idle' else self.RED)
                
                # Highlight selected agent
                if i == self.selected_agent:
                    self.stdscr.addstr(y, 2, ">", curses.A_BOLD)
                    self.stdscr.addstr(y, 4, name, curses.A_REVERSE)
                else:
                    self.stdscr.addstr(y, 4, name)
                self.stdscr.addstr(y, 25, agent_type)
                self.stdscr.addstr(y, 38, status, status_color)
                self.stdscr.addstr(y, 50, "[p]ause [r]esume", curses.A_DIM)
                y += 1
                
            y += 1
            self.stdscr.addstr(y, 4, f"Total: {len(self.agents_list)} agents | Up/Down to select")
            y += 2
        
        # NIS Protocol status
        self.stdscr.addstr(y, 2, "NIS Protocol", curses.A_BOLD)
        y += 1
        
        if HAS_REQUESTS:
            try:
                resp = requests.get("http://localhost:8080/health", timeout=2)
                data = resp.json()
                
                self.stdscr.addstr(y, 4, "Status:   ")
                self.stdscr.addstr(y, 14, "healthy", self.GREEN)
                y += 1
                self.stdscr.addstr(y, 4, f"Version:  {data.get('version', 'unknown')}")
                y += 1
                self.stdscr.addstr(y, 4, f"Routes:   {data.get('modular_routes', 0)}")
                y += 1
                self.stdscr.addstr(y, 4, f"Pattern:  {data.get('pattern', 'unknown')}")
                y += 1
            except:
                self.stdscr.addstr(y, 4, "Status:   ")
                self.stdscr.addstr(y, 14, "not responding", self.RED)
                y += 1
        else:
            self.stdscr.addstr(y, 4, "Install 'requests' for API access", self.YELLOW)
            
    def draw_ai_chat(self, y, height, width):
        """AI Chat interface - talk to the Agentic AI"""
        try:
            self.stdscr.addstr(y, 2, "Agentic AI Chat", curses.A_BOLD | self.CYAN)
            y += 1
            self.stdscr.addstr(y, 2, "Control your system with natural language", curses.A_DIM)
            y += 2
            
            # Quick commands
            self.stdscr.addstr(y, 2, "Quick Commands:", curses.A_UNDERLINE)
            y += 1
            quick_cmds = [
                "[1] system status", "[2] list services", "[3] temperature",
                "[4] list agents", "[5] cpu usage", "[6] help"
            ]
            for i, cmd in enumerate(quick_cmds):
                col = 4 + (i % 3) * 22
                row = y + (i // 3)
                self.stdscr.addstr(row, col, cmd, self.YELLOW)
            y += 3
            
            # Chat history
            self.stdscr.addstr(y, 2, "Chat:", curses.A_UNDERLINE)
            y += 1
            
            # Show last few messages
            max_history = min(height - y - 6, 10)
            history_to_show = self.chat_history[-max_history:] if self.chat_history else []
            
            for msg in history_to_show:
                role = msg.get('role', 'user')
                text = msg.get('text', '')[:width - 8]
                
                if role == 'user':
                    self.stdscr.addstr(y, 4, "> " + text, self.GREEN)
                else:
                    # Wrap long responses
                    lines = [text[i:i+width-6] for i in range(0, len(text), width-6)]
                    for line in lines[:3]:  # Max 3 lines per response
                        self.stdscr.addstr(y, 4, line, self.CYAN)
                        y += 1
                    if len(lines) > 3:
                        self.stdscr.addstr(y, 4, "...", self.CYAN)
                    y += 1
                    continue
                y += 1
            
            # Input prompt
            input_y = height - 4
            self.stdscr.addstr(input_y, 2, "-" * (width - 4))
            self.stdscr.addstr(input_y + 1, 2, "Ask AI: ", self.GREEN | curses.A_BOLD)
            self.stdscr.addstr(input_y + 1, 10, self.chat_input[:width - 14] + "_")
            self.stdscr.addstr(input_y + 2, 2, "Enter: Send | Esc: Clear | 1-6: Quick commands")
        except curses.error:
            pass
    
    def send_ai_chat(self, message):
        """Send message to Agentic AI and get response"""
        if not message.strip():
            return
        
        # Add user message to history
        self.chat_history.append({'role': 'user', 'text': message})
        
        if HAS_REQUESTS:
            try:
                import urllib.parse
                encoded = urllib.parse.quote(message)
                resp = requests.post(f"http://localhost:8080/v4/nis/chat?message={encoded}", timeout=10)
                data = resp.json()
                response = data.get('response', 'No response')
                self.chat_history.append({'role': 'ai', 'text': response})
            except Exception as e:
                self.chat_history.append({'role': 'ai', 'text': f'Error: {str(e)}'})
        else:
            self.chat_history.append({'role': 'ai', 'text': 'Install requests module for AI chat'})
        
        self.chat_input = ""
    
    def draw_system(self, y, height, width):
        """System information"""
        self.stdscr.addstr(y, 2, "System Information", curses.A_BOLD)
        y += 2
        
        info = [
            ("Kernel", subprocess.getoutput("uname -r")),
            ("Architecture", subprocess.getoutput("uname -m")),
            ("CPU", subprocess.getoutput("cat /proc/cpuinfo | grep 'Model' | head -1 | cut -d: -f2").strip()),
            ("Temperature", subprocess.getoutput("vcgencmd measure_temp 2>/dev/null || echo 'N/A'").replace("temp=", "")),
            ("Memory", subprocess.getoutput("free -h | awk '/^Mem:/ {print $3 \"/\" $2}'")),
            ("Disk", subprocess.getoutput("df -h / | awk 'NR==2 {print $3 \"/\" $2 \" (\" $5 \" used)\"}'")),
        ]
        
        for label, value in info:
            self.stdscr.addstr(y, 4, f"{label}: ")
            self.stdscr.addstr(y, 20, value[:width-25] if value else "N/A")
            y += 1
        
        y += 1
        self.stdscr.addstr(y, 2, "Network", curses.A_BOLD)
        y += 1
        
        ip = subprocess.getoutput("hostname -I | awk '{print $1}'")
        gateway = subprocess.getoutput("ip route | grep default | awk '{print $3}'")
        dns = subprocess.getoutput("cat /etc/resolv.conf | grep nameserver | head -1 | awk '{print $2}'")
        
        self.stdscr.addstr(y, 4, f"IP Address: {ip}")
        y += 1
        self.stdscr.addstr(y, 4, f"Gateway:    {gateway}")
        y += 1
        self.stdscr.addstr(y, 4, f"DNS:        {dns}")
        y += 2
        
        self.stdscr.addstr(y, 2, "Power Commands", curses.A_BOLD)
        y += 1
        self.stdscr.addstr(y, 4, "[r] Reboot system", self.YELLOW)
        y += 1
        self.stdscr.addstr(y, 4, "[p] Power off", self.RED)
        y += 1
        self.stdscr.addstr(y, 4, "[u] Update packages (apt upgrade)", self.GREEN)
        
    def draw_footer(self, height, width):
        """Draw footer with help"""
        try:
            footer = " Left/Right: Switch tabs | q: Quit | r: Refresh "
            self.stdscr.attron(curses.A_REVERSE)
            # Truncate footer if too wide
            display_footer = footer[:width-1].center(width-1)
            self.stdscr.addstr(height - 1, 0, display_footer)
            self.stdscr.attroff(curses.A_REVERSE)
        except curses.error:
            pass
    
    def safe_addstr(self, y, x, text, attr=0):
        """Safely add string, catching curses errors"""
        try:
            height, width = self.stdscr.getmaxyx()
            if y < height and x < width:
                # Truncate text if it would overflow
                max_len = width - x - 1
                if max_len > 0:
                    self.stdscr.addstr(y, x, text[:max_len], attr)
        except curses.error:
            pass
        
    def get_service_status(self, svc_type, name):
        """Get service status"""
        try:
            if svc_type == "systemd":
                result = subprocess.getoutput(f"systemctl is-active {name}")
                return result.strip()
            elif svc_type == "docker":
                result = subprocess.getoutput(f"docker inspect -f '{{{{.State.Status}}}}' {name} 2>/dev/null")
                return result.strip() if result else "not found"
        except:
            return "unknown"
            
    def handle_input(self):
        """Handle keyboard input"""
        try:
            key = self.stdscr.getch()
            
            if key == ord('q') or key == ord('Q'):
                self.running = False
            elif key == curses.KEY_LEFT:
                self.current_tab = (self.current_tab - 1) % len(self.tabs)
            elif key == curses.KEY_RIGHT:
                self.current_tab = (self.current_tab + 1) % len(self.tabs)
            elif key == ord('r'):
                pass  # Refresh (happens automatically)
            # CAN Bus tab commands
            elif key == ord('1') and self.current_tab == 2:
                self.set_can_interface("arduino")
            elif key == ord('2') and self.current_tab == 2:
                self.set_can_interface("longan")
            elif key == ord('3') and self.current_tab == 2:
                self.set_can_interface("socketcan")
            elif key == ord('0') and self.current_tab == 2:
                self.set_can_interface("none")
            elif key == ord('c') and self.current_tab == 2:
                self.can_connect()
            elif key == ord('d') and self.current_tab == 2:
                self.can_disconnect()
            elif key == ord('s') and self.current_tab == 2:
                self.can_send_test()
            # Camera tab commands
            elif key == ord('t') and self.current_tab == 3:
                self.test_camera()
            elif key == ord('s') and self.current_tab == 3:
                self.take_snapshot()
            elif key == ord('v') and self.current_tab == 3:
                self.open_video_stream()
            # Services tab commands
            elif key == curses.KEY_UP and self.current_tab == 1:
                self.selected_service = max(0, self.selected_service - 1)
            elif key == curses.KEY_DOWN and self.current_tab == 1:
                self.selected_service = min(len(self.services) - 1, self.selected_service + 1)
            elif key == ord('r') and self.current_tab == 1:
                self.restart_service_selected()
            elif key == ord('s') and self.current_tab == 1:
                self.stop_service(self.selected_service)
            elif key == ord('a') and self.current_tab == 1:
                self.start_service(self.selected_service)
            # AI Chat tab commands
            elif self.current_tab == 5:
                if key == 10 or key == curses.KEY_ENTER:  # Enter key
                    self.send_ai_chat(self.chat_input)
                elif key == 27:  # Escape
                    self.chat_input = ""
                elif key == curses.KEY_BACKSPACE or key == 127 or key == 8:
                    self.chat_input = self.chat_input[:-1]
                elif key == ord('1'):
                    self.send_ai_chat("system status")
                elif key == ord('2'):
                    self.send_ai_chat("list services")
                elif key == ord('3'):
                    self.send_ai_chat("temperature")
                elif key == ord('4'):
                    self.send_ai_chat("list agents")
                elif key == ord('5'):
                    self.send_ai_chat("cpu usage")
                elif key == ord('6'):
                    self.send_ai_chat("help")
                elif 32 <= key <= 126:  # Printable characters
                    self.chat_input += chr(key)
            # Agents tab commands
            elif key == curses.KEY_UP and self.current_tab == 4:
                self.selected_agent = max(0, self.selected_agent - 1)
            elif key == curses.KEY_DOWN and self.current_tab == 4:
                if self.agents_list:
                    self.selected_agent = min(len(self.agents_list) - 1, self.selected_agent + 1)
            elif key == ord('p') and self.current_tab == 4:
                self.control_agent('stop')
            elif key == ord('r') and self.current_tab == 4:
                self.control_agent('start')
            # System tab commands
            elif key == ord('r') and self.current_tab == 6:
                self.system_reboot()
            elif key == ord('p') and self.current_tab == 6:
                self.system_poweroff()
            elif key == ord('u') and self.current_tab == 6:
                self.system_update()
        except:
            pass
    
    def control_agent(self, action):
        """Control an agent via API"""
        if not self.agents_list or not HAS_REQUESTS:
            return
        agent = self.agents_list[self.selected_agent]
        agent_id = agent.get('id', '')
        if agent_id:
            try:
                requests.post(f"http://localhost:8080/v4/agents/{agent_id}/control",
                             json={"action": action}, timeout=5)
            except:
                pass
    
    def system_update(self):
        """Update the system"""
        curses.endwin()
        print("Updating system...")
        subprocess.run(["sudo", "apt", "update"])
        subprocess.run(["sudo", "apt", "upgrade", "-y"])
        print("Update complete. Press Enter to continue...")
        input()
        self.stdscr = curses.initscr()
            
    def can_connect(self):
        """Connect to CAN bus via API"""
        if HAS_REQUESTS:
            try:
                requests.post("http://localhost:8080/v4/can/connect", timeout=5)
            except:
                pass
                
    def can_disconnect(self):
        """Disconnect from CAN bus via API"""
        if HAS_REQUESTS:
            try:
                requests.post("http://localhost:8080/v4/can/disconnect", timeout=5)
            except:
                pass
                
    def can_send_test(self):
        """Send a test CAN message"""
        if HAS_REQUESTS:
            try:
                requests.post("http://localhost:8080/v4/can/send?msg_id=256&data=01020304", timeout=5)
            except:
                pass
                
    def take_snapshot(self):
        """Take a camera snapshot via direct command (most reliable on Pi)"""
        curses.endwin()
        
        # Use direct rpicam-still command - most reliable
        print("Taking snapshot...")
        result = subprocess.run(["rpicam-still", "-o", "/tmp/snapshot.jpg", "-t", "1000"], capture_output=True)
        if result.returncode == 0:
            print("Snapshot saved to /tmp/snapshot.jpg")
            # Try to open with image viewer
            subprocess.run(["xdg-open", "/tmp/snapshot.jpg"], 
                          start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            # Try libcamera-still as fallback
            result = subprocess.run(["libcamera-still", "-o", "/tmp/snapshot.jpg", "-t", "1000"], capture_output=True)
            if result.returncode == 0:
                print("Snapshot saved to /tmp/snapshot.jpg")
            else:
                print(f"Error: Camera not available or not configured")
        time.sleep(2)
        self.stdscr = curses.initscr()
        
    def restart_service_selected(self):
        """Restart the selected service"""
        svc = self.services[self.selected_service]
        if svc["type"] == "systemd":
            subprocess.run(["sudo", "systemctl", "restart", svc["name"]], capture_output=True)
        elif svc["type"] == "docker":
            subprocess.run(["docker", "restart", svc["name"]], capture_output=True)
    
    def stop_service(self, svc_index):
        """Stop a service"""
        svc = self.services[svc_index]
        if svc["type"] == "systemd":
            subprocess.run(["sudo", "systemctl", "stop", svc["name"]], capture_output=True)
        elif svc["type"] == "docker":
            subprocess.run(["docker", "stop", svc["name"]], capture_output=True)
    
    def start_service(self, svc_index):
        """Start a service"""
        svc = self.services[svc_index]
        if svc["type"] == "systemd":
            subprocess.run(["sudo", "systemctl", "start", svc["name"]], capture_output=True)
        elif svc["type"] == "docker":
            subprocess.run(["docker", "start", svc["name"]], capture_output=True)
        
    def system_reboot(self):
        """Reboot the system"""
        curses.endwin()
        print("Rebooting system...")
        subprocess.run(["sudo", "reboot"])
        
    def system_poweroff(self):
        """Power off the system"""
        curses.endwin()
        print("Powering off...")
        subprocess.run(["sudo", "poweroff"])
            
    def set_can_interface(self, interface):
        """Set CAN interface"""
        config_file = "/etc/neurolinux/can.conf"
        try:
            config = {
                "interface_type": interface,
                "arduino_port": "/dev/ttyACM0",
                "longan_port": "/dev/serial0",
                "socketcan_interface": "can0",
                "can_bitrate": 500000
            }
            with open(config_file, 'w') as f:
                json.dump(config, f, indent=2)
        except PermissionError:
            subprocess.run(["sudo", "bash", "-c", 
                          f"echo '{json.dumps(config)}' > {config_file}"])
                          
    def test_camera(self):
        """Test camera with preview"""
        curses.endwin()
        print("Opening camera preview for 5 seconds...")
        result = subprocess.run(["rpicam-hello", "-t", "5000"], capture_output=True)
        if result.returncode != 0:
            print(f"Camera test failed: {result.stderr.decode() if result.stderr else 'Unknown error'}")
            time.sleep(2)
        self.stdscr = curses.initscr()
    
    def start_video_stream(self):
        """Start video streaming via API"""
        if HAS_REQUESTS:
            try:
                requests.post("http://localhost:8080/v4/camera/stream/start", timeout=5)
            except:
                pass
    
    def open_video_stream(self):
        """Open video stream in browser"""
        curses.endwin()
        stream_url = "http://localhost:8080/v4/camera/stream"
        print(f"Opening video stream: {stream_url}")
        # Try to open in browser
        try:
            subprocess.run(["chromium-browser", "--new-window", stream_url], 
                          start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except:
            try:
                subprocess.run(["firefox", stream_url], 
                              start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except:
                print(f"Could not open browser. Stream available at: {stream_url}")
                time.sleep(2)
        self.stdscr = curses.initscr()


def main(stdscr):
    panel = NeuroLinuxPanel(stdscr)
    panel.run()


def simple_status():
    """Simple text-based status when curses fails"""
    print("\n" + "="*50)
    print("  NeuroLinux System Status")
    print("="*50 + "\n")
    
    # System info
    print("SYSTEM:")
    print(f"  Hostname:    {subprocess.getoutput('hostname')}")
    print(f"  Uptime:      {subprocess.getoutput('uptime -p')}")
    print(f"  Memory:      {subprocess.getoutput('free -h | awk \"/^Mem:/ {print $3\\\"/\\\"$2}\"')}")
    print(f"  Disk:        {subprocess.getoutput('df -h / | awk \"NR==2 {print $3\\\"/\\\"$2}\"')}")
    print(f"  Temperature: {subprocess.getoutput('vcgencmd measure_temp 2>/dev/null || echo N/A')}")
    print()
    
    # Services
    print("SERVICES:")
    services = ["neurohub-ui", "neurolinux-metrics", "docker"]
    for svc in services:
        status = subprocess.getoutput(f"systemctl is-active {svc}")
        symbol = "✓" if status == "active" else "✗"
        print(f"  {symbol} {svc}: {status}")
    print()
    
    # Docker
    print("DOCKER:")
    containers = subprocess.getoutput("docker ps --format '  {{.Names}}: {{.Status}}' 2>/dev/null")
    print(containers if containers else "  No containers running")
    print()
    
    # Hardware
    print("HARDWARE:")
    arduino = "✓ Connected" if os.path.exists("/dev/ttyACM0") else "✗ Not found"
    camera = "✓ Detected" if os.path.exists("/dev/video0") else "✗ Not found"
    print(f"  Arduino CAN: {arduino}")
    print(f"  Camera:      {camera}")
    print()
    
    # API check
    if HAS_REQUESTS:
        try:
            resp = requests.get("http://localhost:8080/v4/system/metrics", timeout=2)
            data = resp.json()
            print("METRICS (live):")
            print(f"  CPU:    {data.get('cpu_usage', 0):.1f}%")
            print(f"  Memory: {data.get('memory_usage', 0):.1f}%")
            print(f"  Disk:   {data.get('disk_usage', 0):.1f}%")
            print(f"  Temp:   {data.get('temperature', 0):.1f}°C")
            print(f"  Agents: {data.get('active_agents', 0)}/{data.get('total_agents', 0)} active")
        except:
            print("METRICS: API not responding")
    print()
    print("="*50)
    
    # Interactive AI mode
    print("\nAgentic AI Commands (type 'exit' to quit):")
    print("  Try: 'system status', 'list services', 'help', 'run command uptime'\n")
    
    while True:
        try:
            cmd = input("AI> ").strip()
            if cmd.lower() in ['exit', 'quit', 'q']:
                break
            if not cmd:
                continue
            
            if HAS_REQUESTS:
                import urllib.parse
                encoded = urllib.parse.quote(cmd)
                resp = requests.post(f"http://localhost:8080/v4/nis/chat?message={encoded}", timeout=15)
                data = resp.json()
                print(data.get('response', 'No response'))
                print()
            else:
                print("Install 'requests' module for AI commands")
                break
        except KeyboardInterrupt:
            print("\nExiting...")
            break
        except EOFError:
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    print("\n  NeuroLinux Control Panel")
    print("  ========================\n")
    
    # Check if we have a proper terminal
    if not sys.stdout.isatty():
        print("No TTY detected, showing simple status...")
        simple_status()
        sys.exit(0)
    
    # Check TERM environment variable
    term = os.environ.get('TERM', '')
    if not term or term == 'dumb':
        print("No TERM set, showing simple status...")
        simple_status()
        sys.exit(0)
    
    # Try curses mode
    try:
        # Test if curses can initialize
        import curses
        curses.wrapper(main)
    except KeyboardInterrupt:
        print("\nExiting...")
    except curses.error as e:
        print(f"Curses error: {e}")
        print("Falling back to simple status...\n")
        simple_status()
    except Exception as e:
        print(f"Error: {e}")
        print("Falling back to simple status...\n")
        simple_status()
