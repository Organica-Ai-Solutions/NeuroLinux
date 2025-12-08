#!/usr/bin/env python3
"""
NeuroLinux Action Agent
Handles command execution and actuator control

Responsibilities:
- Execute commands from reasoning agent
- Control GPIO outputs
- Manage system actions
- Report action results
"""

import asyncio
import json
import logging
import os
import subprocess
from datetime import datetime
from typing import Dict, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("action-agent")

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))


class ActionAgent:
    """Agent for action execution"""
    
    def __init__(self):
        self.redis = None
        self.running = False
        self.action_queue: asyncio.Queue = asyncio.Queue()
        
    async def connect(self):
        """Connect to Redis"""
        try:
            import redis.asyncio as redis
            self.redis = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
            await self.redis.ping()
            logger.info("Connected to Redis")
            return True
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}")
            return False
    
    async def set_gpio(self, pin: int, value: int) -> bool:
        """Set GPIO pin value"""
        try:
            gpio_path = f"/sys/class/gpio/gpio{pin}"
            
            # Export if not exists
            if not os.path.exists(gpio_path):
                with open("/sys/class/gpio/export", "w") as f:
                    f.write(str(pin))
                await asyncio.sleep(0.1)
            
            # Set direction to output
            with open(f"{gpio_path}/direction", "w") as f:
                f.write("out")
            
            # Set value
            with open(f"{gpio_path}/value", "w") as f:
                f.write(str(value))
            
            logger.info(f"GPIO {pin} set to {value}")
            return True
            
        except Exception as e:
            logger.error(f"GPIO error: {e}")
            return False
    
    async def execute_system_command(self, command: str, args: list = None) -> Dict[str, Any]:
        """Execute a system command"""
        args = args or []
        result = {"success": False, "output": "", "error": ""}
        
        try:
            proc = await asyncio.create_subprocess_exec(
                command, *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
            
            result["success"] = proc.returncode == 0
            result["output"] = stdout.decode() if stdout else ""
            result["error"] = stderr.decode() if stderr else ""
            result["return_code"] = proc.returncode
            
        except asyncio.TimeoutError:
            result["error"] = "Command timed out"
        except Exception as e:
            result["error"] = str(e)
        
        return result
    
    async def handle_throttle(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle thermal throttling"""
        reason = params.get("reason", "unknown")
        logger.warning(f"Throttling requested: {reason}")
        
        # Reduce CPU frequency on Pi
        result = await self.execute_system_command(
            "sudo", ["cpufreq-set", "-g", "powersave"]
        )
        
        return {"action": "throttle", "reason": reason, "result": result}
    
    async def handle_cleanup(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle cleanup actions"""
        target = params.get("target", "memory")
        
        if target == "memory":
            # Clear caches
            result = await self.execute_system_command(
                "sudo", ["sh", "-c", "sync; echo 3 > /proc/sys/vm/drop_caches"]
            )
        elif target == "docker":
            result = await self.execute_system_command(
                "docker", ["system", "prune", "-f"]
            )
        else:
            result = {"success": False, "error": f"Unknown target: {target}"}
        
        return {"action": "cleanup", "target": target, "result": result}
    
    async def handle_restart_service(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Restart a systemd service"""
        service = params.get("service", "neurokernel")
        
        result = await self.execute_system_command(
            "sudo", ["systemctl", "restart", f"{service}.service"]
        )
        
        return {"action": "restart_service", "service": service, "result": result}
    
    async def handle_gpio_action(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle GPIO action"""
        pin = params.get("pin")
        value = params.get("value", 0)
        
        if pin is None:
            return {"success": False, "error": "No pin specified"}
        
        success = await self.set_gpio(pin, value)
        return {"action": "gpio", "pin": pin, "value": value, "success": success}
    
    async def process_command(self, command: Dict[str, Any]) -> Dict[str, Any]:
        """Process a command"""
        cmd_type = command.get("command")
        params = command.get("params", {})
        
        logger.info(f"Processing command: {cmd_type}")
        
        if cmd_type == "throttle":
            return await self.handle_throttle(params)
        elif cmd_type == "cleanup":
            return await self.handle_cleanup(params)
        elif cmd_type == "restart_service":
            return await self.handle_restart_service(params)
        elif cmd_type == "gpio":
            return await self.handle_gpio_action(params)
        elif cmd_type == "shell":
            cmd = params.get("cmd", "echo")
            args = params.get("args", [])
            return await self.execute_system_command(cmd, args)
        else:
            return {"success": False, "error": f"Unknown command: {cmd_type}"}
    
    async def publish(self, channel: str, data: Dict[str, Any]):
        """Publish to Redis"""
        if self.redis:
            try:
                await self.redis.publish(f"action:{channel}", json.dumps(data))
            except Exception as e:
                logger.error(f"Publish error: {e}")
    
    async def subscribe_loop(self):
        """Subscribe to command channels"""
        if not self.redis:
            return
        
        pubsub = self.redis.pubsub()
        await pubsub.subscribe("reasoning:commands", "hub:commands")
        
        async for message in pubsub.listen():
            if message["type"] == "message":
                try:
                    data = json.loads(message["data"])
                    await self.action_queue.put(data)
                except Exception as e:
                    logger.debug(f"Message parse error: {e}")
    
    async def action_loop(self):
        """Process action queue"""
        while self.running:
            try:
                # Wait for command with timeout
                try:
                    command = await asyncio.wait_for(
                        self.action_queue.get(), timeout=1.0
                    )
                    
                    # Process command
                    result = await self.process_command(command)
                    
                    # Publish result
                    await self.publish("results", {
                        "command": command,
                        "result": result,
                        "timestamp": datetime.utcnow().isoformat(),
                    })
                    
                except asyncio.TimeoutError:
                    pass
                
            except Exception as e:
                logger.error(f"Action loop error: {e}")
    
    async def run(self):
        """Run the agent"""
        logger.info("Starting Action Agent")
        
        await self.connect()
        
        self.running = True
        
        try:
            await asyncio.gather(
                self.subscribe_loop(),
                self.action_loop(),
            )
        except KeyboardInterrupt:
            logger.info("Shutting down...")
        finally:
            self.running = False
            if self.redis:
                await self.redis.close()


async def main():
    agent = ActionAgent()
    await agent.run()


if __name__ == "__main__":
    asyncio.run(main())
