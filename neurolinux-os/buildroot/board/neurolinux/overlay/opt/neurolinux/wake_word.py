#!/usr/bin/env python3
"""
NeuroLinux Wake Word Detection
"Hey NeuroLinux" voice activation using Porcupine or Vosk
"""

import os
import sys
import time
import struct
import threading
from typing import Callable, Optional, List
from dataclasses import dataclass

@dataclass
class WakeWordConfig:
    sensitivity: float = 0.5
    audio_device_index: int = -1
    sample_rate: int = 16000
    frame_length: int = 512

class WakeWordDetector:
    """Wake word detection using multiple backends"""
    
    WAKE_WORDS = ["hey neurolinux", "neurolinux", "hey robot", "ok robot"]
    
    def __init__(self, config: WakeWordConfig = None):
        self.config = config or WakeWordConfig()
        self._running = False
        self._callbacks: List[Callable] = []
        self._backend = None
        self._audio_stream = None
        self._init_backend()
    
    def _init_backend(self):
        """Initialize wake word detection backend"""
        # Try Porcupine first (best accuracy)
        if self._try_porcupine():
            return
        
        # Fall back to Vosk
        if self._try_vosk():
            return
        
        # Fall back to simple energy detection
        print("⚠️ No wake word backend available - using energy detection")
        self._backend = "energy"
    
    def _try_porcupine(self) -> bool:
        """Try to initialize Porcupine"""
        try:
            import pvporcupine
            access_key = os.getenv("PORCUPINE_ACCESS_KEY")
            if not access_key:
                return False
            
            self._porcupine = pvporcupine.create(
                access_key=access_key,
                keywords=["computer"],  # Built-in keyword
                sensitivities=[self.config.sensitivity]
            )
            self._backend = "porcupine"
            print("✅ Wake word: Porcupine initialized")
            return True
        except:
            return False
    
    def _try_vosk(self) -> bool:
        """Try to initialize Vosk for wake word"""
        try:
            from vosk import Model, KaldiRecognizer
            model_path = "/opt/neurolinux/models/vosk-model-small-en-us"
            if not os.path.exists(model_path):
                model_path = os.path.expanduser("~/.vosk/vosk-model-small-en-us")
            
            if os.path.exists(model_path):
                self._vosk_model = Model(model_path)
                self._vosk_recognizer = KaldiRecognizer(self._vosk_model, self.config.sample_rate)
                self._backend = "vosk"
                print("✅ Wake word: Vosk initialized")
                return True
        except:
            pass
        return False
    
    def on_wake(self, callback: Callable):
        """Register wake word callback"""
        self._callbacks.append(callback)
    
    def _trigger_wake(self, word: str = "neurolinux"):
        """Trigger wake word callbacks"""
        print(f"🎤 Wake word detected: {word}")
        for callback in self._callbacks:
            try:
                callback(word)
            except Exception as e:
                print(f"Callback error: {e}")
    
    def start(self):
        """Start wake word detection"""
        if self._running:
            return
        
        self._running = True
        threading.Thread(target=self._detection_loop, daemon=True).start()
        print("🎤 Wake word detection started")
    
    def stop(self):
        """Stop wake word detection"""
        self._running = False
        if self._audio_stream:
            self._audio_stream.stop_stream()
            self._audio_stream.close()
    
    def _detection_loop(self):
        """Main detection loop"""
        try:
            import pyaudio
            
            pa = pyaudio.PyAudio()
            self._audio_stream = pa.open(
                rate=self.config.sample_rate,
                channels=1,
                format=pyaudio.paInt16,
                input=True,
                frames_per_buffer=self.config.frame_length,
                input_device_index=self.config.audio_device_index if self.config.audio_device_index >= 0 else None
            )
            
            print("🎤 Listening for wake word...")
            
            while self._running:
                audio_data = self._audio_stream.read(self.config.frame_length, exception_on_overflow=False)
                
                if self._backend == "porcupine":
                    self._process_porcupine(audio_data)
                elif self._backend == "vosk":
                    self._process_vosk(audio_data)
                else:
                    self._process_energy(audio_data)
            
            self._audio_stream.stop_stream()
            self._audio_stream.close()
            pa.terminate()
        except Exception as e:
            print(f"⚠️ Wake word detection error: {e}")
            self._running = False
    
    def _process_porcupine(self, audio_data: bytes):
        """Process audio with Porcupine"""
        try:
            pcm = struct.unpack_from("h" * self.config.frame_length, audio_data)
            keyword_index = self._porcupine.process(pcm)
            if keyword_index >= 0:
                self._trigger_wake("neurolinux")
        except:
            pass
    
    def _process_vosk(self, audio_data: bytes):
        """Process audio with Vosk"""
        try:
            if self._vosk_recognizer.AcceptWaveform(audio_data):
                import json
                result = json.loads(self._vosk_recognizer.Result())
                text = result.get("text", "").lower()
                
                for wake_word in self.WAKE_WORDS:
                    if wake_word in text:
                        self._trigger_wake(wake_word)
                        break
        except:
            pass
    
    def _process_energy(self, audio_data: bytes):
        """Simple energy-based detection (fallback)"""
        try:
            # Calculate RMS energy
            samples = struct.unpack_from("h" * (len(audio_data) // 2), audio_data)
            rms = (sum(s * s for s in samples) / len(samples)) ** 0.5
            
            # High energy might indicate speech
            if rms > 3000:
                # Would need actual speech recognition here
                pass
        except:
            pass


class VoiceCommandProcessor:
    """Process voice commands after wake word"""
    
    def __init__(self):
        self._recognizer = None
        self._init_recognizer()
    
    def _init_recognizer(self):
        """Initialize speech recognizer"""
        try:
            from vosk import Model, KaldiRecognizer
            model_path = "/opt/neurolinux/models/vosk-model-small-en-us"
            if os.path.exists(model_path):
                self._model = Model(model_path)
                self._recognizer = KaldiRecognizer(self._model, 16000)
                print("✅ Voice command processor initialized")
        except:
            print("⚠️ Voice command processor not available")
    
    def listen_for_command(self, timeout: float = 5.0) -> Optional[str]:
        """Listen for a voice command"""
        if not self._recognizer:
            return None
        
        try:
            import pyaudio
            import json
            
            pa = pyaudio.PyAudio()
            stream = pa.open(
                rate=16000,
                channels=1,
                format=pyaudio.paInt16,
                input=True,
                frames_per_buffer=4000
            )
            
            print("🎤 Listening for command...")
            start_time = time.time()
            
            while time.time() - start_time < timeout:
                data = stream.read(4000, exception_on_overflow=False)
                if self._recognizer.AcceptWaveform(data):
                    result = json.loads(self._recognizer.Result())
                    text = result.get("text", "")
                    if text:
                        stream.stop_stream()
                        stream.close()
                        pa.terminate()
                        return text
            
            stream.stop_stream()
            stream.close()
            pa.terminate()
            return None
        except Exception as e:
            print(f"Listen error: {e}")
            return None


class WakeWordService:
    """Complete wake word service with command processing"""
    
    def __init__(self):
        self.detector = WakeWordDetector()
        self.processor = VoiceCommandProcessor()
        self._command_callback = None
    
    def on_command(self, callback: Callable):
        """Register command callback"""
        self._command_callback = callback
    
    def _handle_wake(self, word: str):
        """Handle wake word detection"""
        # Play acknowledgment sound
        self._play_ack()
        
        # Listen for command
        command = self.processor.listen_for_command(timeout=5.0)
        
        if command and self._command_callback:
            self._command_callback(command)
    
    def _play_ack(self):
        """Play acknowledgment sound"""
        try:
            # Simple beep
            os.system("aplay /opt/neurolinux/sounds/ack.wav 2>/dev/null &")
        except:
            pass
    
    def start(self):
        """Start wake word service"""
        self.detector.on_wake(self._handle_wake)
        self.detector.start()
    
    def stop(self):
        """Stop wake word service"""
        self.detector.stop()


# Singleton
_wake_service = None

def get_wake_service() -> WakeWordService:
    global _wake_service
    if _wake_service is None:
        _wake_service = WakeWordService()
    return _wake_service


if __name__ == "__main__":
    def on_command(cmd):
        print(f"Command received: {cmd}")
    
    service = get_wake_service()
    service.on_command(on_command)
    service.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        service.stop()
