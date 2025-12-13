#!/usr/bin/env python3
"""
NeuroLinux Autonomous Service
Runs background AI tasks independently
"""

import time
import logging
import requests
import subprocess
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger('neurolinux.autonomous')

NIS_API = 'http://localhost:8000'
CORE_API = 'http://localhost:8080'

class AutonomousService:
    def __init__(self):
        self.behaviors = {
            'health_monitor': {'interval': 300, 'last_run': 0},
            'memory_cleanup': {'interval': 3600, 'last_run': 0},
            'learning_cycle': {'interval': 1800, 'last_run': 0},
        }
        self.history = []
    
    def run(self):
        logger.info('Autonomous Service started')
        while True:
            try:
                self.check_behaviors()
            except Exception as e:
                logger.error(f'Loop error: {e}')
            time.sleep(60)
    
    def check_behaviors(self):
        now = time.time()
        for name, b in self.behaviors.items():
            if now - b['last_run'] >= b['interval']:
                self.run_behavior(name)
                b['last_run'] = now
    
    def run_behavior(self, name):
        logger.info(f'Running: {name}')
        try:
            if name == 'health_monitor':
                self.health_monitor()
            elif name == 'memory_cleanup':
                self.memory_cleanup()
            elif name == 'learning_cycle':
                self.learning_cycle()
            self.history.append({'behavior': name, 'time': datetime.now().isoformat(), 'status': 'ok'})
        except Exception as e:
            logger.error(f'{name} failed: {e}')
            self.history.append({'behavior': name, 'time': datetime.now().isoformat(), 'status': 'error'})
    
    def health_monitor(self):
        try:
            r = requests.get(f'{CORE_API}/v4/system/metrics', timeout=5)
            m = r.json()
            if m.get('cpu_usage', 0) > 90:
                logger.warning(f"High CPU: {m['cpu_usage']}%")
            if m.get('temperature', 0) > 80:
                logger.warning(f"High temp: {m['temperature']}C")
        except:
            pass
    
    def memory_cleanup(self):
        subprocess.run(['find', '/tmp', '-type', 'f', '-mtime', '+1', '-delete'], capture_output=True)
        logger.info('Cleanup done')
    
    def learning_cycle(self):
        try:
            r = requests.post(f'{NIS_API}/chat/simple', 
                json={'message': 'Briefly reflect on system performance and suggest one improvement.'},
                timeout=30)
            result = r.json()
            logger.info(f"AI reflection: {result.get('response', '')[:100]}...")
        except:
            pass

if __name__ == '__main__':
    svc = AutonomousService()
    svc.run()
