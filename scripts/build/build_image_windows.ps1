# NeuroLinux Ubuntu Image Builder — Windows Launcher
# Runs build_ubuntu_image.sh inside WSL2 or on the H100 via SSH
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File build_image_windows.ps1
#   powershell -ExecutionPolicy Bypass -File build_image_windows.ps1 -Target h100
#
param(
    [string]$Target = "wsl"   # "wsl" or "h100"
)

$REPO = "C:\Users\DiegoTorres\Desktop\NeuroLinux"
$H100_HOST = "awesome-gpu-name"
$H100_REMOTE_DIR = "/tmp/neurolinux-build"

Write-Host ""
Write-Host "══════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "  NeuroLinux Ubuntu 24.04 Image Builder" -ForegroundColor Cyan
Write-Host "══════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""

if ($Target -eq "h100") {
    # ── Build on H100 (has Linux, fast internet, lots of disk) ────────────────
    Write-Host "[H100] Building image on H100 server..." -ForegroundColor Blue

    Write-Host "  Syncing repo files to H100..." -ForegroundColor Gray
    # Create remote build dir
    ssh $H100_HOST "mkdir -p $H100_REMOTE_DIR/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux/static $H100_REMOTE_DIR/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux/drivers $H100_REMOTE_DIR/neurolinux-os/buildroot/board/neurolinux/overlay/etc/systemd/system"

    # Sync overlay files
    $OVERLAY = "$REPO\neurolinux-os\buildroot\board\neurolinux\overlay"
    $OPT = "$OVERLAY\opt\neurolinux"
    $ETC = "$OVERLAY\etc\systemd\system"

    $files = @(
        "$OPT\neurolinux_agent.py",
        "$OPT\cosmos_cookoff.py",
        "$OPT\camera_service.py",
        "$OPT\offline_llm.py",
        "$OPT\nis_integration.py",
        "$OPT\requirements.txt",
        "$OPT\first-boot.sh",
        "$OPT\static\index.html",
        "$OPT\drivers\xarm_hid.py",
        "$OPT\drivers\hiwonder_xarm.py",
        "$ETC\neurolinux-agent.service",
        "$ETC\camera.service",
        "$REPO\build_ubuntu_image.sh"
    )

    foreach ($f in $files) {
        if (Test-Path $f) {
            $name = Split-Path $f -Leaf
            # Determine remote subpath
            if ($f -like "*\static\*") {
                $remote = "$H100_REMOTE_DIR/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux/static/$name"
            } elseif ($f -like "*\drivers\*") {
                $remote = "$H100_REMOTE_DIR/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux/drivers/$name"
            } elseif ($f -like "*\system\*") {
                $remote = "$H100_REMOTE_DIR/neurolinux-os/buildroot/board/neurolinux/overlay/etc/systemd/system/$name"
            } elseif ($f -like "*build_ubuntu_image*") {
                $remote = "$H100_REMOTE_DIR/$name"
            } else {
                $remote = "$H100_REMOTE_DIR/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux/$name"
            }
            scp -q $f "${H100_HOST}:${remote}"
            Write-Host "  ✅ $name" -ForegroundColor Green
        } else {
            Write-Host "  ⚠  Missing: $f" -ForegroundColor Yellow
        }
    }

    Write-Host ""
    Write-Host "  Running build on H100 (takes ~15 min)..." -ForegroundColor Blue
    Write-Host "  Watch progress in this window..." -ForegroundColor Gray
    Write-Host ""

    ssh -t $H100_HOST "cd $H100_REMOTE_DIR && sudo bash build_ubuntu_image.sh"

    Write-Host ""
    Write-Host "  Downloading image from H100..." -ForegroundColor Blue
    scp "${H100_HOST}:${H100_REMOTE_DIR}/neurolinux-ubuntu-24.04-pi5.img.xz" "$REPO\"
    Write-Host "  ✅ Image saved to: $REPO\neurolinux-ubuntu-24.04-pi5.img.xz" -ForegroundColor Green

} elseif ($Target -eq "wsl") {
    # ── Build in WSL2 ─────────────────────────────────────────────────────────
    Write-Host "[WSL2] Building image in WSL2..." -ForegroundColor Blue

    # Check WSL is available
    wsl --status 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  ❌ WSL2 not available. Install it: wsl --install" -ForegroundColor Red
        Write-Host "  Or use H100: .\build_image_windows.ps1 -Target h100" -ForegroundColor Yellow
        exit 1
    }

    # Convert Windows path to WSL path
    $WSL_REPO = wsl wslpath -u $REPO.Replace('\', '/')
    $WSL_REPO = $WSL_REPO.Trim()

    Write-Host "  WSL repo path: $WSL_REPO" -ForegroundColor Gray
    Write-Host "  Running build (takes ~15 min, needs ~5GB free disk)..." -ForegroundColor Gray
    Write-Host ""

    wsl -e bash -c "cd '$WSL_REPO' && sudo bash build_ubuntu_image.sh"

    if ($LASTEXITCODE -eq 0) {
        Write-Host ""
        Write-Host "  ✅ Image ready: $REPO\neurolinux-ubuntu-24.04-pi5.img.xz" -ForegroundColor Green
    } else {
        Write-Host "  ❌ Build failed. Try H100: .\build_image_windows.ps1 -Target h100" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "Unknown target: $Target. Use 'wsl' or 'h100'" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "══════════════════════════════════════════════════" -ForegroundColor Green
Write-Host "  ✅ BUILD COMPLETE" -ForegroundColor Green
Write-Host "══════════════════════════════════════════════════" -ForegroundColor Green
Write-Host ""
Write-Host "  Flash with Raspberry Pi Imager:" -ForegroundColor White
Write-Host "  → Choose OS: Use custom image" -ForegroundColor Gray
Write-Host "  → Select: neurolinux-ubuntu-24.04-pi5.img.xz" -ForegroundColor Gray
Write-Host ""
Write-Host "  Before flashing, add WiFi credentials:" -ForegroundColor White
Write-Host "  → Create bootfs\neurolinux-wifi.txt with:" -ForegroundColor Gray
Write-Host "     WIFI_SSID=YourNetwork" -ForegroundColor Gray
Write-Host "     WIFI_PSK=YourPassword" -ForegroundColor Gray
Write-Host ""
Write-Host "  See FLASH_IMAGE.md for full instructions." -ForegroundColor White
Write-Host ""
