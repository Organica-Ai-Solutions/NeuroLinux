import 'package:flutter/material.dart';

import '../theme/neurolinux_theme.dart';

class NISCameraFeed extends StatefulWidget {
  final String? streamUrl;
  final String label;
  final bool showOverlay;
  final bool showControls;
  final VoidCallback? onFullscreen;
  final VoidCallback? onSnapshot;

  const NISCameraFeed({
    super.key,
    this.streamUrl,
    this.label = 'Camera',
    this.showOverlay = true,
    this.showControls = true,
    this.onFullscreen,
    this.onSnapshot,
  });

  @override
  State<NISCameraFeed> createState() => _NISCameraFeedState();
}

class _NISCameraFeedState extends State<NISCameraFeed> {
  bool _isConnected = false;
  bool _isRecording = false;

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.surfaceDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
        ),
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(12),
        child: Stack(
          fit: StackFit.expand,
          children: [
            // Video feed placeholder
            _buildVideoFeed(),
            
            // Overlay
            if (widget.showOverlay) _buildOverlay(),
            
            // Controls
            if (widget.showControls) _buildControls(),
          ],
        ),
      ),
    );
  }

  Widget _buildVideoFeed() {
    if (widget.streamUrl == null || !_isConnected) {
      return Container(
        color: Colors.black,
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.videocam_off,
                size: 48,
                color: NeuroLinuxTheme.textMuted,
              ),
              const SizedBox(height: 12),
              Text(
                widget.streamUrl == null 
                    ? 'No stream URL' 
                    : 'Connecting...',
                style: TextStyle(
                  color: NeuroLinuxTheme.textMuted,
                ),
              ),
              if (widget.streamUrl == null)
                Padding(
                  padding: const EdgeInsets.only(top: 16),
                  child: ElevatedButton.icon(
                    onPressed: () {
                      // Simulate connection
                      setState(() => _isConnected = true);
                    },
                    icon: const Icon(Icons.play_arrow),
                    label: const Text('Demo Mode'),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
                      foregroundColor: NeuroLinuxTheme.primaryColor,
                    ),
                  ),
                ),
            ],
          ),
        ),
      );
    }

    // In production, this would be a video player widget
    // For now, show a demo gradient
    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            Colors.grey[900]!,
            Colors.grey[800]!,
          ],
        ),
      ),
      child: Stack(
        children: [
          // Simulated camera view
          Center(
            child: Icon(
              Icons.smart_toy,
              size: 80,
              color: NeuroLinuxTheme.primaryColor.withOpacity(0.3),
            ),
          ),
          // Scan lines effect
          ...List.generate(20, (index) {
            return Positioned(
              top: index * 20.0,
              left: 0,
              right: 0,
              child: Container(
                height: 1,
                color: NeuroLinuxTheme.primaryColor.withOpacity(0.05),
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildOverlay() {
    return Positioned(
      top: 0,
      left: 0,
      right: 0,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              Colors.black.withOpacity(0.7),
              Colors.transparent,
            ],
          ),
        ),
        child: Row(
          children: [
            // Label
            Text(
              widget.label,
              style: const TextStyle(
                color: Colors.white,
                fontWeight: FontWeight.w600,
              ),
            ),
            const Spacer(),
            // Recording indicator
            if (_isRecording)
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: NeuroLinuxTheme.errorColor,
                  borderRadius: BorderRadius.circular(4),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 8,
                      height: 8,
                      decoration: const BoxDecoration(
                        shape: BoxShape.circle,
                        color: Colors.white,
                      ),
                    ),
                    const SizedBox(width: 4),
                    const Text(
                      'REC',
                      style: TextStyle(
                        color: Colors.white,
                        fontSize: 10,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ],
                ),
              ),
            const SizedBox(width: 8),
            // Connection status
            Container(
              width: 8,
              height: 8,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: _isConnected 
                    ? NeuroLinuxTheme.accentColor 
                    : NeuroLinuxTheme.errorColor,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildControls() {
    return Positioned(
      bottom: 0,
      left: 0,
      right: 0,
      child: Container(
        padding: const EdgeInsets.all(8),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.bottomCenter,
            end: Alignment.topCenter,
            colors: [
              Colors.black.withOpacity(0.7),
              Colors.transparent,
            ],
          ),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            // Snapshot button
            IconButton(
              onPressed: widget.onSnapshot ?? () {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(content: Text('Snapshot saved')),
                );
              },
              icon: const Icon(Icons.camera_alt),
              color: Colors.white,
              iconSize: 20,
            ),
            // Record button
            IconButton(
              onPressed: () {
                setState(() => _isRecording = !_isRecording);
              },
              icon: Icon(_isRecording ? Icons.stop : Icons.fiber_manual_record),
              color: _isRecording ? NeuroLinuxTheme.errorColor : Colors.white,
              iconSize: 20,
            ),
            // Fullscreen button
            IconButton(
              onPressed: widget.onFullscreen,
              icon: const Icon(Icons.fullscreen),
              color: Colors.white,
              iconSize: 20,
            ),
          ],
        ),
      ),
    );
  }
}
