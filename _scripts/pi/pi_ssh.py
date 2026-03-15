#!/usr/bin/env python3
"""SSH helper — connects to Pi as neurolinux:neurolinux and runs commands."""
import paramiko, sys

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

def run(cmd, timeout=30):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PASS, timeout=10,
              allow_agent=False, look_for_keys=False)
    _, out, err = c.exec_command(cmd, timeout=timeout)
    stdout = out.read().decode()
    stderr = err.read().decode()
    c.close()
    return stdout, stderr

if __name__ == "__main__":
    cmd = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "echo connected && whoami"
    out, err = run(cmd)
    print(out)
    if err.strip():
        print("STDERR:", err[:300])
