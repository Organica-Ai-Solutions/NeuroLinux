# NIS Protocol Integration for Windows

## Issue
The `nis_protocol` symlink points to a macOS path that doesn't exist on Windows:
```
/Users/diegofuego/Desktop/NIS_Protocol
```

## Solutions

### Option 1: Use WSL2 (Recommended)
1. Install WSL2 with Ubuntu:
   ```powershell
   wsl --install
   ```

2. Clone NIS Protocol in WSL:
   ```bash
   cd ~/Desktop
   git clone <NIS_Protocol_repo_url> NIS_Protocol
   ```

3. Create symlink in WSL:
   ```bash
   cd ~/Desktop/NeuroLinux/phase0-foundation
   ln -sf ~/Desktop/NIS_Protocol nis_protocol
   ```

### Option 2: Windows Directory Junction
1. Place NIS Protocol at:
   ```
   C:\Users\DiegoTorres\Desktop\NIS_Protocol
   ```

2. Create junction (run as Administrator):
   ```powershell
   cd C:\Users\DiegoTorres\Desktop\NeuroLinux\phase0-foundation
   Remove-Item nis_protocol -Force -ErrorAction SilentlyContinue
   cmd /c mklink /J nis_protocol C:\Users\DiegoTorres\Desktop\NIS_Protocol
   ```

### Option 3: Update Configuration
Update the bridge to use absolute Windows path:

Edit `nis_bridge_enhanced.py` and `setup_nis_integration.sh` to point to:
```
C:\Users\DiegoTorres\Desktop\NIS_Protocol
```

## Current Status
⚠️ NIS Protocol integration is **BROKEN** on Windows until one of the above solutions is implemented.

## Next Steps
1. Choose integration method
2. Verify NIS Protocol is accessible
3. Run integration tests
4. Update documentation
