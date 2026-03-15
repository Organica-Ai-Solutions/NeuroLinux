"""Fix the SyntaxError in neurolinux_core.py at line 3639"""
import paramiko, time
sys_import = __import__('sys')
sys_import.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

print("Reading neurolinux_core.py...")
with sftp.open('/opt/neurolinux/neurolinux_core.py', 'rb') as f:
    raw = f.read()
content = raw.decode('utf-8', errors='replace')
lines = content.splitlines()
print(f"Total lines: {len(lines)}")

# Find the injected section marker
MARKER = "OpenClaw-style Agentic Endpoints"
inject_start = None
for i, line in enumerate(lines):
    if MARKER in line:
        inject_start = i
        print(f"Found injection marker at line {i+1}: {line[:60]}")
        break

if inject_start is not None:
    # Also find the original if __name__ block BEFORE the injection
    # The injection was inserted before the last if __name__ block
    # Find the if __name__ block after the injection
    original_main_start = None
    for i in range(inject_start, len(lines)):
        if lines[i].strip().startswith('if __name__'):
            original_main_start = i
            print(f"Found 'if __name__' at line {i+1}: {lines[i][:60]}")
            break
    
    if original_main_start is not None:
        # Keep everything BEFORE inject_start + everything FROM original_main_start
        new_lines = lines[:inject_start] + lines[original_main_start:]
        print(f"Removing lines {inject_start+1} to {original_main_start}: {original_main_start - inject_start} lines removed")
    else:
        # Can't find if __name__, just remove from injection marker to end
        new_lines = lines[:inject_start]
        new_lines.append('\nif __name__ == "__main__":\n    import uvicorn\n    uvicorn.run(app, host="0.0.0.0", port=8080)\n')
        print("Removed injection to end of file, added minimal __main__")
    
    new_content = '\n'.join(new_lines) + '\n'
    
    print(f"Writing fixed file ({len(new_lines)} lines)...")
    with sftp.open('/opt/neurolinux/neurolinux_core.py', 'w') as f:
        f.write(new_content)
    print("Written.")
else:
    # No marker found, look for the problematic line directly
    print("Marker not found, looking for syntax error line...")
    for i, line in enumerate(lines):
        if '%.1f' in line and 'awk' in line and 'subprocess.getoutput' in line:
            print(f"Found bad line {i+1}: {line[:100]}")
            # Fix by replacing with a safe version
            lines[i] = '        "temp": subprocess.getoutput("vcgencmd measure_temp 2>/dev/null | cut -d= -f2 || echo unknown"),'
            print(f"Fixed line {i+1}")
    
    new_content = '\n'.join(lines) + '\n'
    with sftp.open('/opt/neurolinux/neurolinux_core.py', 'w') as f:
        f.write(new_content)
    print("Written with line fix.")

sftp.close()

def run(cmd, timeout=30):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_core.py 2>&1 && echo COMPILE_OK')
print("Compile:", r[:300])

if 'COMPILE_OK' in r:
    print("Restarting neurolinux-core...")
    run('sudo systemctl restart neurolinux-core')
    time.sleep(5)
    print("Status:", run('systemctl is-active neurolinux-core'))
    
    r2 = run('curl -s --max-time 6 http://127.0.0.1:8080/health 2>&1')
    print("Local 8080 test:", r2[:200])
else:
    print("Still broken. Getting error details...")
    r3 = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_core.py 2>&1')
    print(r3[:500])

ssh.close()
