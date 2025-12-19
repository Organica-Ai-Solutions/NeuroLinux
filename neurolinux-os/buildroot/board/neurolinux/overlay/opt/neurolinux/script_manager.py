#!/usr/bin/env python3
"""
NeuroLinux Script Manager - Persistent automation scripts
Scripts survive reboots and can be scheduled
"""

import os
import json
import time
import asyncio
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from croniter import croniter

SCRIPTS_DIR = Path("/opt/neurolinux/scripts")
SCRIPTS_DB = Path("/var/lib/neurolinux/scripts.json")

@dataclass
class Script:
    name: str
    code: str
    language: str = "python"
    description: str = ""
    schedule: str = ""  # Cron expression
    enabled: bool = True
    created_at: str = ""
    updated_at: str = ""
    last_run: str = ""
    run_count: int = 0
    last_result: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "code": self.code,
            "language": self.language,
            "description": self.description,
            "schedule": self.schedule,
            "enabled": self.enabled,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_run": self.last_run,
            "run_count": self.run_count,
            "last_result": self.last_result
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'Script':
        return cls(**data)


class ScriptManager:
    """Manages persistent automation scripts"""
    
    def __init__(self):
        self.scripts: Dict[str, Script] = {}
        self._scheduler_running = False
        self._scheduler_thread = None
        self._load_scripts()
    
    def _load_scripts(self):
        """Load scripts from disk"""
        # Load from JSON database
        if SCRIPTS_DB.exists():
            try:
                with open(SCRIPTS_DB, 'r') as f:
                    data = json.load(f)
                    for name, script_data in data.get("scripts", {}).items():
                        self.scripts[name] = Script.from_dict(script_data)
                print(f"✅ Loaded {len(self.scripts)} scripts from database")
            except Exception as e:
                print(f"⚠️ Failed to load scripts: {e}")
        
        # Also load from scripts directory
        SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
        for script_file in SCRIPTS_DIR.glob("*.py"):
            name = script_file.stem
            if name not in self.scripts:
                try:
                    code = script_file.read_text()
                    self.scripts[name] = Script(
                        name=name,
                        code=code,
                        language="python",
                        created_at=datetime.now().isoformat()
                    )
                except:
                    pass
    
    def _save_scripts(self):
        """Save scripts to disk"""
        SCRIPTS_DB.parent.mkdir(parents=True, exist_ok=True)
        data = {"scripts": {name: s.to_dict() for name, s in self.scripts.items()}}
        with open(SCRIPTS_DB, 'w') as f:
            json.dump(data, f, indent=2)
        
        # Also save individual script files
        SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
        for name, script in self.scripts.items():
            if script.language == "python":
                script_file = SCRIPTS_DIR / f"{name}.py"
                script_file.write_text(script.code)
    
    def create(self, name: str, code: str, language: str = "python", 
               description: str = "", schedule: str = "") -> Script:
        """Create a new script"""
        now = datetime.now().isoformat()
        script = Script(
            name=name,
            code=code,
            language=language,
            description=description,
            schedule=schedule,
            created_at=now,
            updated_at=now
        )
        self.scripts[name] = script
        self._save_scripts()
        return script
    
    def update(self, name: str, **kwargs) -> Optional[Script]:
        """Update an existing script"""
        if name not in self.scripts:
            return None
        
        script = self.scripts[name]
        for key, value in kwargs.items():
            if hasattr(script, key):
                setattr(script, key, value)
        script.updated_at = datetime.now().isoformat()
        self._save_scripts()
        return script
    
    def delete(self, name: str) -> bool:
        """Delete a script"""
        if name not in self.scripts:
            return False
        
        del self.scripts[name]
        self._save_scripts()
        
        # Remove file
        script_file = SCRIPTS_DIR / f"{name}.py"
        if script_file.exists():
            script_file.unlink()
        
        return True
    
    def get(self, name: str) -> Optional[Script]:
        """Get a script by name"""
        return self.scripts.get(name)
    
    def list(self) -> List[Dict]:
        """List all scripts"""
        return [s.to_dict() for s in self.scripts.values()]
    
    def run(self, name: str, timeout: int = 30) -> Dict[str, Any]:
        """Run a script"""
        script = self.scripts.get(name)
        if not script:
            return {"success": False, "error": f"Script not found: {name}"}
        
        result = self._execute(script, timeout)
        
        # Update script stats
        script.last_run = datetime.now().isoformat()
        script.run_count += 1
        script.last_result = result
        self._save_scripts()
        
        return result
    
    def _execute(self, script: Script, timeout: int = 30) -> Dict[str, Any]:
        """Execute a script"""
        import io
        import sys
        from contextlib import redirect_stdout, redirect_stderr
        import concurrent.futures
        
        start_time = time.time()
        
        try:
            if script.language == "python":
                # Create safe globals with robot API
                safe_globals = self._create_globals()
                
                stdout_capture = io.StringIO()
                stderr_capture = io.StringIO()
                
                def run_code():
                    compiled = compile(script.code, f'<{script.name}>', 'exec')
                    with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
                        exec(compiled, safe_globals, {})
                
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(run_code)
                    try:
                        future.result(timeout=timeout)
                        return {
                            "success": True,
                            "output": stdout_capture.getvalue(),
                            "error": stderr_capture.getvalue(),
                            "execution_time": time.time() - start_time
                        }
                    except concurrent.futures.TimeoutError:
                        return {
                            "success": False,
                            "output": stdout_capture.getvalue(),
                            "error": "Execution timeout",
                            "execution_time": timeout
                        }
            
            elif script.language == "shell":
                import subprocess
                result = subprocess.run(
                    script.code, shell=True, capture_output=True, text=True, timeout=timeout
                )
                return {
                    "success": result.returncode == 0,
                    "output": result.stdout,
                    "error": result.stderr,
                    "execution_time": time.time() - start_time
                }
            
            else:
                return {"success": False, "error": f"Unsupported language: {script.language}"}
        
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "execution_time": time.time() - start_time
            }
    
    def _create_globals(self) -> Dict:
        """Create safe globals with robot API"""
        import math, random, json as json_mod, time as time_mod, datetime as dt_mod
        import requests
        
        CORE_URL = "http://localhost:8080"
        
        class Robot:
            @staticmethod
            def sensors():
                try: return requests.get(f"{CORE_URL}/v4/sensors/all", timeout=5).json()
                except: return {"error": "Failed"}
            
            @staticmethod
            def imu():
                try: return requests.get(f"{CORE_URL}/v4/sensors/imu", timeout=5).json()
                except: return {"error": "Failed"}
            
            @staticmethod
            def gps():
                try: return requests.get(f"{CORE_URL}/v4/sensors/gps", timeout=5).json()
                except: return {"error": "Failed"}
            
            @staticmethod
            def motor(left, right):
                try: return requests.post(f"{CORE_URL}/v4/robotics/motor", params={"left": left, "right": right}, timeout=5).json()
                except: return {"error": "Failed"}
            
            @staticmethod
            def stop():
                return Robot.motor(0, 0)
            
            @staticmethod
            def arm(joint, angle):
                try: return requests.post(f"{CORE_URL}/v4/robotics/arm", params={"joint": joint, "angle": angle}, timeout=5).json()
                except: return {"error": "Failed"}
            
            @staticmethod
            def gripper(action):
                try: return requests.post(f"{CORE_URL}/v4/robotics/gripper", params={"action": action}, timeout=5).json()
                except: return {"error": "Failed"}
            
            @staticmethod
            def speak(text):
                try: return requests.post("http://localhost:8003/speak", json={"text": text}, timeout=10).json()
                except: return {"error": "Failed"}
            
            @staticmethod
            def chat(message):
                try: return requests.post(f"{CORE_URL}/v4/nis/chat", params={"message": message}, timeout=30).json()
                except: return {"error": "Failed"}
        
        return {
            '__builtins__': {
                'True': True, 'False': False, 'None': None,
                'int': int, 'float': float, 'str': str, 'bool': bool,
                'list': list, 'dict': dict, 'tuple': tuple, 'set': set,
                'abs': abs, 'round': round, 'pow': pow, 'sum': sum, 'min': min, 'max': max,
                'range': range, 'enumerate': enumerate, 'zip': zip, 'len': len,
                'print': print, 'type': type, 'isinstance': isinstance,
            },
            'robot': Robot,
            'Robot': Robot,
            'math': math,
            'random': random,
            'json': json_mod,
            'time': time_mod,
            'datetime': dt_mod,
        }
    
    # === SCHEDULER ===
    
    def start_scheduler(self):
        """Start the script scheduler"""
        if self._scheduler_running:
            return
        
        self._scheduler_running = True
        self._scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._scheduler_thread.start()
        print("✅ Script scheduler started")
    
    def stop_scheduler(self):
        """Stop the script scheduler"""
        self._scheduler_running = False
    
    def _scheduler_loop(self):
        """Scheduler main loop"""
        try:
            from croniter import croniter
            HAS_CRONITER = True
        except ImportError:
            HAS_CRONITER = False
            print("⚠️ croniter not available - scheduling disabled")
            return
        
        while self._scheduler_running:
            now = datetime.now()
            
            for name, script in self.scripts.items():
                if not script.enabled or not script.schedule:
                    continue
                
                try:
                    cron = croniter(script.schedule, now)
                    next_run = cron.get_prev(datetime)
                    
                    # Check if should run (within last minute)
                    if (now - next_run).total_seconds() < 60:
                        # Check if already ran this minute
                        if script.last_run:
                            last = datetime.fromisoformat(script.last_run)
                            if (now - last).total_seconds() < 60:
                                continue
                        
                        print(f"⏰ Running scheduled script: {name}")
                        self.run(name)
                except Exception as e:
                    print(f"Scheduler error for {name}: {e}")
            
            time.sleep(30)  # Check every 30 seconds


# Singleton
_script_manager = None

def get_script_manager() -> ScriptManager:
    global _script_manager
    if _script_manager is None:
        _script_manager = ScriptManager()
    return _script_manager
