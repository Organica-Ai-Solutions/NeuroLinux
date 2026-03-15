import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

# Read the panel file as bytes to avoid encoding issues
sftp = ssh.open_sftp()
with sftp.open('/opt/neurolinux/neurolinux-panel.py', 'rb') as f:
    content = f.read().decode('utf-8', errors='replace')

lines = content.splitlines()
print(f"Total lines: {len(lines)}")

# Fix the broken lines with clean replacements
# Line 882 (index 881): the bad _mem_cmd line (our previous bad fix)
# Line 885 (index 884): the disk f-string with backslash

new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    
    # Remove the bad 3-line block we inserted previously (lines 882-884)
    if '_mem_cmd = ' in line and 'awk' in line:
        # Skip this bad block (3 lines: _mem_cmd, _mem, print Memory)
        print(f"Removing bad block at line {i+1}: {line[:60]}")
        # Skip _mem_cmd line
        i += 1
        # Skip _mem line
        if i < len(lines) and '_mem = subprocess' in lines[i]:
            i += 1
        # Skip print line if it's the memory one
        if i < len(lines) and 'Memory' in lines[i] and '{_mem}' in lines[i]:
            i += 1
        # Insert the clean fix
        new_lines.append("    _mem = subprocess.getoutput(\"free -h | grep Mem | awk '{print $3\\\"/\\\"$2}'\")")
        new_lines.append('    print(f"  Memory:      {_mem}")')
        continue
    
    # Fix line 885: Disk f-string with backslash
    if 'Disk' in line and 'awk' in line and 'NR==2' in line and 'f"' in line:
        print(f"Fixing Disk line {i+1}: {line[:80]}")
        indent = '    '
        new_lines.append(f'{indent}_disk = subprocess.getoutput("df -h / | awk \'NR==2{{print $3\\\"/\\\"$2}}\'")')
        new_lines.append(f'{indent}print(f"  Disk:        {{_disk}}")')
        i += 1
        continue
    
    new_lines.append(line)
    i += 1

new_content = '\n'.join(new_lines) + '\n'

# Write back
with sftp.open('/opt/neurolinux/neurolinux-panel.py', 'w') as f:
    f.write(new_content)
sftp.close()
print(f"Written {len(new_lines)} lines")

# Verify it compiles
_, stdout, stderr = ssh.exec_command('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux-panel.py && echo COMPILE_OK || echo COMPILE_FAILED')
result = stdout.read().decode().strip()
err = stderr.read().decode().strip()
print("Result:", result or err)

# If compiled OK, restart the panel
if 'OK' in result:
    print("\nPanel fixed! Restarting...")
    # Kill old panel processes
    ssh.exec_command('pkill -f neurolinux-panel.py 2>/dev/null; sleep 1')
    print("Old panel killed. It will auto-restart from autostart on next login.")
    print("To relaunch now, run in Pi terminal:")
    print("  /opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux-panel.py")

ssh.close()
