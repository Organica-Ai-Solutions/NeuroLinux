#!/usr/bin/env python3
import urllib.request, json

HOST = "http://192.168.1.163:8000"

# Get all routes
r = urllib.request.urlopen(HOST + "/openapi.json", timeout=10)
spec = json.loads(r.read())
paths = list(spec.get("paths", {}).keys())

# Show cosmos/cookoff routes
print("Cosmos/cookoff routes:")
for p in sorted(paths):
    if "cosmos" in p.lower() or "cookoff" in p.lower():
        print(f"  {p}")

print(f"\nTotal routes: {len(paths)}")
print("\nAll route prefixes:")
prefixes = set()
for p in paths:
    parts = p.strip("/").split("/")
    if parts:
        prefixes.add(parts[0])
for pf in sorted(prefixes):
    print(f"  /{pf}")
