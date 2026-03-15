"""Test H100 connectivity via Brev SSH tunnel."""
import subprocess, socket, requests, time, sys

print("=== H100 CONNECTIVITY TEST ===\n")

# 1. Check cloudflared
cf = r"C:\Program Files (x86)\cloudflared\cloudflared.exe"
import os
print(f"cloudflared: {'FOUND' if os.path.exists(cf) else 'MISSING'}")
print(f"brev.pem:    {'FOUND' if os.path.exists(r'C:\Users\DiegoTorres\.brev\brev.pem') else 'MISSING'}")

# 2. Check if SSH tunnel is already open
def port_open(port, host='127.0.0.1', t=2):
    try:
        s = socket.socket(); s.settimeout(t); s.connect((host, port)); s.close(); return True
    except: return False

print(f"\nSSH tunnel ports:")
for port in [8100, 8200, 8300, 8400]:
    status = "OPEN (tunnel established)" if port_open(port) else "CLOSED (tunnel not connected)"
    print(f"  localhost:{port}: {status}")

# 3. Test cloudflared access
print("\nTesting cloudflared access to Brev host...")
try:
    result = subprocess.run(
        [cf, "access", "curl", "--hostname", "ssh-host-2mp4csy7w.brevlab.com", "/health"],
        capture_output=True, text=True, timeout=15
    )
    print(f"cloudflared curl: returncode={result.returncode}")
    print(f"  stdout: {result.stdout[:200]}")
    print(f"  stderr: {result.stderr[:200]}")
except subprocess.TimeoutExpired:
    print("cloudflared test: TIMEOUT (instance may be sleeping)")
except Exception as e:
    print(f"cloudflared test: ERROR - {e}")

# 4. Try starting the tunnel manually
print("\nAttempting SSH tunnel connection (10s timeout)...")
try:
    ssh_cmd = [
        "ssh", "-o", "ConnectTimeout=10", "-o", "StrictHostKeyChecking=no",
        "-o", "BatchMode=yes",
        "-L", "8100:localhost:8100",
        "-N", "awesome-gpu-name"
    ]
    result = subprocess.run(ssh_cmd, capture_output=True, text=True, timeout=15)
    print(f"SSH: returncode={result.returncode}")
    print(f"  stdout: {result.stdout[:200]}")
    print(f"  stderr: {result.stderr[:200]}")
except subprocess.TimeoutExpired:
    print("SSH: TIMEOUT - still trying to connect...")
    # This is actually OK, means cloudflared is negotiating
except Exception as e:
    print(f"SSH: ERROR - {e}")

# 5. Check tunnel again
print("\nSSH tunnel ports after attempt:")
for port in [8100, 8200]:
    status = "OPEN" if port_open(port) else "CLOSED"
    print(f"  localhost:{port}: {status}")

print("\nSUMMARY:")
if port_open(8100):
    print("H100 tunnel: CONNECTED - run relay and demo scripts")
else:
    print("H100 tunnel: NOT CONNECTED")
    print("  Options:")
    print("  1. Start your Brev H100 instance at https://app.brev.dev")
    print("  2. Then run: ssh -N awesome-gpu-name  (in a new terminal)")
    print("  3. Then run: python relay_h100_updated.py")
    print("  4. Demo will use Cosmos Reason2 instead of fallback mode")
