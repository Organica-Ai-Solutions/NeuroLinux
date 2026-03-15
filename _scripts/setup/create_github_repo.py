"""
Create GitHub repo and push cookoff_repo.
Update GITHUB_TOKEN with a personal access token that has 'repo' scope.
Get one at: https://github.com/settings/tokens/new
"""
import urllib.request, json, subprocess, sys

# ─── SET YOUR GITHUB TOKEN HERE ────────────────────────────────────────
GITHUB_TOKEN = ""   # <-- paste your token here
GITHUB_USER  = ""   # <-- your GitHub username
REPO_NAME    = "nis-protocol-cosmos-cookoff"
# ────────────────────────────────────────────────────────────────────────

if not GITHUB_TOKEN or not GITHUB_USER:
    print("ERROR: Set GITHUB_TOKEN and GITHUB_USER in this script.")
    print("Get a token at: https://github.com/settings/tokens/new")
    print("Required scope: repo")
    sys.exit(1)

# Create repo
payload = json.dumps({
    "name": REPO_NAME,
    "description": "NeuroLinux: NVIDIA Cosmos Reason2 drives xArm pick-and-place on Raspberry Pi",
    "private": False,
    "auto_init": False
}).encode()

req = urllib.request.Request(
    "https://api.github.com/user/repos",
    data=payload,
    headers={
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
        "Content-Type": "application/json"
    }
)
try:
    resp = json.loads(urllib.request.urlopen(req).read())
    clone_url = resp.get('clone_url', '')
    html_url  = resp.get('html_url', '')
    print(f"Repo created: {html_url}")
except urllib.error.HTTPError as e:
    body = json.loads(e.read())
    if body.get('errors', [{}])[0].get('message', '').startswith('name already exists'):
        clone_url = f"https://github.com/{GITHUB_USER}/{REPO_NAME}.git"
        html_url  = f"https://github.com/{GITHUB_USER}/{REPO_NAME}"
        print(f"Repo already exists: {html_url}")
    else:
        print(f"Error creating repo: {body}")
        sys.exit(1)

# Add remote and push
auth_url = clone_url.replace("https://", f"https://{GITHUB_USER}:{GITHUB_TOKEN}@")
repo_dir = r"C:\Users\DiegoTorres\Desktop\cookoff_repo"

# Set remote
result = subprocess.run(['git', 'remote', 'remove', 'origin'], cwd=repo_dir,
                        capture_output=True)
result = subprocess.run(['git', 'remote', 'add', 'origin', clone_url], cwd=repo_dir,
                        capture_output=True, text=True)
print("Remote set:", result.returncode)

# Push
result = subprocess.run(
    ['git', 'push', '-u', 'origin', 'main', '--force'],
    cwd=repo_dir,
    env={**__import__('os').environ, 
         'GIT_ASKPASS': 'echo',
         'GIT_USERNAME': GITHUB_USER,
         'GIT_PASSWORD': GITHUB_TOKEN},
    capture_output=True, text=True
)
print("Push stdout:", result.stdout)
print("Push stderr:", result.stderr[:200])
print("Push returncode:", result.returncode)

if result.returncode == 0:
    print(f"\nSUCCESS! Repo URL: {html_url}")
    print(f"Submit this URL in the cookoff form.")
