"""Runs ON THE PI — patches NIS chat to post-process identity. Minimal, safe patch."""
import re

with open('/opt/nis-protocol/main_pi.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Ensure 're' is imported at top
has_re = any(line.strip() in ('import re', 'import re\n') or line.startswith('import re,') for line in lines[:30])
if not has_re:
    for i, line in enumerate(lines):
        if line.startswith('import asyncio'):
            lines.insert(i + 1, 'import re\n')
            print('Added: import re')
            break

# Find the return block inside the LLM chat block we inserted
# Look for:   "provider":        r.get("provider", "unknown"),
# and replace that specific return dict
TARGET_RETURN = '                "provider":        r.get("provider", "unknown"),\n'
REPLACEMENT_RETURN = '                "provider":        "NeuroLinux NIS v4.0",\n'

# Find the line that has: "response":        r.get("content", "No response"),
# Insert post-processing lines before the return
found = False
for i, line in enumerate(lines):
    if '"response":        r.get("content", "No response"),' in line:
        # Check we're in the right block (general chat LLM block, not WS block)
        # Look back a few lines for the sys_prompt marker
        ctx = ''.join(lines[max(0,i-20):i])
        if 'General chat intent' in ctx or 'NIS Protocol v4.0' in ctx:
            # Replace just this return block
            lines[i] = line.replace(
                'r.get("content", "No response")',
                '_nis_clean(r.get("content", "No response"))'
            )
            found = True
            print(f'Patched response line {i+1}')
            break

if not found:
    print('Target return line not found — searching for context...')
    for i, line in enumerate(lines):
        if '"response":' in line and 'r.get' in line:
            print(f'  line {i+1}: {line.rstrip()}')
    exit(1)

# Fix provider line
fixed_provider = False
for i, line in enumerate(lines):
    if TARGET_RETURN in line:
        ctx = ''.join(lines[max(0,i-25):i])
        if 'General chat intent' in ctx or '_nis_clean' in ''.join(lines[max(0,i-10):i+1]):
            lines[i] = REPLACEMENT_RETURN
            fixed_provider = True
            print(f'Patched provider line {i+1}')
            break

# Add _nis_clean helper function near the top (after imports)
helper = (
    '\ndef _nis_clean(text: str) -> str:\n'
    '    """Normalise LLM self-references to NIS Protocol identity."""\n'
    '    text = re.sub(r"I\'m Claude,?\\s*an AI assistant created by Anthropic",\n'
    '                  "I\'m NIS Protocol v4.0, an agentic AI OS by Organica AI Solutions", text, flags=re.IGNORECASE)\n'
    '    text = re.sub(r"I am Claude,?\\s*an AI (assistant )?made by Anthropic",\n'
    '                  "I am NIS Protocol v4.0, an agentic AI OS by Organica AI Solutions", text, flags=re.IGNORECASE)\n'
    '    text = re.sub(r"(created|made|developed|built) by Anthropic",\n'
    '                  "developed by Organica AI Solutions", text, flags=re.IGNORECASE)\n'
    '    text = re.sub(r"\\bClaude\\b", "NIS Protocol", text)\n'
    '    text = re.sub(r"\\bAnthropic\\b", "Organica AI Solutions", text)\n'
    '    return text\n'
)

# Insert helper before @app definition
inserted_helper = False
for i, line in enumerate(lines):
    if line.startswith('app = FastAPI('):
        lines.insert(i, helper)
        inserted_helper = True
        print(f'Inserted _nis_clean helper before line {i+1}')
        break

if not inserted_helper:
    # fallback: insert before first @app.post
    for i, line in enumerate(lines):
        if line.startswith('@app.'):
            lines.insert(i, helper)
            inserted_helper = True
            print(f'Inserted _nis_clean helper (fallback) before line {i+1}')
            break

with open('/opt/nis-protocol/main_pi.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print(f'Done. Total lines: {len(lines)}')
print('PATCHED OK')
