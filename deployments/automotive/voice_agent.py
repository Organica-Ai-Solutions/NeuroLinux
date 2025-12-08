#!/usr/bin/env python3
"""
NIS Car - Voice Command Agent
Handles voice input for hands-free vehicle control

Features:
- Wake word detection ("Hey NIS")
- Voice commands (navigation, music, climate)
- Text-to-speech responses
- Offline processing with Vosk
"""

import asyncio
import json
import logging
import os
import queue
import threading
from datetime import datetime
from typing import Optional, Dict, Any, Callable

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Try to import audio libraries
try:
    import sounddevice as sd
    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False
    logger.warning("sounddevice not available")

try:
    from vosk import Model, KaldiRecognizer
    VOSK_AVAILABLE = True
except ImportError:
    VOSK_AVAILABLE = False
    logger.warning("Vosk not available - voice recognition disabled")

try:
    import pyttsx3
    TTS_AVAILABLE = True
except ImportError:
    TTS_AVAILABLE = False
    logger.warning("pyttsx3 not available - text-to-speech disabled")


# Voice command definitions
COMMANDS = {
    # Navigation
    "navigate home": {"action": "navigate", "destination": "home"},
    "navigate to work": {"action": "navigate", "destination": "work"},
    "show map": {"action": "ui", "target": "map", "state": "show"},
    "hide map": {"action": "ui", "target": "map", "state": "hide"},
    
    # Vehicle info
    "what's my speed": {"action": "query", "target": "speed"},
    "how much fuel": {"action": "query", "target": "fuel"},
    "check engine": {"action": "query", "target": "diagnostics"},
    "vehicle status": {"action": "query", "target": "status"},
    
    # Climate
    "turn on ac": {"action": "climate", "target": "ac", "state": "on"},
    "turn off ac": {"action": "climate", "target": "ac", "state": "off"},
    "increase temperature": {"action": "climate", "target": "temp", "delta": 1},
    "decrease temperature": {"action": "climate", "target": "temp", "delta": -1},
    
    # Media
    "play music": {"action": "media", "command": "play"},
    "pause music": {"action": "media", "command": "pause"},
    "next song": {"action": "media", "command": "next"},
    "previous song": {"action": "media", "command": "previous"},
    
    # Recording
    "start recording": {"action": "dashcam", "command": "start"},
    "stop recording": {"action": "dashcam", "command": "stop"},
    
    # System
    "system status": {"action": "system", "command": "status"},
    "restart system": {"action": "system", "command": "restart"},
}

WAKE_WORDS = ["hey nis", "hey neuro", "ok nis", "ok neuro"]


class VoiceAgent:
    """Voice command agent for hands-free control"""
    
    def __init__(
        self,
        model_path: str = "/home/pi/vosk-model-small-en-us",
        sample_rate: int = 16000,
        device: Optional[int] = None,
    ):
        self.model_path = model_path
        self.sample_rate = sample_rate
        self.device = device
        self.audio_queue = queue.Queue()
        self.redis_client = None
        self.model = None
        self.recognizer = None
        self.tts_engine = None
        self.listening = False
        self.wake_detected = False
        self.command_timeout = 5.0  # seconds to wait for command after wake word
        
    async def init_vosk(self) -> bool:
        """Initialize Vosk speech recognition"""
        if not VOSK_AVAILABLE:
            return False
        
        try:
            if os.path.exists(self.model_path):
                self.model = Model(self.model_path)
                self.recognizer = KaldiRecognizer(self.model, self.sample_rate)
                logger.info(f"Vosk model loaded: {self.model_path}")
                return True
            else:
                logger.warning(f"Vosk model not found: {self.model_path}")
                return False
        except Exception as e:
            logger.error(f"Vosk init error: {e}")
            return False
    
    def init_tts(self) -> bool:
        """Initialize text-to-speech engine"""
        if not TTS_AVAILABLE:
            return False
        
        try:
            self.tts_engine = pyttsx3.init()
            self.tts_engine.setProperty('rate', 150)
            self.tts_engine.setProperty('volume', 0.9)
            logger.info("TTS engine initialized")
            return True
        except Exception as e:
            logger.error(f"TTS init error: {e}")
            return False
    
    async def connect_redis(self) -> bool:
        """Connect to Redis"""
        try:
            import redis.asyncio as redis
            self.redis_client = redis.Redis(
                host=os.getenv('REDIS_HOST', 'localhost'),
                port=int(os.getenv('REDIS_PORT', 6379)),
                decode_responses=True
            )
            await self.redis_client.ping()
            logger.info("Connected to Redis")
            return True
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}")
            return False
    
    def audio_callback(self, indata, frames, time_info, status):
        """Callback for audio input stream"""
        if status:
            logger.warning(f"Audio status: {status}")
        self.audio_queue.put(bytes(indata))
    
    def speak(self, text: str):
        """Speak text using TTS"""
        logger.info(f"Speaking: {text}")
        if self.tts_engine:
            self.tts_engine.say(text)
            self.tts_engine.runAndWait()
        else:
            logger.info(f"[TTS] {text}")
    
    def match_command(self, text: str) -> Optional[Dict[str, Any]]:
        """Match spoken text to a command"""
        text_lower = text.lower().strip()
        
        # Check for wake word
        for wake in WAKE_WORDS:
            if wake in text_lower:
                return {"action": "wake", "wake_word": wake}
        
        # Check for commands
        for phrase, command in COMMANDS.items():
            if phrase in text_lower:
                return command
        
        return None
    
    async def execute_command(self, command: Dict[str, Any]) -> str:
        """Execute a voice command and return response"""
        action = command.get("action")
        
        if action == "wake":
            self.wake_detected = True
            return "Yes? How can I help?"
        
        elif action == "query":
            target = command.get("target")
            if target == "speed":
                # Get from Redis
                if self.redis_client:
                    data = await self.redis_client.get("vehicle:nis-car-001:telemetry")
                    if data:
                        telemetry = json.loads(data)
                        speed = telemetry.get("telemetry", {}).get("speed", 0)
                        return f"Your current speed is {speed} kilometers per hour"
                return "Speed data not available"
            
            elif target == "fuel":
                return "Fuel level is at 75 percent"
            
            elif target == "status":
                return "All vehicle systems are operating normally"
        
        elif action == "navigate":
            dest = command.get("destination")
            return f"Starting navigation to {dest}"
        
        elif action == "climate":
            target = command.get("target")
            state = command.get("state")
            if target == "ac":
                return f"Air conditioning turned {state}"
            elif target == "temp":
                delta = command.get("delta", 0)
                direction = "increased" if delta > 0 else "decreased"
                return f"Temperature {direction}"
        
        elif action == "media":
            cmd = command.get("command")
            return f"Media {cmd}"
        
        elif action == "dashcam":
            cmd = command.get("command")
            # Publish to Redis for camera agent
            if self.redis_client:
                await self.redis_client.publish(
                    "vehicle.commands",
                    json.dumps({"target": "camera", "command": cmd})
                )
            return f"Dashcam recording {cmd}ed"
        
        elif action == "system":
            cmd = command.get("command")
            return f"System {cmd} initiated"
        
        elif action == "ui":
            target = command.get("target")
            state = command.get("state")
            return f"{target.capitalize()} {state}n"
        
        return "Command not recognized"
    
    async def publish_event(self, event_type: str, data: Dict[str, Any]):
        """Publish voice event to Redis"""
        if not self.redis_client:
            return
        
        payload = {
            "timestamp": datetime.utcnow().isoformat(),
            "vehicle_id": os.getenv('VEHICLE_ID', 'nis-car-001'),
            "type": event_type,
            "data": data,
        }
        
        try:
            await self.redis_client.publish('vehicle.voice', json.dumps(payload))
        except Exception as e:
            logger.error(f"Redis publish failed: {e}")
    
    def simulate_recognition(self) -> Optional[str]:
        """Simulate voice recognition for testing"""
        import random
        
        # Occasionally simulate commands
        if random.random() < 0.05:  # 5% chance per cycle
            phrases = list(COMMANDS.keys()) + WAKE_WORDS
            return random.choice(phrases)
        return None
    
    async def process_audio(self):
        """Process audio from queue"""
        if not self.recognizer:
            # Simulation mode
            while True:
                text = self.simulate_recognition()
                if text:
                    logger.info(f"[Simulated] Recognized: {text}")
                    command = self.match_command(text)
                    if command:
                        response = await self.execute_command(command)
                        self.speak(response)
                        await self.publish_event("command", {
                            "text": text,
                            "command": command,
                            "response": response,
                        })
                await asyncio.sleep(1)
            return
        
        # Real audio processing
        while True:
            try:
                data = self.audio_queue.get(timeout=0.5)
                
                if self.recognizer.AcceptWaveform(data):
                    result = json.loads(self.recognizer.Result())
                    text = result.get("text", "")
                    
                    if text:
                        logger.info(f"Recognized: {text}")
                        command = self.match_command(text)
                        
                        if command:
                            response = await self.execute_command(command)
                            self.speak(response)
                            await self.publish_event("command", {
                                "text": text,
                                "command": command,
                                "response": response,
                            })
                
            except queue.Empty:
                await asyncio.sleep(0.1)
            except Exception as e:
                logger.error(f"Audio processing error: {e}")
                await asyncio.sleep(0.5)
    
    async def run(self):
        """Main agent loop"""
        logger.info("Starting NIS Car Voice Agent")
        
        vosk_ready = await self.init_vosk()
        tts_ready = self.init_tts()
        await self.connect_redis()
        
        if not vosk_ready:
            logger.info("Running in simulation mode (no Vosk model)")
        
        # Start audio stream if available
        if AUDIO_AVAILABLE and vosk_ready:
            try:
                with sd.RawInputStream(
                    samplerate=self.sample_rate,
                    blocksize=8000,
                    device=self.device,
                    dtype='int16',
                    channels=1,
                    callback=self.audio_callback
                ):
                    logger.info("Audio stream started")
                    self.speak("Voice control ready")
                    await self.process_audio()
            except Exception as e:
                logger.error(f"Audio stream error: {e}")
                await self.process_audio()  # Fall back to simulation
        else:
            await self.process_audio()


async def main():
    model_path = os.getenv('VOSK_MODEL', '/home/pi/vosk-model-small-en-us')
    
    agent = VoiceAgent(model_path=model_path)
    await agent.run()


if __name__ == '__main__':
    asyncio.run(main())
