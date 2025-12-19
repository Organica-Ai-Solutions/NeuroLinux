#!/usr/bin/env python3
"""
Reasoning Agent - Logical reasoning and decision making

Responsibilities:
- Logical inference and deduction
- Problem solving and planning
- Decision making under uncertainty
- Causal reasoning
- Interfaces with NIS Protocol reasoning system
"""

import asyncio
import os
import sys
import time
from typing import Dict, Any, List, Optional
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base_agent import BaseAgent, run_agent


class ReasoningAgent(BaseAgent):
    """Reasoning and decision-making agent for NeuroKernel"""
    
    def __init__(self):
        super().__init__("reasoning", "cognitive")
        
        # Reasoning state
        self.current_goals: List[Dict] = []
        self.active_plans: List[Dict] = []
        self.decision_history: deque = deque(maxlen=100)
        self.inference_count = 0
        
        # Processing interval
        self.reasoning_interval = float(os.environ.get('REASONING_INTERVAL', '2.0'))
        
        # Subscribe to reasoning-related topics
        self.subscribed_topics.extend([
            'reasoning.query',
            'reasoning.plan',
            'reasoning.decide',
            'reasoning.goal',
            'vision.detections',
            'memory.retrieved'
        ])
    
    async def on_start(self):
        """Initialize reasoning system"""
        self.logger.info("Initializing reasoning system...")
        
        # Check NIS Protocol reasoning capabilities
        try:
            consciousness = await self.nis_consciousness_status()
            if consciousness.get('status') == 'operational':
                self.logger.info("✓ Connected to NIS consciousness/reasoning system")
            else:
                self.logger.warning("NIS reasoning system limited")
        except Exception as e:
            self.logger.warning(f"NIS reasoning connection: {e}")
    
    async def on_stop(self):
        """Cleanup reasoning system"""
        self.logger.info(f"Reasoning stats - Inferences: {self.inference_count}, Decisions: {len(self.decision_history)}")
    
    async def run(self):
        """Main reasoning loop"""
        self.logger.info("Reasoning agent running...")
        
        while self.running:
            try:
                # Process active goals
                await self.process_goals()
                
                # Execute active plans
                await self.execute_plans()
                
                # Update metrics
                self.metrics['requests_processed'] = self.inference_count
                self.metrics['last_activity'] = time.time()
                
                await asyncio.sleep(self.reasoning_interval)
                
            except Exception as e:
                self.logger.error(f"Reasoning error: {e}")
                self.metrics['errors'] += 1
                await asyncio.sleep(1)
    
    async def process_goals(self):
        """Process and prioritize current goals"""
        if not self.current_goals:
            return
        
        # Sort goals by priority
        self.current_goals.sort(key=lambda g: g.get('priority', 0), reverse=True)
        
        # Check goal status
        for goal in self.current_goals[:]:
            if goal.get('status') == 'completed':
                self.current_goals.remove(goal)
                await self.publish_event('reasoning.goal_completed', goal)
            elif goal.get('status') == 'failed':
                # Try to replan
                await self.create_plan(goal)
    
    async def execute_plans(self):
        """Execute steps in active plans"""
        for plan in self.active_plans[:]:
            if plan.get('status') == 'active':
                current_step = plan.get('current_step', 0)
                steps = plan.get('steps', [])
                
                if current_step < len(steps):
                    step = steps[current_step]
                    result = await self.execute_step(step)
                    
                    if result.get('success'):
                        plan['current_step'] = current_step + 1
                        await self.publish_event('reasoning.step_completed', {
                            'plan_id': plan.get('id'),
                            'step': current_step,
                            'result': result
                        })
                    else:
                        plan['status'] = 'blocked'
                        await self.publish_event('reasoning.plan_blocked', {
                            'plan_id': plan.get('id'),
                            'step': current_step,
                            'error': result.get('error')
                        })
                else:
                    # Plan completed
                    plan['status'] = 'completed'
                    self.active_plans.remove(plan)
                    await self.publish_event('reasoning.plan_completed', plan)
    
    async def execute_step(self, step: Dict) -> Dict:
        """Execute a single plan step"""
        step_type = step.get('type', 'action')
        
        try:
            if step_type == 'query':
                # Query NIS Protocol
                result = await self.nis_reasoning(step.get('query', ''))
                return {'success': True, 'result': result}
                
            elif step_type == 'hardware':
                # Hardware action via neurolinux-core
                action = step.get('action')
                if action == 'can_send':
                    success = await self.hardware_can_send(
                        step.get('msg_id', 0),
                        step.get('data', '')
                    )
                    return {'success': success}
                    
            elif step_type == 'publish':
                # Publish event
                await self.publish_event(step.get('topic', 'reasoning.action'), step.get('data', {}))
                return {'success': True}
                
            elif step_type == 'wait':
                # Wait for condition or timeout
                await asyncio.sleep(step.get('duration', 1))
                return {'success': True}
                
            return {'success': False, 'error': f'Unknown step type: {step_type}'}
            
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    async def create_plan(self, goal: Dict) -> Optional[Dict]:
        """Create a plan to achieve a goal using NIS Protocol"""
        try:
            # Ask NIS Protocol to create a plan
            async with self.http_session.post(
                f"{self.NIS_PROTOCOL_URL}/reasoning/plan",
                json={
                    "goal": goal.get('description', ''),
                    "context": goal.get('context', {}),
                    "constraints": goal.get('constraints', [])
                }
            ) as resp:
                if resp.status == 200:
                    plan_data = await resp.json()
                    
                    plan = {
                        'id': f"plan_{int(time.time())}",
                        'goal_id': goal.get('id'),
                        'status': 'active',
                        'current_step': 0,
                        'steps': plan_data.get('steps', []),
                        'created_at': time.time()
                    }
                    
                    self.active_plans.append(plan)
                    self.inference_count += 1
                    
                    await self.publish_event('reasoning.plan_created', plan)
                    return plan
                    
        except Exception as e:
            self.logger.debug(f"Plan creation unavailable: {e}")
        
        return None
    
    async def make_decision(self, options: List[Dict], context: Dict = None) -> Dict:
        """Make a decision between options using NIS Protocol"""
        try:
            async with self.http_session.post(
                f"{self.NIS_PROTOCOL_URL}/reasoning/decide",
                json={
                    "options": options,
                    "context": context or {},
                    "criteria": ["utility", "safety", "feasibility"]
                }
            ) as resp:
                if resp.status == 200:
                    decision = await resp.json()
                    
                    self.decision_history.append({
                        'options': options,
                        'decision': decision,
                        'timestamp': time.time()
                    })
                    
                    self.inference_count += 1
                    return decision
                    
        except Exception as e:
            self.logger.debug(f"Decision making unavailable: {e}")
        
        # Fallback: choose first option
        return {'choice': options[0] if options else None, 'confidence': 0.5, 'fallback': True}
    
    async def on_event(self, topic: str, data: Dict[str, Any]):
        """Handle reasoning-specific events"""
        if topic == 'reasoning.query':
            query = data.get('query', '')
            result = await self.nis_reasoning(query, data.get('context'))
            await self.publish_event('reasoning.response', {
                'query': query,
                'result': result
            })
            
        elif topic == 'reasoning.plan':
            goal = data.get('goal', {})
            plan = await self.create_plan(goal)
            
        elif topic == 'reasoning.decide':
            options = data.get('options', [])
            decision = await self.make_decision(options, data.get('context'))
            await self.publish_event('reasoning.decision', decision)
            
        elif topic == 'reasoning.goal':
            goal = {
                'id': f"goal_{int(time.time())}",
                'description': data.get('description', ''),
                'priority': data.get('priority', 5),
                'context': data.get('context', {}),
                'status': 'pending'
            }
            self.current_goals.append(goal)
            await self.create_plan(goal)
            
        elif topic == 'vision.detections':
            # React to visual detections
            detections = data.get('objects', [])
            if 'person' in detections:
                # Example: Create goal to track person
                await self.publish_event('reasoning.goal', {
                    'description': 'Track detected person',
                    'priority': 7,
                    'context': {'trigger': 'vision', 'detections': detections}
                })


if __name__ == '__main__':
    run_agent(ReasoningAgent)
