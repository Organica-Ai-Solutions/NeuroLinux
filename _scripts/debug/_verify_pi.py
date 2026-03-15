"""
Quick Pi health check — run after SSH restart.
python C:\\Users\\DiegoTorres\\Desktop\\_verify_pi.py
"""
import urllib.request, json, time

NIS   = 'http://192.168.1.163:8000'
AGENT = 'http://192.168.1.163:8085'
DASH  = 'http://192.168.1.163:3000'

def check(url, label):
    try:
        resp = urllib.request.urlopen(url + '/health', timeout=5)
        d = json.loads(resp.read())
        print(f"  {label}: UP  — {d.get('status','?')} v{d.get('version','?')}")
        return True
    except Exception as e:
        print(f"  {label}: DOWN — {e}")
        return False

def check_dash(url, label):
    try:
        resp = urllib.request.urlopen(url, timeout=5)
        print(f"  {label}: UP  — HTTP {resp.status}")
        return True
    except Exception as e:
        print(f"  {label}: DOWN — {e}")
        return False

print("=== Pi Health Check ===")
nis   = check(NIS,   'NIS   (8000)')
agent = check(AGENT, 'Agent (8085)')
dash  = check_dash(DASH, 'Dash  (3000)')

if nis:
    print("\n--- NIS key endpoints ---")
    for ep in ['/health', '/agents/list', '/devices', '/system/metrics', '/chat']:
        try:
            r = urllib.request.urlopen(NIS + ep, timeout=4)
            print(f"  {ep}: {r.status}")
        except Exception as e:
            print(f"  {ep}: ERROR — {e}")

print(f"\nDashboard: {DASH}")
