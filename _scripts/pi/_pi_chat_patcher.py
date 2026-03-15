"""
Patch main_pi.py on the Pi to:
1. Add conversation_history field to ChatRequest
2. Use history in _detect_intent for context-aware intent resolution ("do it" -> xarm)
3. Pass history to LLM for real multi-turn chat
4. Wrap xArm terse responses in natural language
"""
import re

with open('/opt/nis-protocol/main_pi.py', 'r', encoding='utf-8') as f:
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
    changed.append('ChatRequest.conversation_history field added')
else:
    print('WARN: ChatRequest block not found as expected')

# ─── PATCH 2: Context-aware intent in chat_endpoint ────────────────────────
# After: intent = _detect_intent(message)
# Insert: resolve ambiguous messages like "do it", "go", "yes" using history
OLD_INTENT = """    intent  = _detect_intent(message)"""

NEW_INTENT = """    intent  = _detect_intent(message)

    # Context-aware intent: if message is ambiguous, check last assistant action in history
    _AMBIGUOUS = {"do it","do that","go","execute","yes","ok","sure","proceed","continue","run it","now","start"}
    if intent == "chat" and message.lower().strip() in _AMBIGUOUS:
        history = request.conversation_history or []
        for turn in reversed(history):
            if turn.get("role") == "assistant":
                prev = turn.get("content", "").lower()
                if any(k in prev for k in ["pick","grab","gripper","xarm","arm"]):
                    intent = "xarm"
                elif any(k in prev for k in ["cosmos","plan","vla","cookoff"]):
                    intent = "cosmos"
                break
        # Also check last user message for arm-related context
        if intent == "chat":
            for turn in reversed(history):
                if turn.get("role") == "user":
                    prev_user = turn.get("content", "").lower()
                    if any(k in prev_user for k in ["pick","grab","xarm","arm","gripper","lighter","object","cube","cup"]):
                        intent = "xarm"
                    break"""

if OLD_INTENT in src:
    src = src.replace(OLD_INTENT, NEW_INTENT)
    changed.append('Context-aware intent resolution added')
else:
    print('WARN: intent line not found')

# ─── PATCH 3: Natural language xArm response wrapper ──────────────────────
OLD_ARM_RETURN = """        return {"response": arm_result, "user_id": request.user_id,
                "conversation_id": conv_id, "timestamp": time.time(),
                "provider": "xarm_direct", "intent": intent, "command": cmd}"""

NEW_ARM_RETURN = """        # Wrap terse arm result in natural language
        _arm_nl = {
            "pick":          "xArm pick executed — arm moved to pick position and gripper closed.",
            "place":         "xArm place executed — object placed at target location.",
            "home":          "xArm returned to home position.",
            "wave":          "xArm waved — motion complete.",
            "open_gripper":  "Gripper opened.",
            "close_gripper": "Gripper closed.",
            "ready":         "xArm moved to ready position.",
            "inspect":       "xArm moved to inspect position.",
            "reach_forward": "xArm reached forward.",
            "stop":          "xArm stopped.",
            "status":        arm_result,
        }
        ok_flag = "FAIL" not in arm_result and "error" not in arm_result.lower()
        mode_tag = "[PHYSICAL]" if "[PHYSICAL]" in arm_result else "[SIM]" if "[SIM]" in arm_result else ""
        base_nl = _arm_nl.get(cmd, f"xArm '{cmd}' command sent.")
        if ok_flag:
            nl_response = f"✅ {base_nl}" + (f" {mode_tag}" if mode_tag else "")
        else:
            nl_response = f"❌ {base_nl} — check arm connection. Raw: {arm_result}"
        return {"response": nl_response, "user_id": request.user_id,
                "conversation_id": conv_id, "timestamp": time.time(),
                "provider": "NeuroLinux NIS v4.0", "intent": intent, "command": cmd}"""

if OLD_ARM_RETURN in src:
    src = src.replace(OLD_ARM_RETURN, NEW_ARM_RETURN)
    changed.append('xArm NL response wrapper added')
else:
    print('WARN: arm return block not found')

# ─── PATCH 4: Pass conversation_history to LLM call ───────────────────────
# Find the LLM generate_response call and add history
OLD_LLM = """            r = await llm_provider.generate_response(
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {"role": "user",   "content": message},
                ],
                temperature=0.7,
            )"""

NEW_LLM = """            # Build messages with conversation history for multi-turn context
            _hist = request.conversation_history or []
            _hist_msgs = [
                {"role": h["role"], "content": str(h.get("content", ""))[:500]}
                for h in _hist[-8:]
                if h.get("role") in ("user", "assistant") and h.get("content")
            ]
            r = await llm_provider.generate_response(
                messages=[
                    {"role": "system", "content": sys_prompt},
                ] + _hist_msgs + [
                    {"role": "user",   "content": message},
                ],
                temperature=0.7,
            )"""

if OLD_LLM in src:
    src = src.replace(OLD_LLM, NEW_LLM)
    changed.append('LLM call now uses conversation_history for multi-turn context')
else:
    print('WARN: LLM call block not found — checking variant...')
    # Show what's around generate_response
    idx = src.find('generate_response')
    if idx > 0:
        print('  Found generate_response at char', idx)
        print('  Context:', repr(src[idx-200:idx+300]))

print('\nChanges applied:')
for c in changed:
    print(' +', c)

if changed:
    with open('/opt/nis-protocol/main_pi.py', 'w', encoding='utf-8') as f:
        f.write(src)
    print('\nFile written OK')
else:
    print('\nNO changes written — check WARNs above')
