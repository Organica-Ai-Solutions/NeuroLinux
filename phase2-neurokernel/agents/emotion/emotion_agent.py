#!/usr/bin/env python3
"""
Emotion Agent - Emotional state and affective computing

Responsibilities:
- Emotional state modeling
- Sentiment analysis
- Affective response generation
- Mood tracking and regulation
- Social signal processing
- Interfaces with NIS Protocol consciousness system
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


class EmotionalState(Enum):
    NEUTRAL = "neutral"
    POSITIVE = "positive"
    NEGATIVE = "negative"
    ALERT = "alert"
    CALM = "calm"
    CURIOUS = "curious"
    CONCERNED = "concerned"


class EmotionAgent(BaseAgent):
    """Emotional processing agent for NeuroKernel"""
    
    def __init__(self):
        super().__init__("emotion", "affective")
        
        # Emotional state
        self.current_state = EmotionalState.NEUTRAL
        self.valence = 0.0  # -1 (negative) to 1 (positive)
        self.arousal = 0.5  # 0 (calm) to 1 (excited)
        self.dominance = 0.5  # 0 (submissive) to 1 (dominant)
        
        # Emotion history
        self.emotion_history: deque = deque(maxlen=100)
        self.mood_baseline = {'valence': 0.0, 'arousal': 0.5, 'dominance': 0.5}
        
        # Processing stats
        self.sentiment_analyses = 0
        self.state_changes = 0
        
        # Processing interval
        self.emotion_interval = float(os.environ.get('EMOTION_INTERVAL', '1.0'))
        
        # Subscribe to emotion-related topics
        self.subscribed_topics.extend([
            'emotion.analyze',
            'emotion.set_mood',
            'emotion.query',
            'chat.message',
            'vision.detections',
            'reasoning.decision'
        ])
    
    async def on_start(self):
        """Initialize emotion system"""
        self.logger.info("Initializing emotion system...")
        
        # Load mood baseline from memory
        baseline = await self.nis_memory_retrieve('emotion.mood_baseline')
        if baseline:
            self.mood_baseline = baseline
            self.valence = baseline.get('valence', 0.0)
            self.arousal = baseline.get('arousal', 0.5)
            self.dominance = baseline.get('dominance', 0.5)
            self.logger.info(f"Loaded mood baseline: {self.mood_baseline}")
        
        self.logger.info(f"✓ Emotion system initialized - State: {self.current_state.value}")
    
    async def on_stop(self):
        """Save emotional state"""
        # Persist mood baseline
        await self.nis_memory_store('emotion.mood_baseline', {
            'valence': self.valence,
            'arousal': self.arousal,
            'dominance': self.dominance
        }, memory_type='long_term')
        
        self.logger.info(f"Emotion stats - Analyses: {self.sentiment_analyses}, State changes: {self.state_changes}")
    
    async def run(self):
        """Main emotion processing loop"""
        self.logger.info("Emotion agent running...")
        
        while self.running:
            try:
                # Decay emotions toward baseline
                await self.decay_emotions()
                
                # Update emotional state based on VAD model
                await self.update_state()
                
                # Publish current emotional state
                await self.publish_emotional_state()
                
                # Update metrics
                self.metrics['requests_processed'] = self.sentiment_analyses
                self.metrics['last_activity'] = time.time()
                
                await asyncio.sleep(self.emotion_interval)
                
            except Exception as e:
                self.logger.error(f"Emotion processing error: {e}")
                self.metrics['errors'] += 1
                await asyncio.sleep(1)
    
    async def decay_emotions(self):
        """Decay emotions toward baseline over time"""
        decay_rate = 0.05
        
        # Decay valence
        if abs(self.valence - self.mood_baseline['valence']) > 0.01:
            diff = self.mood_baseline['valence'] - self.valence
            self.valence += diff * decay_rate
        
        # Decay arousal
        if abs(self.arousal - self.mood_baseline['arousal']) > 0.01:
            diff = self.mood_baseline['arousal'] - self.arousal
            self.arousal += diff * decay_rate
        
        # Decay dominance
        if abs(self.dominance - self.mood_baseline['dominance']) > 0.01:
            diff = self.mood_baseline['dominance'] - self.dominance
            self.dominance += diff * decay_rate
    
    async def update_state(self):
        """Update emotional state based on VAD values"""
        old_state = self.current_state
        
        # Determine state from VAD model
        if self.arousal > 0.7:
            if self.valence > 0.3:
                self.current_state = EmotionalState.POSITIVE
            elif self.valence < -0.3:
                self.current_state = EmotionalState.CONCERNED
            else:
                self.current_state = EmotionalState.ALERT
        elif self.arousal < 0.3:
            self.current_state = EmotionalState.CALM
        else:
            if self.valence > 0.2:
                self.current_state = EmotionalState.CURIOUS
            elif self.valence < -0.2:
                self.current_state = EmotionalState.NEGATIVE
            else:
                self.current_state = EmotionalState.NEUTRAL
        
        if old_state != self.current_state:
            self.state_changes += 1
            self.emotion_history.append({
                'from': old_state.value,
                'to': self.current_state.value,
                'timestamp': time.time(),
                'vad': {'valence': self.valence, 'arousal': self.arousal, 'dominance': self.dominance}
            })
            
            await self.publish_event('emotion.state_changed', {
                'from': old_state.value,
                'to': self.current_state.value,
                'vad': {'valence': self.valence, 'arousal': self.arousal, 'dominance': self.dominance}
            })
    
    async def publish_emotional_state(self):
        """Publish current emotional state"""
        await self.publish_event('emotion.state', {
            'state': self.current_state.value,
            'valence': round(self.valence, 3),
            'arousal': round(self.arousal, 3),
            'dominance': round(self.dominance, 3)
        })
    
    async def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """Analyze sentiment of text using NIS Protocol"""
        try:
            async with self.http_session.post(
                f"{self.NIS_PROTOCOL_URL}/voice/sentiment",
                json={"text": text}
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    self.sentiment_analyses += 1
                    return result
        except Exception as e:
            self.logger.debug(f"Sentiment analysis unavailable: {e}")
        
        # Fallback: simple keyword-based sentiment
        positive_words = ['good', 'great', 'happy', 'excellent', 'wonderful', 'love', 'like']
        negative_words = ['bad', 'terrible', 'sad', 'awful', 'hate', 'dislike', 'wrong']
        
        text_lower = text.lower()
        pos_count = sum(1 for w in positive_words if w in text_lower)
        neg_count = sum(1 for w in negative_words if w in text_lower)
        
        if pos_count > neg_count:
            return {'sentiment': 'positive', 'score': 0.6, 'fallback': True}
        elif neg_count > pos_count:
            return {'sentiment': 'negative', 'score': -0.6, 'fallback': True}
        return {'sentiment': 'neutral', 'score': 0.0, 'fallback': True}
    
    async def process_stimulus(self, stimulus_type: str, data: Dict[str, Any]):
        """Process emotional stimulus and update VAD values"""
        impact = {'valence': 0, 'arousal': 0, 'dominance': 0}
        
        if stimulus_type == 'sentiment':
            score = data.get('score', 0)
            impact['valence'] = score * 0.3
            impact['arousal'] = abs(score) * 0.2
            
        elif stimulus_type == 'detection':
            objects = data.get('objects', [])
            if 'person' in objects:
                impact['arousal'] = 0.2
                impact['valence'] = 0.1
            if any(obj in objects for obj in ['danger', 'threat', 'fire']):
                impact['arousal'] = 0.5
                impact['valence'] = -0.4
                
        elif stimulus_type == 'decision':
            confidence = data.get('confidence', 0.5)
            impact['dominance'] = (confidence - 0.5) * 0.3
            
        elif stimulus_type == 'error':
            impact['valence'] = -0.2
            impact['arousal'] = 0.1
        
        # Apply impact with bounds
        self.valence = max(-1, min(1, self.valence + impact['valence']))
        self.arousal = max(0, min(1, self.arousal + impact['arousal']))
        self.dominance = max(0, min(1, self.dominance + impact['dominance']))
    
    async def on_event(self, topic: str, data: Dict[str, Any]):
        """Handle emotion-specific events"""
        if topic == 'emotion.analyze':
            text = data.get('text', '')
            result = await self.analyze_sentiment(text)
            await self.process_stimulus('sentiment', result)
            await self.publish_event('emotion.analysis', result)
            
        elif topic == 'emotion.set_mood':
            # Manually set mood baseline
            self.mood_baseline = {
                'valence': data.get('valence', 0.0),
                'arousal': data.get('arousal', 0.5),
                'dominance': data.get('dominance', 0.5)
            }
            
        elif topic == 'emotion.query':
            await self.publish_event('emotion.response', {
                'state': self.current_state.value,
                'valence': self.valence,
                'arousal': self.arousal,
                'dominance': self.dominance,
                'history': list(self.emotion_history)[-10:]
            })
            
        elif topic == 'chat.message':
            # Analyze sentiment of chat messages
            message = data.get('message', '')
            if message:
                result = await self.analyze_sentiment(message)
                await self.process_stimulus('sentiment', result)
                
        elif topic == 'vision.detections':
            await self.process_stimulus('detection', data)
            
        elif topic == 'reasoning.decision':
            await self.process_stimulus('decision', data)


if __name__ == '__main__':
    run_agent(EmotionAgent)
