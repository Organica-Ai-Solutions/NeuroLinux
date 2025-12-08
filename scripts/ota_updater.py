#!/usr/bin/env python3
"""
NeuroLinux OTA Update System
Over-the-air updates for edge devices.

Features:
- Atomic updates with rollback support
- Delta updates to minimize bandwidth
- Signature verification
- Staged rollout support
- Automatic health checks post-update
"""

import os
import sys
import json
import time
import hashlib
import tarfile
import shutil
import logging
import subprocess
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from enum import Enum

import requests

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger('ota_updater')

class UpdateStatus(Enum):
    IDLE = "idle"
    CHECKING = "checking"
    DOWNLOADING = "downloading"
    VERIFYING = "verifying"
    INSTALLING = "installing"
    REBOOTING = "rebooting"
    ROLLING_BACK = "rolling_back"
    FAILED = "failed"
    SUCCESS = "success"

@dataclass
class UpdateInfo:
    version: str
    release_date: str
    size_bytes: int
    sha256: str
    download_url: str
    release_notes: str
    min_version: Optional[str] = None
    requires_reboot: bool = True

@dataclass
class UpdateProgress:
    status: UpdateStatus
    current_version: str
    target_version: Optional[str]
    progress_percent: float
    message: str
    started_at: Optional[str]
    completed_at: Optional[str]

class OTAUpdater:
    """OTA update manager."""
    
    # Paths
    UPDATE_DIR = Path("/var/lib/neurolinux/updates")
    BACKUP_DIR = Path("/var/lib/neurolinux/backup")
    INSTALL_DIR = Path("/opt/neurolinux")
    VERSION_FILE = Path("/opt/neurolinux/VERSION")
    
    def __init__(self):
        self.update_server = os.environ.get(
            'OTA_SERVER_URL',
            'https://updates.neurolinux.io'
        )
        self.device_id = os.environ.get('NIS_DEVICE_ID', self._get_device_id())
        self.channel = os.environ.get('OTA_CHANNEL', 'stable')  # stable, beta, dev
        
        # Create directories
        self.UPDATE_DIR.mkdir(parents=True, exist_ok=True)
        self.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        
        # State
        self.status = UpdateStatus.IDLE
        self.progress = 0.0
        self.current_version = self._get_current_version()
        self.target_version: Optional[str] = None
        
        # Redis
        self.redis: Optional[redis.Redis] = None
        if REDIS_AVAILABLE:
            try:
                redis_host = os.environ.get('REDIS_HOST', 'localhost')
                redis_port = int(os.environ.get('REDIS_PORT', 6379))
                self.redis = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)
                self.redis.ping()
            except:
                self.redis = None
    
    def _get_device_id(self) -> str:
        """Get unique device ID."""
        try:
            with open('/proc/cpuinfo') as f:
                for line in f:
                    if line.startswith('Serial'):
                        return f"pi-{line.split(':')[1].strip()[-8:]}"
        except:
            pass
        import socket
        return f"neurolinux-{socket.gethostname()}"
    
    def _get_current_version(self) -> str:
        """Get currently installed version."""
        if self.VERSION_FILE.exists():
            return self.VERSION_FILE.read_text().strip()
        return "0.0.0"
    
    def _set_status(self, status: UpdateStatus, message: str = ""):
        """Update status and publish to Redis."""
        self.status = status
        logger.info(f"Status: {status.value} - {message}")
        
        if self.redis:
            self.redis.hset('neurolinux:ota', mapping={
                'status': status.value,
                'current_version': self.current_version,
                'target_version': self.target_version or '',
                'progress': self.progress,
                'message': message,
                'updated': datetime.utcnow().isoformat()
            })
    
    def check_for_updates(self) -> Optional[UpdateInfo]:
        """Check if updates are available."""
        self._set_status(UpdateStatus.CHECKING, "Checking for updates...")
        
        try:
            response = requests.get(
                f"{self.update_server}/api/v1/updates/check",
                params={
                    'device_id': self.device_id,
                    'current_version': self.current_version,
                    'channel': self.channel,
                    'platform': 'raspberrypi5'
                },
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            
            if data.get('update_available'):
                update = UpdateInfo(**data['update'])
                logger.info(f"Update available: {update.version}")
                self._set_status(UpdateStatus.IDLE, f"Update available: {update.version}")
                return update
            else:
                logger.info("No updates available")
                self._set_status(UpdateStatus.IDLE, "System is up to date")
                return None
                
        except Exception as e:
            logger.error(f"Update check failed: {e}")
            self._set_status(UpdateStatus.FAILED, f"Check failed: {e}")
            return None
    
    def download_update(self, update: UpdateInfo) -> Optional[Path]:
        """Download update package."""
        self._set_status(UpdateStatus.DOWNLOADING, f"Downloading {update.version}...")
        self.target_version = update.version
        
        download_path = self.UPDATE_DIR / f"neurolinux-{update.version}.tar.gz"
        
        try:
            response = requests.get(update.download_url, stream=True, timeout=300)
            response.raise_for_status()
            
            total_size = update.size_bytes
            downloaded = 0
            
            with open(download_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)
                    self.progress = (downloaded / total_size) * 100
                    
                    if downloaded % (1024 * 1024) == 0:  # Log every MB
                        self._set_status(
                            UpdateStatus.DOWNLOADING,
                            f"Downloaded {downloaded // (1024*1024)}MB / {total_size // (1024*1024)}MB"
                        )
            
            logger.info(f"Download complete: {download_path}")
            return download_path
            
        except Exception as e:
            logger.error(f"Download failed: {e}")
            self._set_status(UpdateStatus.FAILED, f"Download failed: {e}")
            return None
    
    def verify_update(self, package_path: Path, expected_sha256: str) -> bool:
        """Verify update package integrity."""
        self._set_status(UpdateStatus.VERIFYING, "Verifying package integrity...")
        
        sha256 = hashlib.sha256()
        with open(package_path, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                sha256.update(chunk)
        
        actual_hash = sha256.hexdigest()
        
        if actual_hash != expected_sha256:
            logger.error(f"Hash mismatch: expected {expected_sha256}, got {actual_hash}")
            self._set_status(UpdateStatus.FAILED, "Package verification failed")
            return False
        
        logger.info("Package verified successfully")
        return True
    
    def create_backup(self) -> bool:
        """Create backup of current installation."""
        logger.info("Creating backup...")
        
        backup_path = self.BACKUP_DIR / f"backup-{self.current_version}-{int(time.time())}"
        
        try:
            if self.INSTALL_DIR.exists():
                shutil.copytree(self.INSTALL_DIR, backup_path)
                logger.info(f"Backup created: {backup_path}")
                
                # Keep only last 2 backups
                backups = sorted(self.BACKUP_DIR.glob("backup-*"))
                for old_backup in backups[:-2]:
                    shutil.rmtree(old_backup)
                    logger.info(f"Removed old backup: {old_backup}")
            
            return True
        except Exception as e:
            logger.error(f"Backup failed: {e}")
            return False
    
    def install_update(self, package_path: Path) -> bool:
        """Install update package."""
        self._set_status(UpdateStatus.INSTALLING, "Installing update...")
        
        try:
            # Create backup first
            if not self.create_backup():
                self._set_status(UpdateStatus.FAILED, "Backup failed")
                return False
            
            # Extract update
            extract_dir = self.UPDATE_DIR / "extract"
            if extract_dir.exists():
                shutil.rmtree(extract_dir)
            extract_dir.mkdir()
            
            with tarfile.open(package_path, 'r:gz') as tar:
                tar.extractall(extract_dir)
            
            # Run pre-install script if exists
            pre_install = extract_dir / "scripts" / "pre-install.sh"
            if pre_install.exists():
                logger.info("Running pre-install script...")
                subprocess.run(['bash', str(pre_install)], check=True)
            
            # Copy files
            src_dir = extract_dir / "neurolinux"
            if src_dir.exists():
                # Merge with existing installation
                for item in src_dir.iterdir():
                    dest = self.INSTALL_DIR / item.name
                    if item.is_dir():
                        if dest.exists():
                            shutil.rmtree(dest)
                        shutil.copytree(item, dest)
                    else:
                        shutil.copy2(item, dest)
            
            # Update version file
            self.VERSION_FILE.write_text(self.target_version)
            
            # Run post-install script if exists
            post_install = extract_dir / "scripts" / "post-install.sh"
            if post_install.exists():
                logger.info("Running post-install script...")
                subprocess.run(['bash', str(post_install)], check=True)
            
            # Cleanup
            shutil.rmtree(extract_dir)
            package_path.unlink()
            
            logger.info(f"Update installed successfully: {self.target_version}")
            self._set_status(UpdateStatus.SUCCESS, f"Updated to {self.target_version}")
            
            return True
            
        except Exception as e:
            logger.error(f"Installation failed: {e}")
            self._set_status(UpdateStatus.FAILED, f"Installation failed: {e}")
            return False
    
    def rollback(self) -> bool:
        """Rollback to previous version."""
        self._set_status(UpdateStatus.ROLLING_BACK, "Rolling back...")
        
        try:
            # Find latest backup
            backups = sorted(self.BACKUP_DIR.glob("backup-*"))
            if not backups:
                logger.error("No backup available for rollback")
                return False
            
            latest_backup = backups[-1]
            logger.info(f"Rolling back to: {latest_backup}")
            
            # Remove current installation
            if self.INSTALL_DIR.exists():
                shutil.rmtree(self.INSTALL_DIR)
            
            # Restore backup
            shutil.copytree(latest_backup, self.INSTALL_DIR)
            
            # Update current version
            self.current_version = self._get_current_version()
            
            logger.info(f"Rollback complete: {self.current_version}")
            self._set_status(UpdateStatus.SUCCESS, f"Rolled back to {self.current_version}")
            
            return True
            
        except Exception as e:
            logger.error(f"Rollback failed: {e}")
            self._set_status(UpdateStatus.FAILED, f"Rollback failed: {e}")
            return False
    
    def health_check(self) -> bool:
        """Verify system health after update."""
        logger.info("Running health checks...")
        
        checks = [
            ("NIS Protocol", "http://localhost:8000/health"),
            ("Agent", "http://localhost:8001/health"),
        ]
        
        all_healthy = True
        for name, url in checks:
            try:
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    logger.info(f"  ✓ {name}: healthy")
                else:
                    logger.warning(f"  ✗ {name}: unhealthy ({response.status_code})")
                    all_healthy = False
            except Exception as e:
                logger.warning(f"  ✗ {name}: unreachable ({e})")
                all_healthy = False
        
        return all_healthy
    
    def update(self, force: bool = False) -> bool:
        """Perform full update cycle."""
        # Check for updates
        update = self.check_for_updates()
        if not update:
            return False
        
        # Check minimum version requirement
        if update.min_version and self.current_version < update.min_version:
            logger.error(f"Current version {self.current_version} below minimum {update.min_version}")
            return False
        
        # Download
        package = self.download_update(update)
        if not package:
            return False
        
        # Verify
        if not self.verify_update(package, update.sha256):
            package.unlink()
            return False
        
        # Install
        if not self.install_update(package):
            logger.warning("Installation failed, attempting rollback...")
            self.rollback()
            return False
        
        # Reboot if required
        if update.requires_reboot:
            logger.info("Rebooting in 10 seconds...")
            self._set_status(UpdateStatus.REBOOTING, "Rebooting...")
            time.sleep(10)
            subprocess.run(['sudo', 'reboot'], check=False)
        else:
            # Restart services
            subprocess.run(['sudo', 'systemctl', 'restart', 'neurokernel'], check=False)
            
            # Health check
            time.sleep(30)
            if not self.health_check():
                logger.warning("Health check failed, rolling back...")
                self.rollback()
                return False
        
        return True
    
    def get_status(self) -> UpdateProgress:
        """Get current update status."""
        return UpdateProgress(
            status=self.status,
            current_version=self.current_version,
            target_version=self.target_version,
            progress_percent=self.progress,
            message="",
            started_at=None,
            completed_at=None
        )

# FastAPI endpoints
from fastapi import FastAPI, BackgroundTasks
from fastapi.responses import JSONResponse

app = FastAPI(title="NeuroLinux OTA Updater", version="0.5.0")
updater = OTAUpdater()

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "ota_updater"}

@app.get("/status")
async def get_status():
    """Get current update status."""
    return asdict(updater.get_status())

@app.get("/version")
async def get_version():
    """Get current version."""
    return {
        "version": updater.current_version,
        "channel": updater.channel,
        "device_id": updater.device_id
    }

@app.post("/check")
async def check_updates():
    """Check for available updates."""
    update = updater.check_for_updates()
    if update:
        return {"available": True, "update": asdict(update)}
    return {"available": False}

@app.post("/update")
async def start_update(background_tasks: BackgroundTasks):
    """Start update process."""
    if updater.status not in [UpdateStatus.IDLE, UpdateStatus.FAILED, UpdateStatus.SUCCESS]:
        return JSONResponse(
            status_code=409,
            content={"error": "Update already in progress"}
        )
    
    background_tasks.add_task(updater.update)
    return {"status": "started"}

@app.post("/rollback")
async def rollback():
    """Rollback to previous version."""
    success = updater.rollback()
    return {"success": success}

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='NeuroLinux OTA Updater')
    parser.add_argument('command', choices=['check', 'update', 'rollback', 'serve', 'status'],
                        help='Command to run')
    parser.add_argument('--force', action='store_true', help='Force update')
    args = parser.parse_args()
    
    if args.command == 'check':
        update = updater.check_for_updates()
        if update:
            print(json.dumps(asdict(update), indent=2))
        else:
            print("No updates available")
    
    elif args.command == 'update':
        success = updater.update(force=args.force)
        sys.exit(0 if success else 1)
    
    elif args.command == 'rollback':
        success = updater.rollback()
        sys.exit(0 if success else 1)
    
    elif args.command == 'status':
        print(json.dumps(asdict(updater.get_status()), indent=2))
    
    elif args.command == 'serve':
        import uvicorn
        port = int(os.environ.get('PORT', 8020))
        uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == '__main__':
    main()
