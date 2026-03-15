import urllib.request, json

for port in [8100,8101,8200,8201,8300,8301,8400,8401]:
    try:
        r = urllib.request.urlopen("http://localhost:" + str(port) + "/health", timeout=3)
        d = json.loads(r.read())
        print("  :" + str(port) + " UP  " + str(d.get("model", d.get("status", "?"))))
    except Exception as e:
        print("  :" + str(port) + " DOWN  " + str(e)[:60])
