import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def sh(cmd, t=10):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

print("=== Live Camera Check ===")
print("camera service:", sh("systemctl is-active neurolinux-camera"))
print("port 8009:", sh("ss -tlnp | grep 8009 | head -1"))
print("proxy /snapshot:", sh("curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8009/snapshot"))
print("proxy /stream:", sh("curl -s -o /dev/null -w '%{http_code}' --max-time 3 http://127.0.0.1:8009/stream"))

print("\n=== Agent Camera ===")
r = sh("curl -s --max-time 8 http://127.0.0.1:8085/camera/info")
try:
    d = json.loads(r)
    print("info:", d)
except: print(r[:150])

r = sh("curl -s -o /dev/null -w '%{http_code}' --max-time 8 http://127.0.0.1:8085/camera/snapshot")
print("snapshot JPEG HTTP:", r)

r = sh("curl -s --max-time 8 http://127.0.0.1:8085/camera/snapshot.json")
try:
    d = json.loads(r)
    has = bool(d.get('image_base64'))
    print("snapshot.json: ok=%s has_image=%s size=%d" % (d.get('ok'), has, len(d.get('image_base64','')) if has else 0))
except: print("snapshot.json raw:", r[:150])

print("\n=== System Status ===")
r = sh("curl -s --max-time 8 http://127.0.0.1:8085/system")
try:
    d = json.loads(r)
    print("NIS reachable:", d.get('nis_reachable'))
    print("docker:", d.get('services',{}).get('docker'))
    print("docker_installed:", d.get('docker_installed'))
    print("services:", {k:v for k,v in d.get('services',{}).items()})
except: print(r[:200])

ssh.close()
print("\nDone")
