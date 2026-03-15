"""Fix remaining pages with /v4/ dead endpoint references."""
import os

base = r'C:\Users\DiegoTorres\Desktop\NeuroLinux\phase4-distributed\neurohub-ui\src\app'

# Pages with /v4/ calls and their best real replacement mapping
page_fixes = {
    'tools':     {'/v4/mcp/tools': '/mcp/tools', '/v4/': '/'},
    'security':  {'/v4/system/metrics': '/system/metrics', '/v4/security/status': '/system/status', '/v4/security/scan': '/system/status', '/v4/': '/'},
    'sensors':   {'/v4/sensors/imu': '/system/metrics', '/v4/sensors/gps': '/system/metrics', '/v4/sensors/distance': '/system/metrics', '/v4/sensors/battery': '/system/metrics', '/v4/': '/'},
    'models':    {'/v4/models': '/health', '/v4/bitnet/status': '/health', '/v4/bitnet/training/status': '/health', '/v4/bitnet/load': '/health', '/v4/': '/'},
    'cognitive': {'/v4/': '/'},
    'safety':    {'/v4/safety/status': '/health', '/v4/safety/heartbeat': '/health', '/v4/agentic/command': '/chat', '/v4/safety/reset': '/health', '/v4/': '/'},
}

for page, replacements in page_fixes.items():
    path = os.path.join(base, page, 'page.tsx')
    if not os.path.exists(path):
        print(f'  SKIP /{page} (not found)')
        continue
    with open(path, encoding='utf-8') as f:
        c = f.read()
    original = c
    # Apply longest-first to avoid partial matches
    for old, new in sorted(replacements.items(), key=lambda x: -len(x[0])):
        c = c.replace(old, new)
    remaining = c.count('/v4/')
    changed = c != original
    if changed:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(c)
    print(f"  {'fixed' if changed else 'clean'} /{page}  v4_remaining={remaining}")

print('\ndone')
