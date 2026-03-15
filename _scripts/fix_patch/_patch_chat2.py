"""
Find the exact line number of the demo fallback in main_pi.py,
then use sed to insert the real LLM call block before it.
"""
import urllib.request, json, base64, time

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=20):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS + '/system/shell', data=d,
                                 headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output', '').strip()

# Find the line number of the demo fallback
out = shell('grep -n "NIS Protocol Pi" /opt/nis-protocol/main_pi.py')
print('matches:', out)

# We want the one inside the /chat REST endpoint (not the websocket one)
# The REST /chat endpoint is @app.post("/chat") at line 861
# The demo fallback we want is after that
target_line = None
for line in out.splitlines():
    parts = line.split(':', 1)
    if len(parts) == 2:
        lineno = int(parts[0])
        text = parts[1]
        if lineno > 860 and 'demo' in text and 'Received' in text:
            target_line = lineno
            print(f'Target line: {lineno}: {text[:80]}')
            break

if not target_line:
    print('ERROR: could not find target line')
    exit(1)

# Show context around target
ctx = shell(f'sed -n "{target_line-2},{target_line+4}p" /opt/nis-protocol/main_pi.py')
print('Context:')
print(ctx)
print()

# Build the new block to insert BEFORE the target line
# We'll write a small Python patcher script to the Pi and run it there
PATCHER = r'''
import sys

with open('/opt/nis-protocol/main_pi.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

TARGET = TARGET_LINE - 1  # 0-indexed

NEW_BLOCK = [
    "    # \u2500\u2500 General chat intent: call real LLM \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\n",
    "    if llm_provider:\n",
    "        try:\n",
    "            sys_prompt = (\n",
    "                \"You are NIS Protocol v4.0, an advanced agentic AI OS by Organica AI Solutions \"\n",
    "                \"running on NeuroLinux on Raspberry Pi 5. You coordinate Laplace Signal Processor, \"\n",
    "                \"KAN Reasoning Engine, Physics Validator (PINN), Pi Camera, xArm 6-DOF robot, \"\n",
    "                \"and NVIDIA Cosmos Reason2 on H100. You are NOT Claude or GPT \u2014 you ARE NIS Protocol. \"\n",
    "                \"Be helpful, concise, and technically grounded.\"\n",
    "            )\n",
    "            r = await llm_provider.generate_response(\n",
    "                messages=[\n",
    "                    {\"role\": \"system\", \"content\": sys_prompt},\n",
    "                    {\"role\": \"user\",   \"content\": message},\n",
    "                ],\n",
    "                temperature=0.7,\n",
    "            )\n",
    "            return {\n",
    "                \"response\":        r.get(\"content\", \"No response\"),\n",
    "                \"user_id\":         request.user_id,\n",
    "                \"conversation_id\": conv_id,\n",
    "                \"timestamp\":       time.time(),\n",
    "                \"provider\":        r.get(\"provider\", \"unknown\"),\n",
    "                \"real_ai\":         r.get(\"real_ai\", True),\n",
    "                \"model\":           r.get(\"model\", \"unknown\"),\n",
    "                \"intent\":          intent,\n",
    "            }\n",
    "        except Exception:\n",
    "            pass  # fall through to demo\n",
]

lines = lines[:TARGET] + NEW_BLOCK + lines[TARGET:]

with open('/opt/nis-protocol/main_pi.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print(f'Patched: inserted {len(NEW_BLOCK)} lines before line {TARGET_LINE}')
print(f'New total: {len(lines)} lines')
'''

PATCHER = PATCHER.replace('TARGET_LINE', str(target_line))

# Base64-encode the patcher and upload it
b64 = base64.b64encode(PATCHER.encode('utf-8')).decode()
chunks = [b64[i:i+1500] for i in range(0, len(b64), 1500)]
print(f'Uploading patcher ({len(chunks)} chunks)...')

shell('rm -f /tmp/patcher.b64 /tmp/patcher.py')
for chunk in chunks:
    shell(f'echo -n "{chunk}" >> /tmp/patcher.b64')

out2 = shell('base64 -d /tmp/patcher.b64 > /tmp/patcher.py && echo OK')
print('patcher upload:', out2)

# Verify patcher looks right
preview = shell('head -5 /tmp/patcher.py')
print('patcher preview:', preview)

# Backup and run
shell('cp /opt/nis-protocol/main_pi.py /opt/nis-protocol/main_pi.py.bak2')
run_out = shell('cd /opt/nis-protocol && python3 /tmp/patcher.py', timeout=20)
print('patcher result:', run_out)

# Quick syntax check
syntax = shell('python3 -m py_compile /opt/nis-protocol/main_pi.py && echo SYNTAX_OK || echo SYNTAX_ERROR')
print('syntax:', syntax)

if 'SYNTAX_ERROR' in syntax:
    print('Syntax error! Restoring backup...')
    shell('cp /opt/nis-protocol/main_pi.py.bak2 /opt/nis-protocol/main_pi.py')
    print('Restored.')
    exit(1)

# Restart NIS
print('\nRestarting NIS...')
pid = shell('systemctl show nis-protocol -p MainPID --value')
if pid and pid.isdigit() and pid != '0':
    shell('kill -9 ' + pid)

for i in range(15):
    time.sleep(3)
    try:
        r = urllib.request.urlopen('http://192.168.1.163:8000/health', timeout=5)
        h = json.loads(r.read())
        print(f'NIS UP — providers: {h.get("provider")}')
        break
    except Exception as e:
        print(f'  [{i+1}/15] waiting...')

# Test
print('\nTesting /chat...')
d2 = json.dumps({'message': 'hey, who are you?'}).encode()
req2 = urllib.request.Request('http://192.168.1.163:8000/chat', data=d2,
                               headers={'Content-Type': 'application/json'})
try:
    r3 = urllib.request.urlopen(req2, timeout=25)
    resp = json.loads(r3.read())
    print(f'provider : {resp.get("provider")}')
    print(f'real_ai  : {resp.get("real_ai")}')
    print(f'response : {resp.get("response", "")[:400]}')
except Exception as e:
    print('chat test error:', e)
