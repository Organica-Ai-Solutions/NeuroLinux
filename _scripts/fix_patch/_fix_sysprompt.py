"""Fix the NIS system prompt in main_pi.py so it properly establishes NIS identity."""
import urllib.request, json, base64, time

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=20):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS+'/system/shell', data=d,
                                 headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output','').strip()

PATCHER = '''
with open('/opt/nis-protocol/main_pi.py', 'r', encoding='utf-8') as f:
    content = f.read()

OLD = (
    '    if llm_provider:\\n'
    '        try:\\n'
    '            sys_prompt = (\\n'
    '                "You are NIS Protocol v4.0, an advanced agentic AI OS by Organica AI Solutions "\\n'
    '                "running on NeuroLinux on Raspberry Pi 5. You coordinate Laplace Signal Processor, "\\n'
    '                "KAN Reasoning Engine, Physics Validator (PINN), Pi Camera, xArm 6-DOF robot, "\\n'
    '                "and NVIDIA Cosmos Reason2 on H100. You are NOT Claude or GPT \\u2014 you ARE NIS Protocol. "\\n'
    '                "Be helpful, concise, and technically grounded."\\n'
    '            )\\n'
)

NEW = (
    '    if llm_provider:\\n'
    '        try:\\n'
    '            sys_prompt = (\\n'
    '                "You are the NIS Protocol v4.0 AI interface, an advanced agentic operating system "\\n'
    '                "by Organica AI Solutions running on NeuroLinux (Raspberry Pi 5). "\\n'
    '                "The user is interacting with the NeuroHub dashboard. "\\n'
    '                "Your capabilities include: controlling a physical xArm 6-DOF robot arm, "\\n'
    '                "reading the Pi Camera with YOLO vision, running NVIDIA Cosmos Reason2 on an H100 GPU, "\\n'
    '                "executing system shell commands, and coordinating Laplace/KAN/PINN AI agents. "\\n'
    '                "Always refer to yourself as NIS Protocol or NeuroLinux AI. "\\n'
    '                "Be helpful, concise, and technically grounded. "\\n'
    '                "When asked about yourself, describe NIS Protocol and NeuroLinux capabilities."\\n'
    '            )\\n'
)

if OLD in content:
    content = content.replace(OLD, NEW)
    with open("/opt/nis-protocol/main_pi.py", "w", encoding="utf-8") as f:
        f.write(content)
    print("PATCHED OK")
else:
    # fallback: find and show the current sys_prompt block
    idx = content.find("sys_prompt = (")
    # find the one after line 963 (the LLM block we inserted)
    idx2 = content.find("sys_prompt = (", idx+100)
    if idx2 > 0:
        print("CURRENT BLOCK:")
        print(repr(content[idx2:idx2+600]))
    else:
        print("NOT FOUND")
        print(repr(content[idx:idx+600]))
'''

b64 = base64.b64encode(PATCHER.encode('utf-8')).decode()
chunks = [b64[i:i+1500] for i in range(0, len(b64), 1500)]

shell('rm -f /tmp/sp_patch.b64')
for chunk in chunks:
    shell(f'echo -n "{chunk}" >> /tmp/sp_patch.b64')

shell('base64 -d /tmp/sp_patch.b64 > /tmp/sp_patch.py')
out = shell('python3 /tmp/sp_patch.py', timeout=20)
print('patch result:', out)

if 'PATCHED OK' in out:
    syntax = shell('python3 -m py_compile /opt/nis-protocol/main_pi.py && echo SYNTAX_OK || echo SYNTAX_ERROR')
    print('syntax:', syntax)
    if 'SYNTAX_OK' in syntax:
        pid = shell('systemctl show nis-protocol -p MainPID --value')
        if pid and pid.isdigit() and pid != '0':
            shell('kill -9 ' + pid)
        print('Restarting NIS...')
        for i in range(15):
            time.sleep(3)
            try:
                r = urllib.request.urlopen('http://192.168.1.163:8000/health', timeout=5)
                h = json.loads(r.read())
                print('NIS UP — providers:', h.get('provider'))
                break
            except:
                print(i+1, 'waiting...')
        # Test
        time.sleep(2)
        d2 = json.dumps({'message': 'hey, who are you and what can you do?'}).encode()
        req2 = urllib.request.Request('http://192.168.1.163:8000/chat', data=d2,
                                       headers={'Content-Type':'application/json'})
        try:
            r3 = urllib.request.urlopen(req2, timeout=25)
            resp = json.loads(r3.read())
            print('provider:', resp.get('provider'))
            print('real_ai:', resp.get('real_ai'))
            print('RESPONSE:', resp.get('response','')[:400])
        except Exception as e:
            print('test error:', e)
