import 'package:flutter/material.dart';

import '../theme/neurolinux_theme.dart';
import '../models/robot_model.dart';
import '../models/genui_layout.dart';
import '../widgets/widgets.dart';

class GenUIRenderer extends StatelessWidget {
  final GenUILayout layout;
  final RobotModel robot;
  final Function(double x, double y)? onJoystickMove;
  final Function(String message)? onChatMessage;
  final List<ChatMessage> chatMessages;

  const GenUIRenderer({
    super.key,
    required this.layout,
    required this.robot,
    this.onJoystickMove,
    this.onChatMessage,
    this.chatMessages = const [],
  });

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final cellWidth = constraints.maxWidth / layout.gridColumns;
        final cellHeight = constraints.maxHeight / layout.gridRows;

        return Stack(
          children: layout.components
              .where((c) => c.visible)
              .map((component) => _buildComponent(component, cellWidth, cellHeight))
              .toList(),
        );
      },
    );
  }

  Widget _buildComponent(GenUIComponent component, double cellWidth, double cellHeight) {
    final left = component.position['x']! * cellWidth;
    final top = component.position['y']! * cellHeight;
    final width = component.size['width']! * cellWidth;
    final height = component.size['height']! * cellHeight;

    return Positioned(
      left: left + 8,
      top: top + 8,
      width: width - 16,
      height: height - 16,
      child: _renderWidget(component),
    );
  }

  Widget _renderWidget(GenUIComponent component) {
    switch (component.widgetType) {
      case 'joystick':
        return Center(
          child: NISJoystick(
            onMove: onJoystickMove ?? (x, y) {},
            label: component.label,
          ),
        );
      case 'camera_feed':
        return NISCameraFeed(label: component.label);
      case 'battery_gauge':
        return Center(
          child: NISBatteryGauge(level: robot.batteryLevel, label: component.label),
        );
      case 'status_indicator':
        return NISStatusIndicator(robot: robot);
      case 'chat_interface':
        return NISChatInterface(messages: chatMessages, onMessage: onChatMessage);
      case 'cosmos_demo':
        return CosmosDemoInterface(onExecuteCommand: onChatMessage);
      case 'slider':
        return _GenUISlider(
          label: component.label,
          min: (component.properties['min'] as num?)?.toDouble() ?? 0,
          max: (component.properties['max'] as num?)?.toDouble() ?? 100,
        );
      case 'button':
        return _GenUIButton(label: component.label, color: component.style['color'] as String?);
      case 'map_view':
      case 'mobile_nav':
        return _GenUIMapView(label: component.label);
      default:
        return _GenUIPlaceholder(label: component.label, type: component.widgetType);
    }
  }
}

class _GenUISlider extends StatefulWidget {
  final String label;
  final double min;
  final double max;

  const _GenUISlider({required this.label, required this.min, required this.max});

  @override
  State<_GenUISlider> createState() => _GenUISliderState();
}

class _GenUISliderState extends State<_GenUISlider> {
  late double _value;

  @override
  void initState() {
    super.initState();
    _value = (widget.min + widget.max) / 2;
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.cardDark,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(widget.label, style: TextStyle(color: NeuroLinuxTheme.textSecondary)),
              Text(
                _value.toStringAsFixed(1),
                style: TextStyle(color: NeuroLinuxTheme.primaryColor, fontWeight: FontWeight.bold),
              ),
            ],
          ),
          Slider(value: _value, min: widget.min, max: widget.max, onChanged: (v) => setState(() => _value = v)),
        ],
      ),
    );
  }
}

class _GenUIButton extends StatelessWidget {
  final String label;
  final String? color;

  const _GenUIButton({required this.label, this.color});

  Color get _color {
    switch (color?.toLowerCase()) {
      case 'green': return NeuroLinuxTheme.accentColor;
      case 'red': return NeuroLinuxTheme.errorColor;
      case 'orange': return NeuroLinuxTheme.warningColor;
      default: return NeuroLinuxTheme.primaryColor;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Center(
      child: ElevatedButton(
        onPressed: () {},
        style: ElevatedButton.styleFrom(
          backgroundColor: _color,
          foregroundColor: Colors.white,
          minimumSize: const Size(double.infinity, 48),
        ),
        child: Text(label),
      ),
    );
  }
}

class _GenUIMapView extends StatelessWidget {
  final String label;

  const _GenUIMapView({required this.label});

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.cardDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: NeuroLinuxTheme.primaryColor.withOpacity(0.2)),
      ),
      child: Stack(
        children: [
          Center(
            child: Container(
              width: 20,
              height: 20,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: NeuroLinuxTheme.primaryColor,
              ),
              child: const Icon(Icons.navigation, color: Colors.white, size: 12),
            ),
          ),
          Positioned(
            top: 8,
            left: 8,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              decoration: BoxDecoration(color: Colors.black54, borderRadius: BorderRadius.circular(4)),
              child: Text(label, style: const TextStyle(color: Colors.white, fontSize: 12)),
            ),
          ),
        ],
      ),
    );
  }
}

class _GenUIPlaceholder extends StatelessWidget {
  final String label;
  final String type;

  const _GenUIPlaceholder({required this.label, required this.type});

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.cardDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: NeuroLinuxTheme.textMuted.withOpacity(0.3)),
      ),
      child: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.widgets_outlined, color: NeuroLinuxTheme.textMuted),
            const SizedBox(height: 8),
            Text(label, style: TextStyle(color: NeuroLinuxTheme.textMuted)),
            Text(type, style: TextStyle(color: NeuroLinuxTheme.textMuted.withOpacity(0.5), fontSize: 10)),
          ],
        ),
      ),
    );
  }
}
