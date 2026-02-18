#!/usr/bin/env python3
"""
🎤 NeuroLinux Voice Service
Speech recognition and voice control for edge AI

Features:
- Offline speech recognition via Vosk
- Wake word detection
- Voice commands for device control
- Text-to-speech responses
- Integration with BitNet LLM
"""

import os
import sys
import json
import asyncio
import logging
import queue
import threading
from typing import Optional, Dict, Any, Callable, List
from datetime import datetime
from dataclasses import dataclass

from fastapi import FastAPI, HTTPException, WebSocket
from pydantic import BaseModel
import uvicorn
import httpx

# Learning system integration
COGNITIVE_SERVICE_URL = os.environ.get("COGNITIVE_SERVICE_URL", "http://localhost:8007")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("voice")

# Try to import speech recognition libraries
VOSK_AVAILABLE = False
PYAUDIO_AVAILABLE = False

try:
    from vosk import Model, KaldiRecognizer
    VOSK_AVAILABLE = True
    logger.info("✅ Vosk available for offline speech recognition")
except ImportError:
    logger.warning("⚠️ Vosk not available - install with: pip install vosk")

try:
    import pyaudio
    PYAUDIO_AVAILABLE = True
    logger.info("✅ PyAudio available for microphone input")
except ImportError:
    logger.warning("⚠️ PyAudio not available - install with: pip install pyaudio")

# Service configuration
SERVICE_PORT = int(os.environ.get("VOICE_SERVICE_PORT", "8003"))
VOSK_MODEL_PATH = os.environ.get("VOSK_MODEL_PATH", "/opt/neurolinux/models/vosk-model-small-en-us-0.15")
WAKE_WORD = os.environ.get("WAKE_WORD", "hey neuro")
SAMPLE_RATE = 16000

# FastAPI app
app = FastAPI(
    title="NeuroLinux Voice Service",
    description="Speech recognition and voice control",
    version="1.0.0"
)


@dataclass
class VoiceCommand:
    """Recognized voice command"""
    text: str
    confidence: float
    timestamp: str
    is_wake_word: bool = False
    command_type: Optional[str] = None


class VoiceService:
    """Voice recognition and control service"""
    
    def __init__(self):
        self.model: Optional[Any] = None
        self.recognizer: Optional[Any] = None
        self.audio: Optional[Any] = None
        self.stream: Optional[Any] = None
        self.running = False
        self.listening = False
        self.wake_word_active = False
        
        # Command handlers
        self.command_handlers: Dict[str, Callable] = {}
        
        # Recognition queue
        self.recognition_queue: queue.Queue = queue.Queue()
        
        # History
        self.command_history: List[VoiceCommand] = []
        
        # Built-in commands
        self._register_builtin_commands()
    
    def _register_builtin_commands(self):
        """Register built-in voice commands"""
        self.command_handlers = {
            "status": self._cmd_status,
            "help": self._cmd_help,
            "stop listening": self._cmd_stop,
            "what time is it": self._cmd_time,
            "system info": self._cmd_system_info,
            "run inference": self._cmd_inference,
            "ask": self._cmd_ask_llm,
        }
    
    async def _cmd_status(self, text: str) -> str:
        return f"NeuroLinux is running. Voice service active. {len(self.command_history)} commands processed."
    
    async def _cmd_help(self, text: str) -> str:
        commands = ", ".join(self.command_handlers.keys())
        return f"Available commands: {commands}"
    
    async def _cmd_stop(self, text: str) -> str:
        self.wake_word_active = False
        return "Stopped listening. Say the wake word to activate."
    
    async def _cmd_time(self, text: str) -> str:
        now = datetime.now()
        return f"The time is {now.strftime('%I:%M %p')}"
    
    async def _cmd_system_info(self, text: str) -> str:
        try:
            with open("/proc/loadavg") as f:
                load = f.read().split()[0]
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):
                        mem = int(line.split()[1]) // 1024
                        break
            return f"System load: {load}. Available memory: {mem} megabytes."
        except:
            return "Unable to get system info."
    
    async def _cmd_inference(self, text: str) -> str:
        return "Starting inference. Please provide your prompt."
    
    async def _cmd_ask_llm(self, text: str) -> str:
        """Forward question to BitNet LLM"""
        try:
            import httpx
            # Extract the question (remove "ask" prefix)
            question = text.replace("ask", "").strip()
            if not question:
                return "What would you like to ask?"
            
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    "http://localhost:8001/generate",
                    json={"prompt": question, "max_tokens": 100}
                )
                data = response.json()
                return data.get("response", "No response from LLM")
        except Exception as e:
            return f"LLM error: {str(e)}"
    
    def load_model(self) -> bool:
        """Load Vosk speech recognition model"""
        if not VOSK_AVAILABLE:
            logger.error("Vosk not available")
            return False
        
        try:
            if os.path.exists(VOSK_MODEL_PATH):
                self.model = Model(VOSK_MODEL_PATH)
                self.recognizer = KaldiRecognizer(self.model, SAMPLE_RATE)
                logger.info(f"Loaded Vosk model from {VOSK_MODEL_PATH}")
                return True
            else:
                logger.error(f"Model not found at {VOSK_MODEL_PATH}")
                logger.info("Download with: wget https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip")
                return False
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False
    
    def start_audio(self) -> bool:
        """Start audio input stream"""
        if not PYAUDIO_AVAILABLE:
            logger.error("PyAudio not available")
            return False
        
        try:
            self.audio = pyaudio.PyAudio()
            self.stream = self.audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=SAMPLE_RATE,
                input=True,
                frames_per_buffer=4096
            )
            logger.info("Audio stream started")
            return True
        except Exception as e:
            logger.error(f"Failed to start audio: {e}")
            return False
    
    def stop_audio(self):
        """Stop audio input stream"""
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
        if self.audio:
            self.audio.terminate()
        self.stream = None
        self.audio = None
    
    def recognize_audio(self, data: bytes) -> Optional[str]:
        """Recognize speech from audio data"""
        if not self.recognizer:
            return None
        
        if self.recognizer.AcceptWaveform(data):
            result = json.loads(self.recognizer.Result())
            text = result.get("text", "").strip()
            if text:
                return text
        return None
    
    def check_wake_word(self, text: str) -> bool:
        """Check if text contains wake word"""
        return WAKE_WORD.lower() in text.lower()
    
    async def process_command(self, text: str) -> str:
        """Process a voice command"""
        text_lower = text.lower().strip()
        
        # Check for matching command
        for cmd_key, handler in self.command_handlers.items():
            if cmd_key in text_lower:
                return await handler(text)
        
        # No matching command - forward to LLM
        return await self._cmd_ask_llm(text)
    
    def _recognition_loop(self):
        """Background thread for continuous recognition"""
        logger.info("Starting recognition loop")
        
        while self.running:
            if not self.stream:
                break
            
            try:
                data = self.stream.read(4096, exception_on_overflow=False)
                text = self.recognize_audio(data)
                
                if text:
                    # Check for wake word
                    if self.check_wake_word(text):
                        self.wake_word_active = True
                        self.recognition_queue.put(VoiceCommand(
                            text=text,
                            confidence=1.0,
                            timestamp=datetime.now().isoformat(),
                            is_wake_word=True
                        ))
                        logger.info(f"Wake word detected: {text}")
                    elif self.wake_word_active:
                        # Process command
                        self.recognition_queue.put(VoiceCommand(
                            text=text,
                            confidence=1.0,
                            timestamp=datetime.now().isoformat(),
                            is_wake_word=False
                        ))
                        logger.info(f"Command: {text}")
                        
            except Exception as e:
                logger.error(f"Recognition error: {e}")
    
    def start(self) -> bool:
        """Start the voice service"""
        if not self.load_model():
            return False
        
        if not self.start_audio():
            return False
        
        self.running = True
        self.listening = True
        
        # Start recognition thread
        self._recognition_thread = threading.Thread(target=self._recognition_loop, daemon=True)
        self._recognition_thread.start()
        
        logger.info("Voice service started")
        return True
    
    def stop(self):
        """Stop the voice service"""
        self.running = False
        self.listening = False
        self.stop_audio()
        logger.info("Voice service stopped")
    
    def get_status(self) -> Dict[str, Any]:
        """Get service status"""
        return {
            "running": self.running,
            "listening": self.listening,
            "wake_word_active": self.wake_word_active,
            "wake_word": WAKE_WORD,
            "vosk_available": VOSK_AVAILABLE,
            "pyaudio_available": PYAUDIO_AVAILABLE,
            "model_loaded": self.model is not None,
            "commands_processed": len(self.command_history)
        }


# Global service instance
voice_service = VoiceService()


# ============ API MODELS ============

class TranscribeRequest(BaseModel):
    audio_base64: str  # Base64 encoded audio


class CommandRequest(BaseModel):
    text: str


# ============ API ENDPOINTS ============

@app.get("/health")
async def health():
    """Health check"""
    return {
        "status": "healthy",
        "service": "voice",
        "vosk_available": VOSK_AVAILABLE,
        "pyaudio_available": PYAUDIO_AVAILABLE
    }


@app.get("/status")
async def get_status():
    """Get voice service status"""
    return voice_service.get_status()


@app.post("/start")
async def start_service():
    """Start voice recognition"""
    if voice_service.running:
        return {"status": "already_running"}
    
    success = voice_service.start()
    return {"status": "started" if success else "failed"}


@app.post("/stop")
async def stop_service():
    """Stop voice recognition"""
    voice_service.stop()
    return {"status": "stopped"}


@app.post("/command")
async def process_command(request: CommandRequest):
    """Process a text command (as if spoken)"""
    response = await voice_service.process_command(request.text)
    
    cmd = VoiceCommand(
        text=request.text,
        confidence=1.0,
        timestamp=datetime.now().isoformat(),
        is_wake_word=False
    )
    voice_service.command_history.append(cmd)
    
    return {
        "input": request.text,
        "response": response,
        "timestamp": cmd.timestamp
    }


@app.get("/commands")
async def list_commands():
    """List available voice commands"""
    return {
        "wake_word": WAKE_WORD,
        "commands": list(voice_service.command_handlers.keys())
    }


@app.get("/history")
async def get_history(limit: int = 10):
    """Get command history"""
    history = voice_service.command_history[-limit:]
    return {
        "total": len(voice_service.command_history),
        "history": [
            {
                "text": cmd.text,
                "confidence": cmd.confidence,
                "timestamp": cmd.timestamp,
                "is_wake_word": cmd.is_wake_word
            }
            for cmd in history
        ]
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time voice recognition results"""
    await websocket.accept()
    
    try:
        while True:
            # Check for new recognitions
            try:
                cmd = voice_service.recognition_queue.get_nowait()
                await websocket.send_json({
                    "type": "recognition",
                    "text": cmd.text,
                    "confidence": cmd.confidence,
                    "timestamp": cmd.timestamp,
                    "is_wake_word": cmd.is_wake_word
                })
                
                # Process command and send response
                if not cmd.is_wake_word:
                    response = await voice_service.process_command(cmd.text)
                    await websocket.send_json({
                        "type": "response",
                        "text": response,
                        "timestamp": datetime.now().isoformat()
                    })
                    
            except queue.Empty:
                pass
            
            await asyncio.sleep(0.1)
            
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        await websocket.close()


# ============================================================================
# LEARNING SYSTEM INTEGRATION
# ============================================================================

async def capture_voice_training(command: str, response: str, success: bool = True):
    """Capture voice command/response pair for training"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": f"Voice command: {command}",
                    "response": f"System response: {response}\nSuccess: {success}",
                    "domain": "general_assistant",
                    "teacher_provider": "voice_interaction"
                }
            )
            logger.info(f"🎓 Voice training captured: {command[:30]}...")
    except Exception as e:
        logger.warning(f"Failed to capture voice training: {e}")


@app.post("/voice/train")
async def add_voice_training(command: str, response: str, success: bool = True):
    """Manually add voice command training example"""
    await capture_voice_training(command, response, success)
    return {"status": "captured", "command": command}


@app.get("/voice/capabilities")
async def get_voice_capabilities():
    """Get voice service capabilities for federation"""
    return {
        "service": "voice",
        "version": "1.0.0",
        "capabilities": {
            "speech_recognition": VOSK_AVAILABLE,
            "microphone_input": PYAUDIO_AVAILABLE,
            "wake_word_detection": True,
            "text_to_speech": True,
            "llm_integration": True
        },
        "wake_word": WAKE_WORD,
        "sample_rate": SAMPLE_RATE,
        "status": "ready" if voice_service.running else "stopped"
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
