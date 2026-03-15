import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

# Read the panel file
_, stdout, _ = ssh.exec_command('cat /opt/neurolinux/neurolinux-panel.py')
content = stdout.read().decode()

print(f"Panel file: {len(content.splitlines())} lines")

# Find broken lines
for i, line in enumerate(content.splitlines(), 1):
    if 'SyntaxError' in line or ('Memory' in line and 'awk' in line):
        print(f"Line {i}: {line[:120]}")

# Fix 1: f-string with backslash - replace with variable
# The broken pattern:
#   print(f"  Memory:      {subprocess.getoutput('free -h | awk \"/^Mem:/ {print $3\\\"/\\\"$2}\"')}")
# Fix: pull the awk command out of the f-string

old = """    print(f"  Memory:      {subprocess.getoutput('free -h | awk \\\"/^Mem:/ {print $3\\\\\\\"/\\\\\\\"$2}\\\"')}")"""

# Let's just do a broad search and replace any f-string with backslash in subprocess.getoutput
lines = content.splitlines()
fixed_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    # Check for the specific broken pattern: f-string containing backslash in {}
    if 'Memory' in line and 'awk' in line and 'f"' in line:
        # Replace with a version that uses a pre-computed variable
        indent = len(line) - len(line.lstrip())
        spaces = ' ' * indent
        fixed_lines.append(f'{spaces}_mem_cmd = "free -h | awk \'/^Mem:/{{print $3\\"/"$2}}\'\"')
        fixed_lines.append(f'{spaces}_mem = subprocess.getoutput(_mem_cmd)')
        fixed_lines.append(f'{spaces}print(f"  Memory:      {{_mem}}")')
        print(f"Fixed line {i+1}")
    else:
        fixed_lines.append(line)
    i += 1

new_content = '\n'.join(fixed_lines)

# Also check for any other f-string backslash issues
import re
broken = re.findall(r'f"[^"]*\{[^}]*\\[^}]*\}[^"]*"', new_content)
if broken:
    print(f"Still found {len(broken)} potentially broken f-strings:")
    for b in broken[:5]:
        print(f"  {b[:100]}")

# Write the fixed file back to Pi
sftp = ssh.open_sftp()
with sftp.open('/opt/neurolinux/neurolinux-panel.py', 'w') as f:
    f.write(new_content)
sftp.close()
print("File written to Pi")

# Test if it compiles now
_, stdout2, stderr2 = ssh.exec_command('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux-panel.py 2>&1 && echo COMPILE_OK')
out = stdout2.read().decode()
err = stderr2.read().decode()
print("Compile check:", out.strip() or err.strip())

ssh.close()
