import socket, concurrent.futures, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

def check(ip, port=22, timeout=0.5):
    try:
        s = socket.create_connection((ip, port), timeout=timeout)
        s.close()
        return ip
    except:
        return None

def check_8085(ip, timeout=0.5):
    try:
        s = socket.create_connection((ip, 8085), timeout=timeout)
        s.close()
        return ip
    except:
        return None

print("Scanning 192.168.1.x for SSH (port 22) and agent (port 8085)...")
with concurrent.futures.ThreadPoolExecutor(max_workers=50) as ex:
    ips = [f'192.168.1.{i}' for i in range(1, 255)]
    ssh_results = list(ex.map(check, ips))
    agent_results = list(ex.map(check_8085, ips))

ssh_hosts = [r for r in ssh_results if r]
agent_hosts = [r for r in agent_results if r]

print(f"SSH hosts:   {ssh_hosts}")
print(f"Agent 8085:  {agent_hosts}")
