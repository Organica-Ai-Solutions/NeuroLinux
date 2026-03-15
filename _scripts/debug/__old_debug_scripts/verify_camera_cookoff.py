import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def curl(cmd, t=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    out = stdout.read().decode()
    err = stderr.read().decode()
    return out, err

# 1. Check camera
print("=== Camera Status ===")
out, _ = curl("curl -s --max-time 5 http://127.0.0.1:8085/camera/info")
print("Camera:", out[:150])

# 2. Check camera proxy port
out, _ = curl("ss -tlnp | grep 8009")
print("Port 8009:", out.strip() or "NOT LISTENING")

# 3. Try capture via agent
out, _ = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/cookoff/cosmos/reason")
try:
    d = json.loads(out)
    if d.get('error'):
        print("Cosmos reason error:", d['error'])
    elif d.get('image_b64'):
        print("Cosmos reason: got frame (%d chars)" % len(d['image_b64']))
    else:
        print("Cosmos reason:", str(d)[:120])
except:
    print("Cosmos reason raw:", out[:120])

# 4. Retry video capture with delay
print("\n=== Video Capture Retry ===")
out, err = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"fps\":1,\"max_frames\":3}' http://127.0.0.1:8085/cookoff/video/capture/start")
print("Start:", out[:100], err[:50] if err else "")

time.sleep(4)  # Wait for 3 frames at 1fps + buffer

out, err = curl("curl -s --max-time 10 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/cookoff/video/capture/stop")
print("Stop:", out[:100], err[:50] if err else "")

time.sleep(1)
out, _ = curl("curl -s --max-time 5 http://127.0.0.1:8085/cookoff/status")
try:
    d = json.loads(out)
    print("Status: mode=%s frames=%d capture_active=%s" % (d['mode'], d['video_frames'], d['video_capture_active']))
except:
    print("Status:", out[:120])

# 5. Get frames
out, _ = curl("curl -s --max-time 5 http://127.0.0.1:8085/cookoff/video/frames?start=0&count=2")
try:
    d = json.loads(out)
    print("Frames: total=%d returned=%d" % (d['total'], d['count']))
    if d['frames']:
        print("First frame: %d chars" % len(d['frames'][0]))
except:
    print("Frames:", out[:100])

ssh.close()
print("\nDone")
