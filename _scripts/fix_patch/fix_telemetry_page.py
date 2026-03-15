"""Fix telemetry page to use real NIS :8000/system/metrics + /health instead of dead /v4/system/metrics."""
path = r'C:\Users\DiegoTorres\Desktop\NeuroLinux\phase4-distributed\neurohub-ui\src\app\telemetry\page.tsx'
with open(path, encoding='utf-8') as f:
    c = f.read()

# Replace /v4/system/metrics with /system/metrics
c = c.replace('/v4/system/metrics', '/system/metrics')

# Also fix any v4/security or v4/sensor stubs in this file
c = c.replace('/v4/', '/')

with open(path, 'w', encoding='utf-8') as f:
    f.write(c)

print('v4 references remaining:', c.count('/v4/'))
print('system/metrics present:', '/system/metrics' in c)
print('done')
