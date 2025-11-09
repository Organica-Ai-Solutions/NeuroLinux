# Build All Phase 3 Components
# Builds neuroctl and first-contact binaries

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("debug", "release")]
    [string]$BuildType = "release"
)

$ErrorActionPreference = "Stop"

Write-Host "==================================" -ForegroundColor Cyan
Write-Host "  Phase 3: Building All Components" -ForegroundColor Cyan
Write-Host "==================================" -ForegroundColor Cyan
Write-Host ""

$startTime = Get-Date
$successCount = 0
$failCount = 0

# Build neuroctl
Write-Host "[1/2] Building neuroctl..." -ForegroundColor Yellow
try {
    Push-Location "neuroctl"
    
    if ($BuildType -eq "release") {
        cargo build --release
        $binary = "target\release\neuroctl.exe"
    } else {
        cargo build
        $binary = "target\debug\neuroctl.exe"
    }
    
    if (Test-Path $binary) {
        $size = (Get-Item $binary).Length / 1MB
        Write-Host "  ✓ neuroctl built successfully ($([math]::Round($size, 2)) MB)" -ForegroundColor Green
        $successCount++
    } else {
        Write-Host "  ✗ neuroctl binary not found" -ForegroundColor Red
        $failCount++
    }
    
    Pop-Location
} catch {
    Write-Host "  ✗ neuroctl build failed: $_" -ForegroundColor Red
    $failCount++
    Pop-Location
}

# Build first-contact
Write-Host "[2/2] Building first-contact..." -ForegroundColor Yellow
try {
    Push-Location "first-contact"
    
    if ($BuildType -eq "release") {
        cargo build --release
        $binary = "target\release\first-contact.exe"
    } else {
        cargo build
        $binary = "target\debug\first-contact.exe"
    }
    
    if (Test-Path $binary) {
        $size = (Get-Item $binary).Length / 1MB
        Write-Host "  ✓ first-contact built successfully ($([math]::Round($size, 2)) MB)" -ForegroundColor Green
        $successCount++
    } else {
        Write-Host "  ✗ first-contact binary not found" -ForegroundColor Red
        $failCount++
    }
    
    Pop-Location
} catch {
    Write-Host "  ✗ first-contact build failed: $_" -ForegroundColor Red
    $failCount++
    Pop-Location
}

# Summary
$endTime = Get-Date
$totalTime = ($endTime - $startTime).TotalSeconds

Write-Host ""
Write-Host "==================================" -ForegroundColor Cyan
Write-Host "  Build Summary" -ForegroundColor Cyan
Write-Host "==================================" -ForegroundColor Cyan
Write-Host "Successful: $successCount/2" -ForegroundColor $(if ($successCount -eq 2) { "Green" } else { "Yellow" })
Write-Host "Failed:     $failCount/2" -ForegroundColor $(if ($failCount -eq 0) { "Green" } else { "Red" })
Write-Host "Total Time: $([math]::Round($totalTime, 2))s" -ForegroundColor White
Write-Host ""

if ($successCount -eq 2) {
    Write-Host "✓ All Phase 3 components built successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Binaries location:" -ForegroundColor Yellow
    Write-Host "  neuroctl:       neuroctl\target\$BuildType\neuroctl.exe" -ForegroundColor Gray
    Write-Host "  first-contact:  first-contact\target\$BuildType\first-contact.exe" -ForegroundColor Gray
    exit 0
} else {
    Write-Host "⚠ Some components failed to build" -ForegroundColor Yellow
    exit 1
}
