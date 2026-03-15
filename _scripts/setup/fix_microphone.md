# Fix Browser Microphone Access

## Quick Fix Steps

### 1. Check Browser Permissions
- **Chrome/Edge**: Click the lock icon (🔒) in the address bar
- Ensure "Microphone" is set to **Allow**
- If blocked, click "Reset permissions" and reload

### 2. Clear Browser Cache
```
Chrome/Edge: Settings > Privacy and security > Clear browsing data
- Check "Cached images and files"
- Time range: "All time"
- Clear data
```

### 3. Restart Browser
- Close ALL browser windows
- Reopen and try again

### 4. If Still Blocked
- Open a new Incognito/Private window
- Try microphone there
- If it works, it's an extension issue

### 5. Disable Conflicting Extensions
- Open chrome://extensions/
- Disable:
  - Any screen recorders
  - VPN extensions
  - Privacy/security extensions

### 6. System Level Check
- Windows: Settings > Privacy > Microphone
  - "Allow apps to access your microphone" = ON
  - "Allow desktop apps to access your microphone" = ON

### 7. Test with WebRTC Demo
Open: https://webrtc.github.io/samples/src/content/getusermedia/audio/
- If this works, the issue is in the app
- If this doesn't work, it's a browser/system issue

## For Your NIS Dashboard
If using the NeuroLinux UI:
1. Go to http://192.168.1.163:3000
2. Click microphone icon in voice control
3. Browser will ask for permission - click Allow
4. If no prompt appears, use the steps above
