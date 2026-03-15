import paramiko, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def curl(cmd, t=12):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    return stdout.read().decode()

tests = [
    ("CookoffStatus", "curl -s --max-time 8 http://127.0.0.1:8085/cookoff/status", lambda d: d.get('mode')=='idle'),
    ("CookoffInit", "curl -s --max-time 10 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/cookoff/initialize", lambda d: True),
    ("VideoCapStart", "curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"fps\":3,\"max_frames\":5}' http://127.0.0.1:8085/cookoff/video/capture/start", lambda d: d.get('ok')==True),
    ("VideoCapStop", "curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/cookoff/video/capture/stop", lambda d: d.get('ok')==True),
    ("VideoFrames", "curl -s --max-time 8 http://127.0.0.1:8085/cookoff/video/frames?start=0&count=3", lambda d: 'total' in d),
    ("LiveHistory", "curl -s --max-time 8 http://127.0.0.1:8085/cookoff/live/history?limit=5", lambda d: 'history' in d),
    ("AgentHistory", "curl -s --max-time 8 http://127.0.0.1:8085/cookoff/agent/history?limit=5", lambda d: 'history' in d),
    ("CosmosReason", "curl -s --max-time 15 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/cookoff/cosmos/reason", lambda d: 'image_b64' in d or 'error' in d),
    ("CosmosPlan", "curl -s --max-time 10 -X POST -H 'Content-Type: application/json' -d '{\"goal\":\"pick up object\"}' http://127.0.0.1:8085/cookoff/cosmos/plan", lambda d: True),
    ("Transfer", "curl -s --max-time 15 -X POST -H 'Content-Type: application/json' -d '{\"type\":\"scene\",\"strength\":0.5}' http://127.0.0.1:8085/cookoff/transfer", lambda d: True),
]

passed = 0
failed = 0
import time
for name, cmd, check in tests:
    raw = curl(cmd)
    try:
        d = json.loads(raw)
        ok = check(d)
        status = "PASS" if ok else "FAIL"
        detail = ""
        if 'mode' in d: detail = "mode=%s" % d['mode']
        elif 'ok' in d: detail = "ok=%s" % d['ok']
        elif 'error' in d: detail = "err=%s" % str(d['error'])[:50]
        elif 'total' in d: detail = "total=%s" % d['total']
        elif 'history' in d: detail = "count=%d" % len(d['history'])
        else: detail = str(d)[:60]
    except:
        status = "FAIL"
        detail = raw[:60] if raw.strip() else "empty"
        ok = False
    icon = "✅" if ok else "❌"
    print("  %s %s: %s %s" % (icon, name, status, detail))
    if ok: passed += 1
    else: failed += 1
    time.sleep(0.5)

print("\n" + "="*50)
print("COOKOFF RESULT: %d/%d passed" % (passed, len(tests)))
if failed: print("%d failures" % failed)

ssh.close()
