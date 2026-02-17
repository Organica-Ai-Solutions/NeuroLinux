import 'package:flutter/material.dart';

import '../theme/neurolinux_theme.dart';

class NISJoystick extends StatefulWidget {
  final Function(double x, double y) onMove;
  final VoidCallback? onRelease;
  final double size;
  final double sensitivity;
  final double deadzone;
  final String? label;
  final bool showAxes;

  const NISJoystick({
    super.key,
    required this.onMove,
    this.onRelease,
    this.size = 150,
    this.sensitivity = 0.8,
    this.deadzone = 0.1,
    this.label,
    this.showAxes = true,
  });

  @override
  State<NISJoystick> createState() => _NISJoystickState();
}

class _NISJoystickState extends State<NISJoystick> {
  Offset _stickPosition = Offset.zero;
  bool _isDragging = false;

  void _updatePosition(Offset localPosition, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final maxRadius = size.width / 2 - 30;

    var delta = localPosition - center;
    final distance = delta.distance;

    if (distance > maxRadius) {
      delta = delta / distance * maxRadius;
    }

    setState(() {
      _stickPosition = delta;
    });

    // Normalize to -1 to 1 range
    var x = delta.dx / maxRadius * widget.sensitivity;
    var y =
        -delta.dy /
        maxRadius *
        widget.sensitivity; // Invert Y for intuitive control

    // Apply deadzone
    if (x.abs() < widget.deadzone) x = 0;
    if (y.abs() < widget.deadzone) y = 0;

    widget.onMove(x.clamp(-1.0, 1.0), y.clamp(-1.0, 1.0));
  }

  void _resetPosition() {
    setState(() {
      _stickPosition = Offset.zero;
      _isDragging = false;
    });
    widget.onMove(0, 0);
    widget.onRelease?.call();
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (widget.label != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Text(
              widget.label!,
              style: Theme.of(context).textTheme.labelLarge,
            ),
          ),
        GestureDetector(
          onPanStart: (details) {
            setState(() => _isDragging = true);
            _updatePosition(
              details.localPosition,
              Size(widget.size, widget.size),
            );
          },
          onPanUpdate: (details) {
            _updatePosition(
              details.localPosition,
              Size(widget.size, widget.size),
            );
          },
          onPanEnd: (_) => _resetPosition(),
          onPanCancel: _resetPosition,
          child: Container(
            width: widget.size,
            height: widget.size,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: NeuroLinuxTheme.surfaceDark,
              border: Border.all(
                color: _isDragging
                    ? NeuroLinuxTheme.primaryColor
                    : NeuroLinuxTheme.primaryColor.withOpacity(0.3),
                width: 2,
              ),
              boxShadow: _isDragging
                  ? [
                      BoxShadow(
                        color: NeuroLinuxTheme.primaryColor.withOpacity(0.3),
                        blurRadius: 20,
                        spreadRadius: 2,
                      ),
                    ]
                  : null,
            ),
            child: Stack(
              alignment: Alignment.center,
              children: [
                // Crosshair lines
                if (widget.showAxes) ...[
                  Container(
                    width: 1,
                    height: widget.size - 40,
                    color: NeuroLinuxTheme.textMuted.withOpacity(0.3),
                  ),
                  Container(
                    width: widget.size - 40,
                    height: 1,
                    color: NeuroLinuxTheme.textMuted.withOpacity(0.3),
                  ),
                ],
                // Joystick knob
                Transform.translate(
                  offset: _stickPosition,
                  child: Container(
                    width: 50,
                    height: 50,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      gradient: RadialGradient(
                        colors: [
                          NeuroLinuxTheme.primaryColor,
                          NeuroLinuxTheme.primaryColor.withOpacity(0.7),
                        ],
                      ),
                      boxShadow: [
                        BoxShadow(
                          color: NeuroLinuxTheme.primaryColor.withOpacity(0.5),
                          blurRadius: 15,
                          spreadRadius: 2,
                        ),
                      ],
                    ),
                    child: Center(
                      child: Container(
                        width: 20,
                        height: 20,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: Colors.white.withOpacity(0.3),
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
        if (widget.showAxes)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              'X: ${(_stickPosition.dx / (widget.size / 2 - 30) * 100).toStringAsFixed(0)}%  '
              'Y: ${(-_stickPosition.dy / (widget.size / 2 - 30) * 100).toStringAsFixed(0)}%',
              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                color: NeuroLinuxTheme.textMuted,
                fontFamily: 'monospace',
              ),
            ),
          ),
      ],
    );
  }
}
