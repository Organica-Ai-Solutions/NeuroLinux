#!/usr/bin/env python3
"""
NeuroLinux OTA Update System
Over-the-air updates for NeuroLinux components
"""

import os
import sys
import json
import logging
import subprocess
import hashlib
import shutil
from datetime import datetime
from pathlib import Path

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger('neurolinux.ota')

# Configuration
UPDATE_SERVER = os.getenv('NEUROLINUX_UPDATE_SERVER', 'https://updates.neurolinux.ai')
LOCAL_VERSION_FILE = '/etc/neurolinux/version.json'
BACKUP_DIR = '/var/backups/neurolinux'
COMPONENTS = {
    'neurolinux-core': '/opt/neurolinux/neurolinux_core.py',
    'neurohub-ui': '/home/pi/neurohub-ui',
    'nis-protocol': '/opt/nis-protocol',
    'neurolinux-panel': '/opt/neurolinux/neurolinux-panel.py',
}

class OTAUpdater:
    def __init__(self):
        self.current_version = self.get_current_version()
        self.update_history = []
        
    def get_current_version(self) -> dict:
        """Get current installed versions"""
        try:
            if os.path.exists(LOCAL_VERSION_FILE):
                with open(LOCAL_VERSION_FILE, 'r') as f:
                    return json.load(f)
        except:
            pass
        
        # Default version info
        return {
            'neurolinux': '0.5.0-alpha',
            'nis-protocol': '4.0.1',
            'neurohub-ui': '1.0.0',
            'last_update': None,
            'components': {}
        }
    
    def save_version(self, version: dict):
        """Save version info"""
        os.makedirs(os.path.dirname(LOCAL_VERSION_FILE), exist_ok=True)
        with open(LOCAL_VERSION_FILE, 'w') as f:
            json.dump(version, f, indent=2)
    
    def check_for_updates(self) -> dict:
        """Check if updates are available"""
        logger.info('Checking for updates...')
        
        # For now, check GitHub releases
        updates = {
            'available': False,
            'components': [],
            'current': self.current_version,
            'checked_at': datetime.now().isoformat()
        }
        
        if HAS_REQUESTS:
            try:
                # Check NIS Protocol releases
                resp = requests.get(
                    'https://api.github.com/repos/Organica-Ai-Solutions/NIS_Protocol/releases/latest',
                    timeout=10
                )
                if resp.status_code == 200:
                    release = resp.json()
                    latest = release.get('tag_name', '').lstrip('v')
                    current = self.current_version.get('nis-protocol', '0.0.0')
                    if latest and latest != current:
                        updates['available'] = True
                        updates['components'].append({
                            'name': 'nis-protocol',
                            'current': current,
                            'latest': latest,
                            'url': release.get('html_url')
                        })
            except Exception as e:
                logger.warning(f'Failed to check NIS Protocol updates: {e}')
        
        return updates
    
    def backup_component(self, component: str) -> str:
        """Backup a component before updating"""
        if component not in COMPONENTS:
            return None
        
        source = COMPONENTS[component]
        if not os.path.exists(source):
            return None
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_path = f'{BACKUP_DIR}/{component}_{timestamp}'
        os.makedirs(BACKUP_DIR, exist_ok=True)
        
        if os.path.isdir(source):
            shutil.copytree(source, backup_path)
        else:
            shutil.copy2(source, backup_path)
        
        logger.info(f'Backed up {component} to {backup_path}')
        return backup_path
    
    def update_from_git(self, repo_path: str, branch: str = 'main') -> bool:
        """Update a component from git"""
        if not os.path.exists(repo_path):
            return False
        
        try:
            # Stash any local changes
            subprocess.run(['git', 'stash'], cwd=repo_path, capture_output=True)
            
            # Pull latest
            result = subprocess.run(
                ['git', 'pull', 'origin', branch],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                logger.info(f'Updated {repo_path} from git')
                return True
            else:
                logger.error(f'Git pull failed: {result.stderr}')
                return False
        except Exception as e:
            logger.error(f'Git update failed: {e}')
            return False
    
    def update_neurohub_ui(self) -> bool:
        """Update NeuroHub UI"""
        ui_path = COMPONENTS['neurohub-ui']
        
        # Backup first
        self.backup_component('neurohub-ui')
        
        # Pull latest and rebuild
        if self.update_from_git(ui_path):
            try:
                # Rebuild
                subprocess.run(['npm', 'run', 'build'], cwd=ui_path, capture_output=True)
                # Restart service
                subprocess.run(['sudo', 'systemctl', 'restart', 'neurohub-ui'])
                return True
            except Exception as e:
                logger.error(f'Failed to rebuild UI: {e}')
        return False
    
    def update_system_packages(self) -> dict:
        """Update system packages"""
        result = {'success': False, 'updated': [], 'errors': []}
        
        try:
            # Update package list
            subprocess.run(['sudo', 'apt-get', 'update'], capture_output=True)
            
            # Upgrade packages
            proc = subprocess.run(
                ['sudo', 'apt-get', 'upgrade', '-y'],
                capture_output=True,
                text=True
            )
            
            result['success'] = proc.returncode == 0
            if proc.returncode != 0:
                result['errors'].append(proc.stderr)
        except Exception as e:
            result['errors'].append(str(e))
        
        return result
    
    def rollback(self, component: str, backup_path: str) -> bool:
        """Rollback a component to a backup"""
        if not os.path.exists(backup_path):
            return False
        
        target = COMPONENTS.get(component)
        if not target:
            return False
        
        try:
            # Remove current
            if os.path.isdir(target):
                shutil.rmtree(target)
            else:
                os.remove(target)
            
            # Restore backup
            if os.path.isdir(backup_path):
                shutil.copytree(backup_path, target)
            else:
                shutil.copy2(backup_path, target)
            
            logger.info(f'Rolled back {component} from {backup_path}')
            return True
        except Exception as e:
            logger.error(f'Rollback failed: {e}')
            return False
    
    def get_status(self) -> dict:
        """Get OTA system status"""
        return {
            'current_version': self.current_version,
            'update_server': UPDATE_SERVER,
            'components': list(COMPONENTS.keys()),
            'backup_dir': BACKUP_DIR,
            'backups': self.list_backups(),
            'history': self.update_history[-10:]
        }
    
    def list_backups(self) -> list:
        """List available backups"""
        if not os.path.exists(BACKUP_DIR):
            return []
        
        backups = []
        for item in os.listdir(BACKUP_DIR):
            path = os.path.join(BACKUP_DIR, item)
            backups.append({
                'name': item,
                'path': path,
                'size': os.path.getsize(path) if os.path.isfile(path) else 'dir',
                'created': datetime.fromtimestamp(os.path.getctime(path)).isoformat()
            })
        return backups


# Create global instance
ota_updater = OTAUpdater()


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='NeuroLinux OTA Updater')
    parser.add_argument('command', choices=['check', 'status', 'update-system', 'backup'])
    parser.add_argument('--component', help='Component to backup')
    
    args = parser.parse_args()
    
    if args.command == 'check':
        updates = ota_updater.check_for_updates()
        print(json.dumps(updates, indent=2))
    
    elif args.command == 'status':
        status = ota_updater.get_status()
        print(json.dumps(status, indent=2))
    
    elif args.command == 'update-system':
        result = ota_updater.update_system_packages()
        print(json.dumps(result, indent=2))
    
    elif args.command == 'backup':
        if args.component:
            path = ota_updater.backup_component(args.component)
            print(f'Backup created: {path}')
        else:
            print('Specify --component')
