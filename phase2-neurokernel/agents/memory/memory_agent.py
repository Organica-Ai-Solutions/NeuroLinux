#!/usr/bin/env python3
"""
Memory Agent - Memory management and knowledge persistence

Responsibilities:
- Short-term memory (working memory)
- Long-term memory storage
- Episodic memory (events and experiences)
- Semantic memory (facts and knowledge)
- Memory consolidation and retrieval
- Interfaces with NIS Protocol memory system
"""

import asyncio
import os
import sys
import time
from typing import Dict, Any, List, Optional
from collections import deque
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base_agent import BaseAgent, run_agent


class MemoryAgent(BaseAgent):
    """Memory management agent for NeuroKernel"""
    
    def __init__(self):
        super().__init__("memory", "cognitive")
        
        # Memory stores
        self.working_memory: Dict[str, Any] = {}
        self.episodic_buffer: deque = deque(maxlen=1000)
        self.attention_focus: List[str] = []
        
        # Memory stats
        self.store_count = 0
        self.retrieve_count = 0
        self.consolidation_count = 0
        
        # Consolidation interval (seconds)
        self.consolidation_interval = float(os.environ.get('MEMORY_CONSOLIDATION_INTERVAL', '60'))
        
        # Subscribe to memory-related topics
        self.subscribed_topics.extend([
            'memory.store',
            'memory.retrieve',
            'memory.consolidate',
            'memory.attention',
            '*.detections',  # Listen for all detection events
            '*.analysis'     # Listen for all analysis events
        ])
    
    async def on_start(self):
        """Initialize memory system"""
        self.logger.info("Initializing memory system...")
        
        # Check NIS Protocol memory status
        try:
            async with self.http_session.get(
                f"{self.NIS_PROTOCOL_URL}/memory/stats"
            ) as resp:
                if resp.status == 200:
                    stats = await resp.json()
                    self.logger.info(f"✓ Connected to NIS memory system: {stats}")
                else:
                    self.logger.warning("NIS memory system not fully available")
        except Exception as e:
            self.logger.warning(f"NIS memory connection: {e}")
        
        # Load any persisted working memory
        await self.load_working_memory()
    
    async def on_stop(self):
        """Cleanup and persist memory"""
        self.logger.info("Persisting memory before shutdown...")
        await self.consolidate_memory()
        self.logger.info(f"Memory stats - Stored: {self.store_count}, Retrieved: {self.retrieve_count}, Consolidated: {self.consolidation_count}")
    
    async def run(self):
        """Main memory management loop"""
        self.logger.info("Memory agent running...")
        
        last_consolidation = time.time()
        
        while self.running:
            try:
                current_time = time.time()
                
                # Periodic memory consolidation
                if current_time - last_consolidation > self.consolidation_interval:
                    await self.consolidate_memory()
                    last_consolidation = current_time
                
                # Process working memory - decay old items
                await self.decay_working_memory()
                
                # Update metrics
                self.metrics['requests_processed'] = self.store_count + self.retrieve_count
                self.metrics['last_activity'] = current_time
                
                await asyncio.sleep(1)
                
            except Exception as e:
                self.logger.error(f"Memory processing error: {e}")
                self.metrics['errors'] += 1
                await asyncio.sleep(1)
    
    async def load_working_memory(self):
        """Load working memory from NIS Protocol"""
        try:
            async with self.http_session.get(
                f"{self.NIS_PROTOCOL_URL}/memory/working"
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    self.working_memory = data.get('memory', {})
                    self.logger.info(f"Loaded {len(self.working_memory)} items into working memory")
        except Exception as e:
            self.logger.debug(f"Could not load working memory: {e}")
    
    async def store(self, key: str, value: Any, memory_type: str = "working"):
        """Store data in memory"""
        timestamp = time.time()
        
        memory_item = {
            'value': value,
            'timestamp': timestamp,
            'access_count': 0,
            'type': memory_type
        }
        
        if memory_type == "working":
            self.working_memory[key] = memory_item
        elif memory_type == "episodic":
            self.episodic_buffer.append({
                'key': key,
                **memory_item
            })
        
        # Also store in NIS Protocol for persistence
        await self.nis_memory_store(key, value, memory_type)
        
        self.store_count += 1
        
        await self.publish_event('memory.stored', {
            'key': key,
            'type': memory_type,
            'timestamp': timestamp
        })
    
    async def retrieve(self, key: str) -> Optional[Any]:
        """Retrieve data from memory"""
        # Check working memory first
        if key in self.working_memory:
            item = self.working_memory[key]
            item['access_count'] += 1
            item['last_access'] = time.time()
            self.retrieve_count += 1
            return item['value']
        
        # Check NIS Protocol memory
        value = await self.nis_memory_retrieve(key)
        if value is not None:
            # Promote to working memory
            await self.store(key, value, "working")
            self.retrieve_count += 1
            return value
        
        return None
    
    async def decay_working_memory(self):
        """Decay old items from working memory"""
        current_time = time.time()
        decay_threshold = 300  # 5 minutes
        
        keys_to_remove = []
        for key, item in self.working_memory.items():
            age = current_time - item['timestamp']
            last_access = item.get('last_access', item['timestamp'])
            access_age = current_time - last_access
            
            # Remove if old and not recently accessed
            if age > decay_threshold and access_age > decay_threshold / 2:
                if item['access_count'] < 3:  # Low importance
                    keys_to_remove.append(key)
        
        for key in keys_to_remove:
            # Move to episodic before removing
            item = self.working_memory.pop(key)
            self.episodic_buffer.append({
                'key': key,
                **item,
                'decayed_at': current_time
            })
    
    async def consolidate_memory(self):
        """Consolidate episodic memory to long-term storage"""
        if not self.episodic_buffer:
            return
        
        self.logger.info(f"Consolidating {len(self.episodic_buffer)} episodic memories...")
        
        # Group by type and importance
        important_memories = []
        for item in self.episodic_buffer:
            if item.get('access_count', 0) >= 2:
                important_memories.append(item)
        
        # Store important memories in NIS Protocol long-term
        for memory in important_memories:
            try:
                await self.nis_memory_store(
                    f"longterm.{memory['key']}",
                    memory['value'],
                    memory_type='long_term'
                )
            except Exception as e:
                self.logger.debug(f"Consolidation error: {e}")
        
        self.consolidation_count += 1
        
        await self.publish_event('memory.consolidated', {
            'count': len(important_memories),
            'total_episodic': len(self.episodic_buffer)
        })
    
    async def on_event(self, topic: str, data: Dict[str, Any]):
        """Handle memory-specific events"""
        if topic == 'memory.store':
            key = data.get('key')
            value = data.get('value')
            mem_type = data.get('type', 'working')
            if key and value:
                await self.store(key, value, mem_type)
                
        elif topic == 'memory.retrieve':
            key = data.get('key')
            if key:
                value = await self.retrieve(key)
                await self.publish_event('memory.retrieved', {
                    'key': key,
                    'value': value,
                    'found': value is not None
                })
                
        elif topic == 'memory.consolidate':
            await self.consolidate_memory()
            
        elif topic == 'memory.attention':
            # Update attention focus
            self.attention_focus = data.get('focus', [])
            
        elif topic.endswith('.detections') or topic.endswith('.analysis'):
            # Auto-store important events
            await self.store(
                f"event.{topic}.{int(time.time())}",
                data,
                memory_type='episodic'
            )


if __name__ == '__main__':
    run_agent(MemoryAgent)
