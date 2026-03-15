"""
╔══════════════════════════════════════════════════════════════════════════════╗
║          COSMOS COOKOFF — WINDOWS COMMAND CENTER (Alienware Edition)         ║
║  Live GPU monitor · Log tails · Deadline countdown · SSH remote commands     ║
╚══════════════════════════════════════════════════════════════════════════════╝

Usage:
    pip install paramiko rich
    python cookoff_command_center.py

SSH config (~/.ssh/config) must have a host alias — see WINDOWS_SETUP.md
"""

import os
import sys
import time
import threading
import subprocess
from datetime import datetime, timedelta
from collections import deque

try:
    import paramiko
except ImportError:
    print("Missing: pip install paramiko rich")
    sys.exit(1)

try:
    from rich.console import Console
    from rich.layout import Layout
    from rich.live import Live
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text
    from rich.columns import Columns
    from rich.progress import BarColumn, Progress, TextColumn
    from rich import box
except ImportError:
    print("Missing: pip install rich")
    sys.exit(1)

# ── Configuration ─────────────────────────────────────────────────────────────
SSH_HOST     = "neurolinux"          # SSH config alias (or IP)
SSH_USER     = "neurolinux"          # Username on Pi / H100 box
SSH_KEY      = os.path.expanduser(r"~\.ssh\id_ed25519")
SSH_PASSWORD = "neurolinux"          # Fallback password if no key
SSH_PORT     = 22

NIS_URL      = "http://192.168.1.160:8000"
AGENT_URL    = "http://192.168.1.163:8085"

# Cookoff deadline — set to your actual deadline
DEADLINE     = datetime(2026, 3, 1, 0, 0, 0)

REFRESH_SEC  = 3      # How often to poll GPU / logs
LOG_LINES    = 18     # Lines shown in log tail
MAX_LOG_BUF  = 200    # Max lines kept in memory

# ── State ─────────────────────────────────────────────────────────────────────
console = Console()

_gpu_data   = {}          # Latest GPU stats dict
_agent_data = {}          # Latest agent health dict
_nis_data   = {}          # Latest NIS health dict
_log_buf    = deque(maxlen=MAX_LOG_BUF)
_cmd_log    = deque(maxlen=50)
_ssh_conn   = None
_ssh_lock   = threading.Lock()
_running    = True
_last_err   = ""

# ── SSH helpers ───────────────────────────────────────────────────────────────
def get_ssh() -> paramiko.SSHClient:
    global _ssh_conn
    with _ssh_lock:
        if _ssh_conn:
            try:
                _ssh_conn.exec_command("echo ok", timeout=3)
                return _ssh_conn
            except Exception:
                _ssh_conn = None
        c = paramiko.SSHClient()
        c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        kwargs = dict(hostname=SSH_HOST, username=SSH_USER, port=SSH_PORT, timeout=8)
        if os.path.exists(SSH_KEY):
            kwargs["key_filename"] = SSH_KEY
        else:
            kwargs["password"] = SSH_PASSWORD
        c.connect(**kwargs)
        _ssh_conn = c
        return c


def ssh_run(cmd: str, timeout: int = 10) -> str:
    try:
        c = get_ssh()
        _, out, err = c.exec_command(cmd, timeout=timeout)
        return out.read().decode().strip() or err.read().decode().strip()
    except Exception as e:
        global _last_err
        _last_err = str(e)
        return f"[SSH ERROR] {e}"


# ── GPU polling ───────────────────────────────────────────────────────────────
GPU_CMD = (
    "nvidia-smi --query-gpu="
    "name,utilization.gpu,utilization.memory,"
    "memory.used,memory.total,temperature.gpu,"
    "power.draw,power.limit,clocks.current.sm,fan.speed "
    "--format=csv,noheader,nounits 2>/dev/null || "
    "echo 'NO_GPU'"
)

def poll_gpu():
    global _gpu_data
    while _running:
        raw = ssh_run(GPU_CMD, timeout=8)
        if raw and "NO_GPU" not in raw and "SSH ERROR" not in raw:
            parts = [p.strip() for p in raw.split(",")]
            if len(parts) >= 10:
                try:
                    _gpu_data = {
                        "name":      parts[0],
                        "gpu_util":  int(parts[1]),
                        "mem_util":  int(parts[2]),
                        "mem_used":  int(parts[3]),
                        "mem_total": int(parts[4]),
                        "temp":      int(parts[5]),
                        "power":     float(parts[6]),
                        "power_lim": float(parts[7]),
                        "sm_clock":  int(parts[8]),
                        "fan":       parts[9],
                        "ts":        datetime.now(),
                    }
                except Exception:
                    pass
        time.sleep(REFRESH_SEC)


# ── Agent / NIS health polling ────────────────────────────────────────────────
def poll_services():
    global _agent_data, _nis_data
    import urllib.request, json
    while _running:
        # Agent health
        try:
            r = urllib.request.urlopen(f"{AGENT_URL}/health", timeout=4)
            _agent_data = json.loads(r.read())
        except Exception as e:
            _agent_data = {"status": "unreachable", "error": str(e)}

        # NIS health
        try:
            r = urllib.request.urlopen(f"{NIS_URL}/health", timeout=4)
            _nis_data = json.loads(r.read())
        except Exception as e:
            _nis_data = {"status": "unreachable", "error": str(e)}

        time.sleep(REFRESH_SEC * 2)


# ── Log tail polling ──────────────────────────────────────────────────────────
LOG_CMD = (
    "journalctl -u neurolinux-agent -n 40 --no-pager -o short-iso 2>/dev/null | tail -40"
)

def poll_logs():
    while _running:
        raw = ssh_run(LOG_CMD, timeout=10)
        if raw and "SSH ERROR" not in raw:
            lines = raw.splitlines()
            for line in lines:
                if line not in _log_buf:
                    _log_buf.append(line)
        time.sleep(REFRESH_SEC + 1)


# ── Deadline countdown ────────────────────────────────────────────────────────
def deadline_text() -> Text:
    now  = datetime.now()
    diff = DEADLINE - now
    if diff.total_seconds() <= 0:
        return Text("⏰ DEADLINE PASSED", style="bold red")
    days    = diff.days
    hours   = diff.seconds // 3600
    minutes = (diff.seconds % 3600) // 60
    seconds = diff.seconds % 60
    t = Text()
    t.append(f"{days}d ", style="bold cyan")
    t.append(f"{hours:02d}h ", style="bold yellow")
    t.append(f"{minutes:02d}m ", style="bold green")
    t.append(f"{seconds:02d}s", style="bold white")
    urgency = "red" if days < 1 else "yellow" if days < 3 else "green"
    t.stylize(urgency)
    return t


# ── Render helpers ────────────────────────────────────────────────────────────
def bar(val: int, total: int = 100, width: int = 20) -> str:
    filled = int((val / max(total, 1)) * width)
    return "█" * filled + "░" * (width - filled)


def color_pct(val: int) -> str:
    if val >= 90: return "red"
    if val >= 70: return "yellow"
    return "green"


def render_gpu() -> Panel:
    g = _gpu_data
    if not g:
        return Panel("[dim]Waiting for GPU data…[/dim]", title="🖥  GPU", border_style="dim")

    t = Table(box=None, show_header=False, padding=(0, 1))
    t.add_column("Key",   style="dim", width=14)
    t.add_column("Bar",   width=22)
    t.add_column("Value", justify="right", width=14)

    gu = g["gpu_util"]
    mu = int(g["mem_used"] / g["mem_total"] * 100)
    pw = int(g["power"] / max(g["power_lim"], 1) * 100)
    tmp = g["temp"]

    t.add_row("GPU Util",  f"[{color_pct(gu)}]{bar(gu)}[/]",  f"[bold {color_pct(gu)}]{gu}%[/]")
    t.add_row("VRAM",      f"[{color_pct(mu)}]{bar(mu)}[/]",  f"[bold]{g['mem_used']}[/] / {g['mem_total']} MB")
    t.add_row("Power",     f"[{color_pct(pw)}]{bar(pw)}[/]",  f"[bold]{g['power']:.0f}[/] / {g['power_lim']:.0f} W")
    t.add_row("Temp",      f"[{'red' if tmp>80 else 'yellow' if tmp>65 else 'green'}]{bar(tmp, 100)}[/]",
                           f"[bold {'red' if tmp>80 else 'yellow' if tmp>65 else 'green'}]{tmp}°C[/]")
    t.add_row("SM Clock",  "", f"[cyan]{g['sm_clock']} MHz[/]")
    t.add_row("Fan",       "", f"[dim]{g['fan']}%[/]")
    t.add_row("Updated",   "", f"[dim]{g['ts'].strftime('%H:%M:%S')}[/]")

    return Panel(t, title=f"🖥  {g['name']}", border_style="cyan", padding=(0, 1))


def render_services() -> Panel:
    t = Table(box=None, show_header=False, padding=(0, 1))
    t.add_column("Svc",    style="dim", width=10)
    t.add_column("Status", width=12)
    t.add_column("Detail", width=30)

    # Agent
    a = _agent_data
    a_ok = a.get("status") == "ok"
    t.add_row(
        "Agent",
        f"[{'green' if a_ok else 'red'}]{'● online' if a_ok else '○ offline'}[/]",
        f"[dim]v{a.get('version','?')} · {a.get('hostname','?')}[/]" if a_ok else f"[dim red]{a.get('error','?')[:28]}[/]"
    )

    # NIS
    n = _nis_data
    n_ok = n.get("status") == "healthy"
    t.add_row(
        "NIS",
        f"[{'green' if n_ok else 'red'}]{'● healthy' if n_ok else '○ down'}[/]",
        f"[dim]v{n.get('version','?')} · {n.get('modular_routes','?')} routes[/]" if n_ok else f"[dim red]{n.get('error','?')[:28]}[/]"
    )

    # SSH
    ssh_ok = _ssh_conn is not None
    t.add_row(
        "SSH",
        f"[{'green' if ssh_ok else 'yellow'}]{'● connected' if ssh_ok else '○ idle'}[/]",
        f"[dim]{SSH_HOST}:{SSH_PORT}[/]"
    )

    return Panel(t, title="📡 Services", border_style="blue", padding=(0, 1))


def render_deadline() -> Panel:
    t = Text()
    t.append("⏳ Cookoff Deadline  ", style="bold dim")
    t.append_text(deadline_text())
    t.append(f"\n   Target: {DEADLINE.strftime('%b %d %Y %H:%M')}", style="dim")
    return Panel(t, title="🏁 Countdown", border_style="magenta", padding=(0, 1))


def render_logs() -> Panel:
    lines = list(_log_buf)[-LOG_LINES:]
    text = Text()
    for line in lines:
        if "ERROR" in line or "error" in line:
            text.append(line + "\n", style="red")
        elif "WARNING" in line or "warn" in line:
            text.append(line + "\n", style="yellow")
        elif "INFO" in line:
            text.append(line + "\n", style="dim")
        else:
            text.append(line + "\n", style="dim white")
    if not lines:
        text.append("[dim]Waiting for logs…[/dim]")
    return Panel(text, title="📋 Agent Log (live tail)", border_style="green", padding=(0, 1))


def render_cmd_log() -> Panel:
    lines = list(_cmd_log)[-8:]
    text = Text()
    for ts, cmd, result in lines:
        text.append(f"[{ts}] ", style="dim")
        text.append(f"$ {cmd}\n", style="bold cyan")
        text.append(f"  {result[:80]}\n", style="dim")
    if not lines:
        text.append("[dim]No commands run yet. Use the menu below.[/dim]")
    return Panel(text, title="💻 Command Output", border_style="yellow", padding=(0, 1))


def render_header() -> Panel:
    t = Text()
    t.append("🌌 COSMOS COOKOFF ", style="bold magenta")
    t.append("COMMAND CENTER", style="bold white")
    t.append("  |  ", style="dim")
    t.append(f"Alienware → {SSH_HOST}", style="cyan")
    t.append("  |  ", style="dim")
    t.append(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), style="dim")
    if _last_err:
        t.append(f"  ⚠ {_last_err[:50]}", style="dim red")
    return Panel(t, border_style="magenta", padding=(0, 1))


def render_menu() -> Panel:
    cmds = [
        ("[1]", "GPU full",         "nvidia-smi"),
        ("[2]", "Agent status",     "curl agent /health"),
        ("[3]", "Restart agent",    "systemctl restart"),
        ("[4]", "Cookoff status",   "curl /cookoff/status"),
        ("[5]", "Tail camera log",  "journalctl camera"),
        ("[6]", "Disk usage",       "df -h /"),
        ("[7]", "CPU/Mem",          "top snapshot"),
        ("[8]", "NIS probe",        "curl NIS /health"),
        ("[9]", "Custom SSH cmd",   "type your own"),
        ("[Q]", "Quit",             "exit"),
    ]
    t = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    t.add_column("Key",  style="bold yellow", width=5)
    t.add_column("Name", style="bold", width=16)
    t.add_column("Desc", style="dim", width=20)
    for key, name, desc in cmds:
        t.add_row(key, name, desc)
    return Panel(t, title="⌨  Quick Commands", border_style="yellow", padding=(0, 1))


# ── Layout builder ────────────────────────────────────────────────────────────
def build_layout() -> Layout:
    layout = Layout()
    layout.split_column(
        Layout(name="header",   size=3),
        Layout(name="top",      size=14),
        Layout(name="middle",   size=22),
        Layout(name="bottom",   size=12),
    )
    layout["top"].split_row(
        Layout(name="gpu",      ratio=2),
        Layout(name="right_top", ratio=1),
    )
    layout["right_top"].split_column(
        Layout(name="services", ratio=1),
        Layout(name="deadline", ratio=1),
    )
    layout["middle"].split_row(
        Layout(name="logs",     ratio=2),
        Layout(name="cmdlog",   ratio=1),
    )
    layout["bottom"].split_row(
        Layout(name="menu",     ratio=1),
    )
    return layout


def update_layout(layout: Layout):
    layout["header"].update(render_header())
    layout["gpu"].update(render_gpu())
    layout["services"].update(render_services())
    layout["deadline"].update(render_deadline())
    layout["logs"].update(render_logs())
    layout["cmdlog"].update(render_cmd_log())
    layout["menu"].update(render_menu())


# ── Command dispatch ──────────────────────────────────────────────────────────
QUICK_CMDS = {
    "1": ("nvidia-smi",                                                              "GPU full"),
    "2": (f"curl -s {AGENT_URL}/health",                                             "Agent health"),
    "3": ("sudo systemctl restart neurolinux-agent && echo restarted",               "Restart agent"),
    "4": (f"curl -s {AGENT_URL}/cookoff/status",                                     "Cookoff status"),
    "5": ("journalctl -u neurolinux-camera -n 30 --no-pager",                        "Camera log"),
    "6": ("df -h /",                                                                  "Disk usage"),
    "7": ("top -bn1 | head -20",                                                      "CPU/Mem"),
    "8": (f"curl -s {NIS_URL}/health",                                               "NIS health"),
}


def run_quick(key: str):
    if key not in QUICK_CMDS:
        return
    cmd, label = QUICK_CMDS[key]
    ts = datetime.now().strftime("%H:%M:%S")
    result = ssh_run(cmd, timeout=15)
    _cmd_log.append((ts, label, result[:200]))


def run_custom(cmd: str):
    ts = datetime.now().strftime("%H:%M:%S")
    result = ssh_run(cmd, timeout=20)
    _cmd_log.append((ts, cmd, result[:200]))


# ── Input thread ──────────────────────────────────────────────────────────────
def input_thread():
    global _running
    while _running:
        try:
            key = input().strip().lower()
            if key == "q":
                _running = False
                break
            elif key in QUICK_CMDS:
                run_quick(key)
            elif key == "9":
                console.print("[yellow]Enter SSH command:[/yellow] ", end="")
                cmd = input().strip()
                if cmd:
                    run_custom(cmd)
        except (EOFError, KeyboardInterrupt):
            _running = False
            break


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    global _running

    console.print(Panel(
        "[bold magenta]🌌 Cosmos Cookoff Command Center[/bold magenta]\n"
        "[dim]Starting background threads…[/dim]",
        border_style="magenta"
    ))

    # Start background threads
    threads = [
        threading.Thread(target=poll_gpu,      daemon=True, name="gpu-poll"),
        threading.Thread(target=poll_services, daemon=True, name="svc-poll"),
        threading.Thread(target=poll_logs,     daemon=True, name="log-poll"),
        threading.Thread(target=input_thread,  daemon=True, name="input"),
    ]
    for t in threads:
        t.start()

    # Initial SSH connection attempt
    try:
        get_ssh()
        console.print(f"[green]✓ SSH connected to {SSH_HOST}[/green]")
    except Exception as e:
        console.print(f"[yellow]⚠ SSH not yet connected: {e}[/yellow]")

    time.sleep(1)

    layout = build_layout()

    try:
        with Live(layout, refresh_per_second=1, screen=True, console=console) as live:
            while _running:
                update_layout(layout)
                live.update(layout)
                time.sleep(1)
    except KeyboardInterrupt:
        _running = False

    console.print("[dim]Command center stopped.[/dim]")


if __name__ == "__main__":
    main()
