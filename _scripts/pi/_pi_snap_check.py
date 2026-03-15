import urllib.request, json, base64

PI = "http://192.168.1.163:8085"
snap = json.loads(urllib.request.urlopen(PI + "/camera/snapshot", timeout=8).read())
img = snap.get("image_base64", "")
kb = len(base64.b64decode(img)) // 1024
print("snapshot:", kb, "KB  source=" + str(snap.get("source")))

if kb > 50:
    with open(r"C:\Users\DiegoTorres\Desktop\calib_photos\cam_live.jpg", "wb") as f:
        f.write(base64.b64decode(img))
    print("Camera OK - saved to cam_live.jpg")
else:
    print("Still black frame - try hitting /camera/snapshot again to wake it up")
    for i in range(5):
        import time; time.sleep(1)
        snap2 = json.loads(urllib.request.urlopen(PI + "/camera/snapshot", timeout=8).read())
        img2 = snap2.get("image_base64", "")
        kb2 = len(base64.b64decode(img2)) // 1024
        print("  retry", i+1, ":", kb2, "KB")
        if kb2 > 50:
            with open(r"C:\Users\DiegoTorres\Desktop\calib_photos\cam_live.jpg", "wb") as f:
                f.write(base64.b64decode(img2))
            print("  Camera OK on retry", i+1)
            break
