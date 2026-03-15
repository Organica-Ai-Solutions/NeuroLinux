#!/usr/bin/env python3
"""
Test microphone access for NIS voice control.
Run this on Windows to test browser mic access.
"""

import webbrowser
import time

def open_voice_test():
    """Open browser to test microphone"""
    
    # Test 1: WebRTC demo
    print("Opening WebRTC microphone test...")
    webbrowser.open("https://webrtc.github.io/samples/src/content/getusermedia/audio/")
    time.sleep(3)
    
    # Test 2: Your NIS dashboard
    print("\nOpening your NIS dashboard...")
    webbrowser.open("http://192.168.1.163:3000")
    time.sleep(2)
    
    # Test 3: Voice control page
    print("\nOpening voice control page...")
    webbrowser.open("http://192.168.1.163:3000/voice")
    
    print("\n=== MICROPHONE TEST INSTRUCTIONS ===")
    print("1. Allow microphone when prompted")
    print("2. If no prompt, click the lock icon in address bar")
    print("3. Set Microphone to 'Allow'")
    print("4. Refresh the page")
    print("5. Try speaking into the mic")
    print("\nIf still not working:")
    print("- Try Incognito/Private window")
    print("- Disable VPN/proxy")
    print("- Check Windows Settings > Privacy > Microphone")

if __name__ == "__main__":
    open_voice_test()
    input("\nPress Enter to close...")
