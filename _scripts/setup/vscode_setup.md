# VS Code Setup for NIS Protocol Development

## Installation
1. Download VS Code: https://code.visualstudio.com/
2. Install (free, no account needed)

## Required Extensions
Install these extensions from Extensions tab (Ctrl+Shift+X):

### Core Development
- **Python** (Microsoft) - Python support
- **TypeScript and JavaScript Language Features** (Microsoft)
- **Tailwind CSS IntelliSense** (Brad Corn)
- **Prettier - Code formatter** (Prettier)
- **ESLint** (Microsoft)

### Remote Development
- **Remote - SSH** (Microsoft) - Connect to Pi/H100
- **Remote - Tunnels** (Microsoft) - Access code from anywhere

### AI Assistant (Free Options)
- **GitHub Copilot** (Free for students/teachers, $10/month otherwise)
- **Continue** (Free local LLM) - Use your own models
- **Codeium** (Free tier) - AI autocomplete

## Project Setup
1. Open VS Code
2. File > Open Folder > `C:\Users\DiegoTorres\Desktop\NIS_Protocol`
3. Open Terminal (Ctrl+`)
4. Activate Python env:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```

## SSH to Pi
1. Install Remote - SSH extension
2. Ctrl+Shift+P > "Remote-SSH: Open SSH Configuration File"
3. Add:
   ```
   Host pi
       HostName 192.168.1.163
       User neurolinux
       PasswordAuthentication yes
   ```
4. Ctrl+Shift+P > "Remote-SSH: Connect to Host" > "pi"

## Syncing Your Projects
Your current projects:
- `C:\Users\DiegoTorres\Desktop\NIS_Protocol` - Main codebase
- `C:\Users\DiegoTorres\Desktop\NeuroLinux\phase4-distributed\neurohub-ui` - UI

These are already local, just open them in VS Code.
