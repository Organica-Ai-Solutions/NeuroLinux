#!/usr/bin/env python3
"""
NeuroLinux Reasoning Agent
Handles decision making and inference

Responsibilities:
- Process perception data
- Make decisions based on rules/models
- Coordinate with other agents
- Maintain state and context
"""

import asyncio
import json
import logging
import os
from datetime import datetime
from typing import Dict, Any, List, Optional
from collections import deque

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("reasoning-agent")

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))


class ReasoningAgent:
    """Agent for decision making and reasoning"""
    
    def __init__(self):
        self.redis = None
        self.running = False
        self.context: Dict[str, Any] = {}
        self.event_history: deque = deque(maxlen=100)
        self.rules: List[Dict[str, Any]] = []
        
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
    
    def load_rules(self):
        """Load reasoning rules"""
        self.rules = [
            {
                "name": "high_temp_alert",
                "condition": lambda ctx: ctx.get("cpu_temp", 0) > 75,
                "action": "alert",
                "params": {"type": "temperature", "severity": "warning"},
            },
            {
                "name": "critical_temp_shutdown",
                "condition": lambda ctx: ctx.get("cpu_temp", 0) > 85,
                "action": "throttle",
                "params": {"reason": "thermal"},
            },
            {
                "name": "low_memory_cleanup",
                "condition": lambda ctx: ctx.get("memory_percent", 0) > 90,
                "action": "cleanup",
                "params": {"target": "memory"},
            },
        ]
        logger.info(f"Loaded {len(self.rules)} reasoning rules")
    
    async def update_context(self, channel: str, data: Dict[str, Any]):
        """Update context with new data"""
        self.context[channel] = data
        self.context["last_update"] = datetime.utcnow().isoformat()
        
        # Flatten some common values for rule evaluation
        if channel == "environment":
            self.context["cpu_temp"] = data.get("cpu_temp", 0)
        elif channel == "metrics":
            self.context["memory_percent"] = data.get("memory", {}).get("percent", 0)
            self.context["cpu_percent"] = data.get("cpu", {}).get("usage", 0)
    
    async def evaluate_rules(self) -> List[Dict[str, Any]]:
        """Evaluate all rules against current context"""
        actions = []
        
        for rule in self.rules:
            try:
                if rule["condition"](self.context):
                    actions.append({
                        "rule": rule["name"],
                        "action": rule["action"],
                        "params": rule["params"],
                        "timestamp": datetime.utcnow().isoformat(),
                    })
                    logger.info(f"Rule triggered: {rule['name']}")
            except Exception as e:
                logger.debug(f"Rule evaluation error: {e}")
        
        return actions
    
    async def execute_action(self, action: Dict[str, Any]):
        """Execute a reasoning action"""
        action_type = action.get("action")
        params = action.get("params", {})
        
        if action_type == "alert":
            await self.publish("alerts", {
                "type": params.get("type"),
                "severity": params.get("severity"),
                "message": f"Reasoning alert: {action.get('rule')}",
                "timestamp": datetime.utcnow().isoformat(),
            })
        
        elif action_type == "throttle":
            await self.publish("commands", {
                "command": "throttle",
                "reason": params.get("reason"),
                "timestamp": datetime.utcnow().isoformat(),
            })
        
        elif action_type == "cleanup":
            await self.publish("commands", {
                "command": "cleanup",
                "target": params.get("target"),
                "timestamp": datetime.utcnow().isoformat(),
            })
        
        # Record action
        self.event_history.append(action)
    
    async def publish(self, channel: str, data: Dict[str, Any]):
        """Publish to Redis"""
        if self.redis:
            try:
                await self.redis.publish(f"reasoning:{channel}", json.dumps(data))
            except Exception as e:
                logger.error(f"Publish error: {e}")
    
    async def subscribe_loop(self):
        """Subscribe to perception data"""
        if not self.redis:
            return
        
        pubsub = self.redis.pubsub()
        await pubsub.subscribe("perception:environment", "perception:gpio", "monitor:metrics")
        
        async for message in pubsub.listen():
            if message["type"] == "message":
                try:
                    channel = message["channel"].split(":")[-1]
                    data = json.loads(message["data"])
                    await self.update_context(channel, data)
                except Exception as e:
                    logger.debug(f"Message parse error: {e}")
    
    async def reasoning_loop(self):
        """Main reasoning loop"""
        while self.running:
            try:
                # Evaluate rules
                actions = await self.evaluate_rules()
                
                # Execute actions
                for action in actions:
                    await self.execute_action(action)
                
                # Publish current state
                await self.publish("state", {
                    "context_keys": list(self.context.keys()),
                    "pending_actions": len(actions),
                    "history_size": len(self.event_history),
                    "timestamp": datetime.utcnow().isoformat(),
                })
                
            except Exception as e:
                logger.error(f"Reasoning loop error: {e}")
            
            await asyncio.sleep(1)
    
    async def run(self):
        """Run the agent"""
        logger.info("Starting Reasoning Agent")
        
        await self.connect()
        self.load_rules()
        
        self.running = True
        
        try:
            await asyncio.gather(
                self.subscribe_loop(),
                self.reasoning_loop(),
            )
        except KeyboardInterrupt:
            logger.info("Shutting down...")
        finally:
            self.running = False
            if self.redis:
                await self.redis.close()


async def main():
    agent = ReasoningAgent()
    await agent.run()


if __name__ == "__main__":
    asyncio.run(main())
