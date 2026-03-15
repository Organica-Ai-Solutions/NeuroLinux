"""
Patch main_pi.py on the Pi:
1. Add conversation_history to ChatRequest + use it in LLM call + add sys_prompt
2. Add context-aware intent resolution to WS (history from client)
3. Add context-aware intent resolution to REST /chat
"""
import base64

PATCHER = r'''
import re

with open("/opt/nis-protocol/main_pi.py", "r", encoding="utf-8") as f:
    src = f.read()

changed = []

# ─── PATCH 1: Add conversation_history to ChatRequest ─────────────────────
OLD_CR = """class ChatRequest(BaseModel):
    message: str = Field(...)
    user_id: Optional[str] = "anonymous"
    conversation_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    provider: Optional[str] = None
    model: Optional[str] = None"""

NEW_CR = """class ChatRequest(BaseModel):
    message: str = Field(...)
    user_id: Optional[str] = "anonymous"
    conversation_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    conversation_history: Optional[List[Dict[str, Any]]] = None"""

if OLD_CR in src:
    src = src.replace(OLD_CR, NEW_CR)
    changed.append("ChatRequest.conversation_history added")
else:
    print("WARN: ChatRequest not matched")

# ─── PATCH 2: REST /chat — context-aware intent + sys_prompt + history ─────
# After: intent = _detect_intent(message)
OLD_INTENT = "    intent  = _detect_intent(message)\n\n    # \u2500\u2500 xArm intent: call agent directly"
NEW_INTENT = """    intent  = _detect_intent(message)

    # Context-aware intent: ambiguous messages resolved via conversation history
    _AMB = {"do it","do that","go","execute","yes","ok","sure","proceed","continue",
             "run it","now","start","again","repeat","try again"}
    if intent == "chat" and message.lower().strip() in _AMB:
        hist = request.conversation_history or []
        for turn in reversed(hist):
            prev = turn.get("content", "").lower()
            if turn.get("role") == "assistant":
                if any(k in prev for k in ["pick","grab","gripper","xarm","arm","wave","home"]):
                    intent = "xarm"; break
                if any(k in prev for k in ["cosmos","plan","vla","cookoff","h100"]):
                    intent = "cosmos"; break
            elif turn.get("role") == "user":
                if any(k in prev for k in ["pick","grab","xarm","arm","gripper","lighter","object","cube","cup","wave"]):
                    intent = "xarm"; break
                if any(k in prev for k in ["cosmos","plan","cookoff","execute plan"]):
                    intent = "cosmos"; break

    # \u2500\u2500 xArm intent: call agent directly"""

if "    intent  = _detect_intent(message)\n\n    # \u2500\u2500 xArm intent: call agent directly" in src:
    src = src.replace(
        "    intent  = _detect_intent(message)\n\n    # \u2500\u2500 xArm intent: call agent directly",
        NEW_INTENT
    )
    changed.append("REST /chat context-aware intent added")
else:
    print("WARN: REST intent line not matched — trying alternative")
    if "    intent  = _detect_intent(message)" in src:
        # find the next line after
        idx = src.index("    intent  = _detect_intent(message)")
        end = src.index("\n", idx) + 1
        src = src[:idx] + NEW_INTENT.replace("\n    # \u2500\u2500 xArm intent: call agent directly", "") + "\n    # \u2500\u2500 xArm intent: call agent directly" + src[end:]
        changed.append("REST /chat context-aware intent added (alt)")

# ─── PATCH 3: REST /chat — xArm return NL wrapper ─────────────────────────
OLD_ARM_RETURN = '''        return {"response": arm_result, "user_id": request.user_id,
                "conversation_id": conv_id, "timestamp": time.time(),
                "provider": "xarm_direct", "intent": intent, "command": cmd}'''

NEW_ARM_RETURN = '''        _arm_nl = {
            "pick": "xArm pick executed \u2014 arm moved to pick position and gripper closed.",
            "place": "xArm place executed \u2014 object placed at the target location.",
            "home": "xArm returned to home position.",
            "wave": "xArm waved \u2014 motion complete.",
            "open_gripper": "Gripper opened.",
            "close_gripper": "Gripper closed.",
            "ready": "xArm moved to ready position.",
            "inspect": "xArm moved to inspect position.",
            "reach_forward": "xArm reached forward.",
            "stop": "xArm stopped.",
        }
        _ok = "FAIL" not in arm_result and "error" not in arm_result.lower()
        _mode = "[PHYSICAL]" if "[PHYSICAL]" in arm_result else "[SIM]" if "[SIM]" in arm_result else ""
        _nl = _arm_nl.get(cmd, f"xArm '{cmd}' executed.")
        nl_response = (f"\u2705 {_nl}" + (f" {_mode}" if _mode else "")) if _ok else f"\u274c {arm_result}"
        return {"response": nl_response, "user_id": request.user_id,
                "conversation_id": conv_id, "timestamp": time.time(),
                "provider": "NeuroLinux NIS v4.0", "intent": intent, "command": cmd}'''

if OLD_ARM_RETURN in src:
    src = src.replace(OLD_ARM_RETURN, NEW_ARM_RETURN)
    changed.append("REST xArm NL response added")
else:
    print("WARN: ARM return not matched")

# ─── PATCH 4: REST /chat — add sys_prompt + history to LLM call ───────────
OLD_LLM_CHAT = '''    if llm_provider:
        try:
            r = await llm_provider.generate_response(
                messages=[{"role": "user", "content": message}])
            return {"response": r.get("content", ""), "user_id": request.user_id,
                    "conversation_id": conv_id, "timestamp": time.time(),
                    "provider": r.get("provider", "nis"), "real_ai": True,
                    "model": r.get("model", "unknown"), "intent": intent}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))'''

NEW_LLM_CHAT = '''    if llm_provider:
        try:
            _sys = ("You are NIS Protocol v4.0, the AI OS of NeuroLinux by Organica AI Solutions, "
                    "running on Raspberry Pi 5. You coordinate Laplace signal processing, KAN reasoning, "
                    "PINN physics validation, Pi Camera + YOLO vision, xArm 6-DOF robot control, "
                    "and NVIDIA Cosmos Reason2 on H100 80GB. You have memory of the conversation. "
                    "Be concise, technically grounded, and always identify as NIS Protocol.")
            _hist_msgs = [
                {"role": h["role"], "content": str(h.get("content",""))[:600]}
                for h in (request.conversation_history or [])[-8:]
                if h.get("role") in ("user","assistant") and h.get("content")
            ]
            r = await llm_provider.generate_response(
                messages=[{"role":"system","content":_sys}] + _hist_msgs + [{"role":"user","content":message}],
                temperature=0.7)
            import re as _re
            resp_text = r.get("content","")
            resp_text = _re.sub(r"I\'?m Claude[^.]*\.", "I'm NIS Protocol v4.0, the AI OS by Organica AI Solutions.", resp_text)
            resp_text = _re.sub(r"\\bClaude\\b", "NIS Protocol", resp_text)
            resp_text = _re.sub(r"\\bAnthropic\\b", "Organica AI Solutions", resp_text)
            return {"response": resp_text, "user_id": request.user_id,
                    "conversation_id": conv_id, "timestamp": time.time(),
                    "provider": "NeuroLinux NIS v4.0", "real_ai": True,
                    "model": r.get("model","unknown"), "intent": intent}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))'''

if OLD_LLM_CHAT in src:
    src = src.replace(OLD_LLM_CHAT, NEW_LLM_CHAT)
    changed.append("REST /chat LLM now has sys_prompt + history")
else:
    print("WARN: LLM chat block not matched")

# ─── PATCH 5: WS /ws/agentic — context-aware intent using client history ───
OLD_WS_INTENT = "            intent = \"cosmos\" if use_cosmos else _detect_intent(message)"
NEW_WS_INTENT = """            intent = "cosmos" if use_cosmos else _detect_intent(message)
            # Context-aware: resolve "do it", "yes", "go" via client-sent history
            _history = data.get("conversation_history", [])
            _AMB2 = {"do it","do that","go","execute","yes","ok","sure","proceed","continue","run it","now","start","again","repeat"}
            if intent == "chat" and message.lower().strip() in _AMB2:
                for _turn in reversed(_history):
                    _prev = _turn.get("content","").lower()
                    if _turn.get("role") == "assistant":
                        if any(k in _prev for k in ["pick","grab","gripper","xarm","arm","wave","home"]):
                            intent = "xarm"; break
                        if any(k in _prev for k in ["cosmos","plan","vla","cookoff","h100"]):
                            intent = "cosmos"; break
                    elif _turn.get("role") == "user":
                        if any(k in _prev for k in ["pick","grab","xarm","arm","gripper","lighter","object","cube","cup"]):
                            intent = "xarm"; break"""

if OLD_WS_INTENT in src:
    src = src.replace(OLD_WS_INTENT, NEW_WS_INTENT)
    changed.append("WS context-aware intent added")
else:
    print("WARN: WS intent line not matched")

# ─── PATCH 6: WS LLM call — pass client history ────────────────────────────
OLD_WS_LLM = """                if llm_provider:
                    r = await llm_provider.generate_response(
                        messages=[{"role":"system","content":sys_prompt},
                                  {"role":"user","content":user_content}], temperature=0.7)"""
NEW_WS_LLM = """                if llm_provider:
                    _ws_hist = [
                        {"role": h["role"], "content": str(h.get("content",""))[:600]}
                        for h in data.get("conversation_history",[])[-6:]
                        if h.get("role") in ("user","assistant") and h.get("content")
                    ]
                    r = await llm_provider.generate_response(
                        messages=[{"role":"system","content":sys_prompt}] + _ws_hist + [
                                  {"role":"user","content":user_content}], temperature=0.7)"""

if OLD_WS_LLM in src:
    src = src.replace(OLD_WS_LLM, NEW_WS_LLM)
    changed.append("WS LLM call now uses client conversation_history")
else:
    print("WARN: WS LLM call not matched")

print("Changes:", changed)
if changed:
    with open("/opt/nis-protocol/main_pi.py", "w", encoding="utf-8") as f:
        f.write(src)
    print("FILE WRITTEN OK — changes:", len(changed))
else:
    print("NO CHANGES WRITTEN")
'''

import urllib.request, json, time

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=20):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS+'/system/shell', data=d, headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output','').strip()

# Upload patcher
b64 = base64.b64encode(PATCHER.encode('utf-8')).decode()
chunks = [b64[i:i+1500] for i in range(0, len(b64), 1500)]
print(f"Uploading patcher ({len(chunks)} chunks)...")
shell('rm -f /tmp/chat_patcher.b64')
for i, chunk in enumerate(chunks):
    shell(f'echo -n "{chunk}" >> /tmp/chat_patcher.b64')
shell('base64 -d /tmp/chat_patcher.b64 > /tmp/chat_patcher.py')
print("Running patcher...")
out = shell('python3 /tmp/chat_patcher.py 2>&1', timeout=30)
print("Result:", out)

if "FILE WRITTEN OK" in out:
    print("\nRestarting NIS...")
    pid = shell('systemctl show nis-protocol -p MainPID --value')
    if pid and pid.isdigit() and pid != '0':
        shell('kill -9 ' + pid)
    for i in range(20):
        time.sleep(3)
        try:
            urllib.request.urlopen('http://192.168.1.163:8000/health', timeout=4)
            print(f"NIS UP after {(i+1)*3}s")
            break
        except:
            print(f"  {(i+1)*3}s waiting...")
    
    # Quick smoke test
    time.sleep(2)
    d2 = json.dumps({'message': 'what is NIS Protocol?'}).encode()
    req2 = urllib.request.Request('http://192.168.1.163:8000/chat', data=d2,
                                   headers={'Content-Type':'application/json'})
    try:
        resp = json.loads(urllib.request.urlopen(req2, timeout=30).read())
        print("\nSmoke test:")
        print("  provider:", resp.get("provider"))
        print("  intent  :", resp.get("intent"))
        print("  response:", resp.get("response","")[:200])
    except Exception as e:
        print("Smoke test error:", e)
else:
    print("PATCH FAILED — check warnings above")
