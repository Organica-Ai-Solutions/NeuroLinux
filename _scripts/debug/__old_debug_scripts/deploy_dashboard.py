import paramiko, sys, time

PI   = '192.168.1.163'
USER = 'pi'
PASS = 'neurolinux'

FILES = [
    (r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\static\index.html',
     '/opt/neurolinux/static/index.html'),
    (r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\neurolinux_agent.py',
     '/opt/neurolinux/neurolinux_agent.py'),
    (r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\cosmos_cookoff.py',
     '/opt/neurolinux/cosmos_cookoff.py'),
]

try:
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(PI, username=USER, password=PASS, timeout=10)
    print(f"Connected to {PI}")

    sftp = ssh.open_sftp()
    for src, dst in FILES:
        sftp.put(src, dst)
        print(f"  deployed: {dst}")
    sftp.close()

    _, out, err = ssh.exec_command('sudo systemctl restart neurolinux-agent 2>&1')
    out.channel.recv_exit_status()
    print("Agent restarted")

    time.sleep(4)

    _, out, err = ssh.exec_command('curl -s http://localhost:8085/health 2>/dev/null')
    health = out.read().decode().strip()
    print("Health:", health[:300])

    # Quick verify new endpoints exist
    _, out, err = ssh.exec_command('curl -s http://localhost:8085/system 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(\'docker:\', d[\'services\'].get(\'docker\',\'?\'), \'| nis:\', d[\'nis_reachable\'])"')
    syscheck = out.read().decode().strip()
    print("System check:", syscheck)

    ssh.close()
    print("DEPLOY OK")
except Exception as e:
    print("DEPLOY FAILED:", e)
    sys.exit(1)
