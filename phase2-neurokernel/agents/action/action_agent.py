#!/usr/bin/env python3
"""
Action Agent - Motor control and action execution

Responsibilities:
- Action planning and execution
- Motor command generation
- CAN bus communication for robotics
- Safety monitoring and emergency stop
- Action feedback and verification
- Interfaces with neurolinux-core hardware APIs
"""

import asyncio
import os
import sys
import time
from typing import Dict, Any, List, Optional
from collections import deque
from enum import Enum

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base_agent import BaseAgent, run_agent


class ActionState(Enum):
    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    PAUSED = "paused"
    EMERGENCY_STOP = "emergency_stop"


class ActionAgent(BaseAgent):
    """Action execution agent for NeuroKernel"""
    
    def __init__(self):
        super().__init__("action", "motor")
        
        # Action state
        self.state = ActionState.IDLE
        self.action_queue: deque = deque(maxlen=50)
        self.current_action: Optional[Dict] = None
        self.action_history: deque = deque(maxlen=100)
        
        # Hardware state
        self.can_connected = False
        self.emergency_stop_active = False
        
        # Stats
        self.actions_executed = 0
        self.actions_failed = 0
        
        # Safety limits
        self.max_velocity = float(os.environ.get('ACTION_MAX_VELOCITY', '1.0'))
        self.safety_timeout = float(os.environ.get('ACTION_SAFETY_TIMEOUT', '5.0'))
        
        # Processing interval
        self.action_interval = float(os.environ.get('ACTION_INTERVAL', '0.1'))
        
        # Subscribe to action-related topics
        self.subscribed_topics.extend([
            'action.execute',
            'action.queue',
            'action.cancel',
            'action.emergency_stop',
            'action.resume',
            'reasoning.plan_created',
            'reasoning.step_completed'
        ])
    
    async def on_start(self):
        """Initialize action system"""
        self.logger.info("Initializing action system...")
        
        # Check CAN bus status
        can_status = await self.hardware_can_status()
        self.can_connected = can_status.get('connected', False)
        
        if self.can_connected:
            self.logger.info("✓ CAN bus connected - motor control available")
        else:
            self.logger.warning("CAN bus not connected - running in simulation mode")
        
        # Check system metrics
        metrics = await self.hardware_system_metrics()
        self.logger.info(f"System metrics: CPU={metrics.get('cpu_percent', 'N/A')}%, Temp={metrics.get('temperature', 'N/A')}°C")
    
    async def on_stop(self):
        """Cleanup action system"""
        # Ensure safe stop
        if self.current_action:
            await self.cancel_current_action()
        
        self.logger.info(f"Action stats - Executed: {self.actions_executed}, Failed: {self.actions_failed}")
    
    async def run(self):
        """Main action execution loop"""
        self.logger.info("Action agent running...")
        
        while self.running:
            try:
                # Check for emergency stop
                if self.emergency_stop_active:
                    await asyncio.sleep(0.5)
                    continue
                
                # Process action queue
                if self.state == ActionState.IDLE and self.action_queue:
                    action = self.action_queue.popleft()
                    await self.execute_action(action)
                
                # Monitor current action
                if self.current_action:
                    await self.monitor_action()
                
                # Update hardware status periodically
                if int(time.time()) % 5 == 0:
                    await self.update_hardware_status()
                
                # Update metrics
                self.metrics['requests_processed'] = self.actions_executed
                self.metrics['last_activity'] = time.time()
                
                await asyncio.sleep(self.action_interval)
                
            except Exception as e:
                self.logger.error(f"Action processing error: {e}")
                self.metrics['errors'] += 1
                await asyncio.sleep(0.5)
    
    async def update_hardware_status(self):
        """Update hardware connection status"""
        can_status = await self.hardware_can_status()
        self.can_connected = can_status.get('connected', False)
    
    async def execute_action(self, action: Dict):
        """Execute a single action"""
        action_type = action.get('type', 'unknown')
        self.logger.info(f"Executing action: {action_type}")
        
        self.state = ActionState.EXECUTING
        self.current_action = action
        action['start_time'] = time.time()
        action['status'] = 'executing'
        
        try:
            result = await self._execute_action_impl(action)
            
            action['status'] = 'completed' if result.get('success') else 'failed'
            action['result'] = result
            action['end_time'] = time.time()
            
            if result.get('success'):
                self.actions_executed += 1
                await self.publish_event('action.completed', {
                    'action': action_type,
                    'duration': action['end_time'] - action['start_time'],
                    'result': result
                })
            else:
                self.actions_failed += 1
                await self.publish_event('action.failed', {
                    'action': action_type,
                    'error': result.get('error', 'Unknown error')
                })
            
            self.action_history.append(action)
            
        except Exception as e:
            self.actions_failed += 1
            action['status'] = 'error'
            action['error'] = str(e)
            self.logger.error(f"Action execution error: {e}")
            
        finally:
            self.current_action = None
            self.state = ActionState.IDLE
    
    async def _execute_action_impl(self, action: Dict) -> Dict:
        """Implementation of action execution"""
        action_type = action.get('type', 'unknown')
        params = action.get('params', {})
        
        if action_type == 'can_send':
            # Send CAN message
            msg_id = params.get('msg_id', 0)
            data = params.get('data', '')
            
            if not self.can_connected:
                return {'success': False, 'error': 'CAN bus not connected'}
            
            success = await self.hardware_can_send(msg_id, data)
            return {'success': success}
        
        elif action_type == 'motor_command':
            # Motor control command
            motor_id = params.get('motor_id', 0)
            velocity = params.get('velocity', 0)
            
            # Safety check
            if abs(velocity) > self.max_velocity:
                return {'success': False, 'error': f'Velocity {velocity} exceeds limit {self.max_velocity}'}
            
            # Convert to CAN message
            # Format: [motor_id, velocity_high, velocity_low, checksum]
            vel_int = int(velocity * 1000)
            data = f"{motor_id:02X}{(vel_int >> 8) & 0xFF:02X}{vel_int & 0xFF:02X}"
            
            if self.can_connected:
                success = await self.hardware_can_send(0x100 + motor_id, data)
                return {'success': success, 'motor_id': motor_id, 'velocity': velocity}
            else:
                # Simulation mode
                self.logger.info(f"[SIM] Motor {motor_id} velocity: {velocity}")
                return {'success': True, 'simulated': True}
        
        elif action_type == 'gpio_set':
            # GPIO control
            pin = params.get('pin', 0)
            value = params.get('value', 0)
            
            try:
                # GPIO control not exposed via neurolinux-agent API
                # Use arm stop as a safe fallback
                async with self.http_session.post(
                    f"{self.HARDWARE_API_URL}/arm/stop",
                    json={}
                ) as resp:
                    return {'success': resp.status == 200}
            except Exception as e:
                return {'success': False, 'error': str(e)}
        
        elif action_type == 'sequence':
            # Execute sequence of sub-actions
            steps = params.get('steps', [])
            results = []
            
            for i, step in enumerate(steps):
                if self.emergency_stop_active:
                    return {'success': False, 'error': 'Emergency stop activated', 'completed_steps': i}
                
                result = await self._execute_action_impl(step)
                results.append(result)
                
                if not result.get('success'):
                    return {'success': False, 'error': f'Step {i} failed', 'results': results}
                
                # Delay between steps
                await asyncio.sleep(params.get('step_delay', 0.1))
            
            return {'success': True, 'results': results}
        
        elif action_type == 'wait':
            # Wait action
            duration = params.get('duration', 1.0)
            await asyncio.sleep(duration)
            return {'success': True, 'waited': duration}
        
        elif action_type == 'noop':
            # No operation - for testing
            return {'success': True}
        
        else:
            return {'success': False, 'error': f'Unknown action type: {action_type}'}
    
    async def monitor_action(self):
        """Monitor current action for timeout and safety"""
        if not self.current_action:
            return
        
        elapsed = time.time() - self.current_action.get('start_time', time.time())
        timeout = self.current_action.get('timeout', self.safety_timeout)
        
        if elapsed > timeout:
            self.logger.warning(f"Action timeout after {elapsed:.1f}s")
            await self.cancel_current_action()
    
    async def cancel_current_action(self):
        """Cancel the current action"""
        if self.current_action:
            self.current_action['status'] = 'cancelled'
            self.current_action['end_time'] = time.time()
            self.action_history.append(self.current_action)
            
            await self.publish_event('action.cancelled', {
                'action': self.current_action.get('type')
            })
            
            self.current_action = None
        
        self.state = ActionState.IDLE
    
    async def emergency_stop(self):
        """Activate emergency stop"""
        self.logger.warning("EMERGENCY STOP ACTIVATED")
        self.emergency_stop_active = True
        self.state = ActionState.EMERGENCY_STOP
        
        # Cancel current action
        await self.cancel_current_action()
        
        # Clear action queue
        self.action_queue.clear()
        
        # Send emergency stop to hardware
        if self.can_connected:
            # Send stop command to all motors (broadcast)
            await self.hardware_can_send(0x000, "00000000")
        
        # Call arm stop on neurolinux-agent as emergency stop
        try:
            async with self.http_session.post(
                f"{self.HARDWARE_API_URL}/arm/stop",
                json={}
            ) as resp:
                pass
        except Exception as e:
            self.logger.error(f"Hardware arm stop failed: {e}")
        
        await self.publish_event('action.emergency_stop', {
            'timestamp': time.time(),
            'reason': 'Manual activation'
        })
    
    async def resume_from_emergency(self):
        """Resume from emergency stop"""
        self.logger.info("Resuming from emergency stop")
        self.emergency_stop_active = False
        self.state = ActionState.IDLE
        
        await self.publish_event('action.resumed', {
            'timestamp': time.time()
        })
    
    async def on_event(self, topic: str, data: Dict[str, Any]):
        """Handle action-specific events"""
        if topic == 'action.execute':
            # Execute action immediately
            action = {
                'type': data.get('type', 'noop'),
                'params': data.get('params', {}),
                'priority': data.get('priority', 5),
                'timeout': data.get('timeout', self.safety_timeout)
            }
            await self.execute_action(action)
            
        elif topic == 'action.queue':
            # Add action to queue
            action = {
                'type': data.get('type', 'noop'),
                'params': data.get('params', {}),
                'priority': data.get('priority', 5),
                'timeout': data.get('timeout', self.safety_timeout),
                'queued_at': time.time()
            }
            self.action_queue.append(action)
            await self.publish_event('action.queued', {
                'type': action['type'],
                'queue_length': len(self.action_queue)
            })
            
        elif topic == 'action.cancel':
            await self.cancel_current_action()
            
        elif topic == 'action.emergency_stop':
            await self.emergency_stop()
            
        elif topic == 'action.resume':
            await self.resume_from_emergency()
            
        elif topic == 'reasoning.plan_created':
            # Queue actions from plan
            steps = data.get('steps', [])
            for step in steps:
                if step.get('type') in ['hardware', 'motor', 'gpio']:
                    self.action_queue.append({
                        'type': step.get('action', 'noop'),
                        'params': step.get('params', {}),
                        'priority': 5,
                        'from_plan': data.get('id')
                    })


if __name__ == '__main__':
    run_agent(ActionAgent)
