"""Runs ON THE PI — patches main_pi.py for full agentic chat."""
import re

with open("/opt/nis-protocol/main_pi.py", "r", encoding="utf-8") as f:
    src = f.read()

changed = []

# PATCH 1: Add conversation_history to ChatRequest
p1_old = (
    "class ChatRequest(BaseModel):\n"
    "    message: str = Field(...)\n"
    "    user_id: Optional[str] = \"anonymous\"\n"
    "    conversation_id: Optional[str] = None\n"
    "    context: Optional[Dict[str, Any]] = None\n"
    "    provider: Optional[str] = None\n"
    "    model: Optional[str] = None"
)
p1_new = p1_old + "\n    conversation_history: Optional[List[Dict[str, Any]]] = None"
if p1_old in src:
    src = src.replace(p1_old, p1_new)
    changed.append("P1: ChatRequest.conversation_history")
else:
    print("WARN P1: ChatRequest not matched")

# PATCH 2: REST /chat — context-aware intent block
p2_old = "    intent  = _detect_intent(message)\n\n    # \u2500\u2500 xArm intent: call agent directly"
p2_new = (
    "    intent  = _detect_intent(message)\n\n"
    "    # Context-aware: resolve ambiguous follow-ups via conversation history\n"
    "    _AMB = {\"do it\",\"do that\",\"go\",\"execute\",\"yes\",\"ok\",\"sure\",\"proceed\",\n"
    "             \"continue\",\"run it\",\"now\",\"start\",\"again\",\"repeat\",\"try again\"}\n"
    "    if intent == \"chat\" and message.lower().strip() in _AMB:\n"
    "        _h = request.conversation_history or []\n"
    "        for _t in reversed(_h):\n"
    "            _p = _t.get(\"content\",\"\").lower()\n"
    "            if _t.get(\"role\") == \"assistant\":\n"
    "                if any(k in _p for k in [\"pick\",\"grab\",\"gripper\",\"xarm\",\"arm\",\"wave\",\"home\"]):\n"
    "                    intent = \"xarm\"; break\n"
    "                if any(k in _p for k in [\"cosmos\",\"plan\",\"vla\",\"cookoff\",\"h100\"]):\n"
    "                    intent = \"cosmos\"; break\n"
    "            elif _t.get(\"role\") == \"user\":\n"
    "                if any(k in _p for k in [\"pick\",\"grab\",\"xarm\",\"arm\",\"gripper\",\"lighter\",\"object\",\"cube\",\"cup\",\"wave\"]):\n"
    "                    intent = \"xarm\"; break\n"
    "                if any(k in _p for k in [\"cosmos\",\"plan\",\"cookoff\",\"execute plan\"]):\n"
    "                    intent = \"cosmos\"; break\n\n"
    "    # \u2500\u2500 xArm intent: call agent directly"
)
if p2_old in src:
    src = src.replace(p2_old, p2_new)
    changed.append("P2: REST context-aware intent")
else:
    print("WARN P2: REST intent not matched")

# PATCH 3: REST /chat — NL wrapper for xArm response
p3_old = (
    "        return {\"response\": arm_result, \"user_id\": request.user_id,\n"
    "                \"conversation_id\": conv_id, \"timestamp\": time.time(),\n"
    "                \"provider\": \"xarm_direct\", \"intent\": intent, \"command\": cmd}"
)
p3_new = (
    "        _arm_nl = {\n"
    "            \"pick\": \"xArm pick executed \u2014 arm moved to pick position and gripper closed.\",\n"
    "            \"place\": \"xArm place executed \u2014 object placed at the target location.\",\n"
    "            \"home\": \"xArm returned to home position.\",\n"
    "            \"wave\": \"xArm waved \u2014 motion complete.\",\n"
    "            \"open_gripper\": \"Gripper opened.\",\n"
    "            \"close_gripper\": \"Gripper closed.\",\n"
    "            \"ready\": \"xArm moved to ready position.\",\n"
    "            \"inspect\": \"xArm moved to inspect position.\",\n"
    "            \"reach_forward\": \"xArm reached forward.\",\n"
    "            \"stop\": \"xArm stopped.\",\n"
    "        }\n"
    "        _ok = \"FAIL\" not in arm_result and \"error\" not in arm_result.lower()\n"
    "        _mode = \"[PHYSICAL]\" if \"[PHYSICAL]\" in arm_result else \"[SIM]\" if \"[SIM]\" in arm_result else \"\"\n"
    "        _nl = _arm_nl.get(cmd, f\"xArm '{cmd}' executed.\")\n"
    "        nl_response = (f\"\u2705 {_nl}\" + (f\" {_mode}\" if _mode else \"\")) if _ok else f\"\u274c {arm_result}\"\n"
    "        return {\"response\": nl_response, \"user_id\": request.user_id,\n"
    "                \"conversation_id\": conv_id, \"timestamp\": time.time(),\n"
    "                \"provider\": \"NeuroLinux NIS v4.0\", \"intent\": intent, \"command\": cmd}"
)
if p3_old in src:
    src = src.replace(p3_old, p3_new)
    changed.append("P3: xArm NL response")
else:
    print("WARN P3: xArm return not matched")

# PATCH 4: REST /chat — proper sys_prompt + history in LLM call
p4_old = (
    "    if llm_provider:\n"
    "        try:\n"
    "            r = await llm_provider.generate_response(\n"
    "                messages=[{\"role\": \"user\", \"content\": message}])\n"
    "            return {\"response\": r.get(\"content\", \"\"), \"user_id\": request.user_id,\n"
    "                    \"conversation_id\": conv_id, \"timestamp\": time.time(),\n"
    "                    \"provider\": r.get(\"provider\", \"nis\"), \"real_ai\": True,\n"
    "                    \"model\": r.get(\"model\", \"unknown\"), \"intent\": intent}\n"
    "        except Exception as e:\n"
    "            raise HTTPException(status_code=500, detail=str(e))"
)
p4_new = (
    "    if llm_provider:\n"
    "        try:\n"
    "            _sys = (\"You are NIS Protocol v4.0, the AI OS of NeuroLinux by Organica AI Solutions, \"\n"
    "                    \"running on Raspberry Pi 5. You coordinate Laplace signal processing, KAN reasoning, \"\n"
    "                    \"PINN physics validation, Pi Camera + YOLO vision, xArm 6-DOF robot control, \"\n"
    "                    \"and NVIDIA Cosmos Reason2 on H100 80GB. You have memory of this conversation. \"\n"
    "                    \"Be concise and technically grounded. Identify as NIS Protocol, not as Claude or any LLM.\")\n"
    "            _hist_msgs = [\n"
    "                {\"role\": h[\"role\"], \"content\": str(h.get(\"content\",\"\"))[:600]}\n"
    "                for h in (request.conversation_history or [])[-8:]\n"
    "                if h.get(\"role\") in (\"user\",\"assistant\") and h.get(\"content\")\n"
    "            ]\n"
    "            r = await llm_provider.generate_response(\n"
    "                messages=[{\"role\":\"system\",\"content\":_sys}] + _hist_msgs + [{\"role\":\"user\",\"content\":message}],\n"
    "                temperature=0.7)\n"
    "            _resp = r.get(\"content\",\"\")\n"
    "            _resp = re.sub(r\"I'?m Claude[^.]*\\.\", \"I'm NIS Protocol v4.0 by Organica AI Solutions.\", _resp)\n"
    "            _resp = re.sub(r\"\\bClaude\\b\", \"NIS Protocol\", _resp)\n"
    "            _resp = re.sub(r\"\\bAnthropic\\b\", \"Organica AI Solutions\", _resp)\n"
    "            return {\"response\": _resp, \"user_id\": request.user_id,\n"
    "                    \"conversation_id\": conv_id, \"timestamp\": time.time(),\n"
    "                    \"provider\": \"NeuroLinux NIS v4.0\", \"real_ai\": True,\n"
    "                    \"model\": r.get(\"model\",\"unknown\"), \"intent\": intent}\n"
    "        except Exception as e:\n"
    "            raise HTTPException(status_code=500, detail=str(e))"
)
if p4_old in src:
    src = src.replace(p4_old, p4_new)
    changed.append("P4: REST LLM sys_prompt+history")
else:
    print("WARN P4: REST LLM block not matched")

# PATCH 5: WS /ws/agentic — context-aware intent
p5_old = '            intent = "cosmos" if use_cosmos else _detect_intent(message)'
p5_new = (
    '            intent = "cosmos" if use_cosmos else _detect_intent(message)\n'
    '            # Context-aware: client sends conversation_history for follow-ups\n'
    '            _ws_hist = data.get("conversation_history", [])\n'
    '            _WS_AMB = {"do it","do that","go","execute","yes","ok","sure","proceed","continue","run it","now","start","again","repeat"}\n'
    '            if intent == "chat" and message.lower().strip() in _WS_AMB:\n'
    '                for _wt in reversed(_ws_hist):\n'
    '                    _wp = _wt.get("content","").lower()\n'
    '                    if _wt.get("role") == "assistant":\n'
    '                        if any(k in _wp for k in ["pick","grab","gripper","xarm","arm","wave","home"]):\n'
    '                            intent = "xarm"; break\n'
    '                        if any(k in _wp for k in ["cosmos","plan","vla","cookoff","h100"]):\n'
    '                            intent = "cosmos"; break\n'
    '                    elif _wt.get("role") == "user":\n'
    '                        if any(k in _wp for k in ["pick","grab","xarm","arm","gripper","lighter","object","cube","cup"]):\n'
    '                            intent = "xarm"; break\n'
    '                        if any(k in _wp for k in ["cosmos","plan","cookoff","execute plan"]):\n'
    '                            intent = "cosmos"; break'
)
if p5_old in src:
    src = src.replace(p5_old, p5_new)
    changed.append("P5: WS context-aware intent")
else:
    print("WARN P5: WS intent not matched")

# PATCH 6: WS — pass history to LLM
p6_old = (
    "                if llm_provider:\n"
    "                    r = await llm_provider.generate_response(\n"
    "                        messages=[{\"role\":\"system\",\"content\":sys_prompt},\n"
    "                                  {\"role\":\"user\",\"content\":user_content}], temperature=0.7)"
)
p6_new = (
    "                if llm_provider:\n"
    "                    _wsh = [\n"
    "                        {\"role\": h[\"role\"], \"content\": str(h.get(\"content\",\"\"))[:600]}\n"
    "                        for h in data.get(\"conversation_history\",[])[-6:]\n"
    "                        if h.get(\"role\") in (\"user\",\"assistant\") and h.get(\"content\")\n"
    "                    ]\n"
    "                    r = await llm_provider.generate_response(\n"
    "                        messages=[{\"role\":\"system\",\"content\":sys_prompt}] + _wsh + [\n"
    "                                  {\"role\":\"user\",\"content\":user_content}], temperature=0.7)"
)
if p6_old in src:
    src = src.replace(p6_old, p6_new)
    changed.append("P6: WS LLM history")
else:
    print("WARN P6: WS LLM not matched")

# Ensure `import re` is present
if "import re" not in src[:500]:
    src = src.replace("import asyncio,", "import asyncio, re,", 1)
    changed.append("P0: import re")

print("Applied:", changed)
if changed:
    with open("/opt/nis-protocol/main_pi.py", "w", encoding="utf-8") as f:
        f.write(src)
    print("WRITTEN OK")
else:
    print("NOTHING WRITTEN")
