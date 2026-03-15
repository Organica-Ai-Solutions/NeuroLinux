#!/usr/bin/env python3
"""
verify_pi_v3.py — Run this after Pi boots to confirm all services are live.
Usage: python verify_pi_v3.py [PI_IP]
Default PI_IP: neurolinux-pi.local
"""
import sys, socket, urllib.request, urllib.error, json, time

PI_IP = sys.argv[1] if len(sys.argv) > 1 else "neurolinux-pi.local"

CHECKS = [
    ("NeuroHub UI",      f"http://{PI_IP}:3000",            3000),
    ("NIS Protocol",     f"http://{PI_IP}:8000/health",     8000),
    ("Agent Gateway",    f"http://{PI_IP}:8085/health",     8085),
    ("NeuroLinux Core",  f"http://{PI_IP}:8080/health",     8080),
]

GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

def check(label, url, port, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            body = r.read(200).decode("utf-8", errors="ignore")
            return True, f"HTTP {r.status}"
    except urllib.error.HTTPError as e:
        return True, f"HTTP {e.code}"  # service is up, just non-200
    except Exception as e:
        return False, str(e)[:60]

def test_agentic_ws(pi_ip):
    """Quick WebSocket handshake test to /ws/agentic"""
    import socket, base64, hashlib, os
    try:
        key = base64.b64encode(os.urandom(16)).decode()
        sock = socket.create_connection((pi_ip, 8000), timeout=5)
        handshake = (
            f"GET /ws/agentic HTTP/1.1\r\n"
            f"Host: {pi_ip}:8000\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        sock.sendall(handshake.encode())
        resp = sock.recv(512).decode("utf-8", errors="ignore")
        sock.close()
        return "101" in resp, resp.split("\r\n")[0]
    except Exception as e:
        return False, str(e)[:60]

def test_arm_ping(pi_ip):
    """Hit NIS /arm/status to see if xArm is reachable"""
    try:
        with urllib.request.urlopen(f"http://{pi_ip}:8000/arm/status", timeout=5) as r:
            data = json.loads(r.read())
            connected = data.get("connected", data.get("status", "unknown"))
            return True, f"connected={connected}"
    except urllib.error.HTTPError as e:
        body = e.read(200).decode("utf-8", errors="ignore")
        return True, f"HTTP {e.code}: {body[:40]}"
    except Exception as e:
        return False, str(e)[:60]

print(f"\n{BOLD}{'═'*55}{RESET}")
print(f"{BOLD}  NeuroLinux v3 — Pi Verification  ({PI_IP}){RESET}")
print(f"{BOLD}{'═'*55}{RESET}\n")

all_ok = True
for label, url, port in CHECKS:
    ok, detail = check(label, url, port)
    sym  = f"{GREEN}✅{RESET}" if ok else f"{RED}❌{RESET}"
    col  = GREEN if ok else RED
    print(f"  {sym}  {col}{label:<20}{RESET}  :{port}  {YELLOW}{detail}{RESET}")
    if not ok:
        all_ok = False

print()

# WebSocket agentic
ws_ok, ws_detail = test_agentic_ws(PI_IP)
sym = f"{GREEN}✅{RESET}" if ws_ok else f"{RED}❌{RESET}"
col = GREEN if ws_ok else RED
print(f"  {sym}  {col}{'WS /ws/agentic':<20}{RESET}  :8000  {YELLOW}{ws_detail}{RESET}")

# xArm
arm_ok, arm_detail = test_arm_ping(PI_IP)
sym = f"{GREEN}✅{RESET}" if arm_ok else f"{YELLOW}⚠{RESET}"
col = GREEN if arm_ok else YELLOW
print(f"  {sym}  {col}{'xArm /arm/status':<20}{RESET}  :8000  {YELLOW}{arm_detail}{RESET}")

print()
if all_ok:
    print(f"{GREEN}{BOLD}  🚀 All core services UP — ready for Cosmos Cookoff!{RESET}")
    print(f"\n  Next: python test_arm_now.py {PI_IP}")
else:
    print(f"{RED}{BOLD}  ⚠  Some services down — check Pi logs:{RESET}")
    print(f"  ssh neuro@{PI_IP}")
    print(f"  sudo journalctl -u nis-protocol -u neurohub-ui -u neurolinux-agent -n 50")
print(f"\n{BOLD}{'═'*55}{RESET}\n")
