"""Runs ON THE PI — patches the NIS chat response to use NIS identity."""
import re

with open('/opt/nis-protocol/main_pi.py', 'r', encoding='utf-8') as f:
    content = f.read()

OLD = (
    '            r = await llm_provider.generate_response(\n'
    '                messages=[\n'
    '                    {"role": "system", "content": sys_prompt},\n'
    '                    {"role": "user",   "content": message},\n'
    '                ],\n'
    '                temperature=0.7,\n'
    '            )\n'
    '            return {\n'
    '                "response":        r.get("content", "No response"),\n'
    '                "user_id":         request.user_id,\n'
    '                "conversation_id": conv_id,\n'
    '                "timestamp":       time.time(),\n'
    '                "provider":        r.get("provider", "unknown"),\n'
    '                "real_ai":         r.get("real_ai", True),\n'
    '                "model":           r.get("model", "unknown"),\n'
    '                "intent":          intent,\n'
    '            }\n'
)

NEW = (
    '            r = await llm_provider.generate_response(\n'
    '                messages=[\n'
    '                    {"role": "system", "content": sys_prompt},\n'
    '                    {"role": "user",   "content": message},\n'
    '                ],\n'
    '                temperature=0.7,\n'
    '            )\n'
    '            resp_text = r.get("content", "No response")\n'
    '            resp_text = re.sub(\n'
    '                r"I\'m Claude,?\\s*an AI assistant created by Anthropic",\n'
    '                "I\'m NIS Protocol v4.0, an agentic AI OS by Organica AI Solutions",\n'
    '                resp_text, flags=re.IGNORECASE)\n'
    '            resp_text = re.sub(\n'
    '                r"I am Claude,?\\s*an AI (assistant )?made by Anthropic",\n'
    '                "I am NIS Protocol v4.0, an agentic AI OS by Organica AI Solutions",\n'
    '                resp_text, flags=re.IGNORECASE)\n'
    '            resp_text = re.sub(r"(created|made|developed|built) by Anthropic",\n'
    '                "developed by Organica AI Solutions", resp_text, flags=re.IGNORECASE)\n'
    '            resp_text = re.sub(r"\\bClaude\\b", "NIS Protocol", resp_text)\n'
    '            resp_text = re.sub(r"\\bAnthropic\\b", "Organica AI Solutions", resp_text)\n'
    '            return {\n'
    '                "response":        resp_text,\n'
    '                "user_id":         request.user_id,\n'
    '                "conversation_id": conv_id,\n'
    '                "timestamp":       time.time(),\n'
    '                "provider":        "NeuroLinux NIS v4.0",\n'
    '                "real_ai":         r.get("real_ai", True),\n'
    '                "model":           r.get("model", "unknown"),\n'
    '                "intent":          intent,\n'
    '            }\n'
)

if OLD in content:
    import re as _re  # ensure re is imported in main_pi.py too
    # Add re import if missing
    if '\nimport re\n' not in content and 'import re,' not in content:
        content = content.replace('import asyncio\n', 'import asyncio\nimport re\n', 1)
    content = content.replace(OLD, NEW)
    with open('/opt/nis-protocol/main_pi.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print('PATCHED OK')
else:
    # Debug: show what's in the LLM block
    idx = content.find('r = await llm_provider.generate_response')
    while idx != -1:
        block = content[max(0, idx-20):idx+400]
        if 'sys_prompt' in block:
            print('CURRENT BLOCK:')
            print(repr(block))
            break
        idx = content.find('r = await llm_provider.generate_response', idx+1)
    if idx == -1:
        print('NOT FOUND')
