"""Read the /chat endpoint in main_pi.py on the Pi to understand intent routing and history handling."""
import urllib.request, json

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=15):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS+'/system/shell', data=d, headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output','').strip()

# Find the chat endpoint and read key sections
print("=== /chat endpoint signature + body field parsing ===")
print(shell("grep -n 'conversation_history\\|history\\|async def chat\\|@app.post.*chat\\|message.*body\\|class ChatRequest\\|class Chat' /opt/nis-protocol/main_pi.py | head -30"))

print("\n=== lines around ChatRequest or body model ===")
print(shell("grep -n 'class Chat\\|BaseModel\\|conversation' /opt/nis-protocol/main_pi.py | head -20"))

print("\n=== xarm intent handler (what returns the terse response) ===")
print(shell("grep -n 'xarm\\|PHYSICAL\\|SIM\\|cookoff\\|pick' /opt/nis-protocol/main_pi.py | head -30"))

print("\n=== general chat LLM call block ===")
print(shell("sed -n '990,1060p' /opt/nis-protocol/main_pi.py"))
