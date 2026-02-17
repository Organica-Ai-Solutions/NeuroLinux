import 'package:flutter/material.dart';

import '../theme/neurolinux_theme.dart';

class NISBatteryGauge extends StatelessWidget {
  final double level;
  final bool showPercentage;
  final bool showTime;
  final Duration? estimatedTime;
  final double size;
  final String? label;

  const NISBatteryGauge({
    super.key,
    required this.level,
    this.showPercentage = true,
    this.showTime = false,
    this.estimatedTime,
    this.size = 80,
    this.label,
  });

  Color get _batteryColor {
    if (level > 50) return NeuroLinuxTheme.accentColor;
    if (level > 20) return NeuroLinuxTheme.warningColor;
    return NeuroLinuxTheme.errorColor;
  }

  IconData get _batteryIcon {
    if (level > 90) return Icons.battery_full;
    if (level > 70) return Icons.battery_6_bar;
    if (level > 50) return Icons.battery_5_bar;
    if (level > 30) return Icons.battery_3_bar;
    if (level > 15) return Icons.battery_2_bar;
    if (level > 5) return Icons.battery_1_bar;
    return Icons.battery_0_bar;
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.cardDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: _batteryColor.withOpacity(0.3)),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (label != null)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Text(
                label!,
                style: Theme.of(context).textTheme.labelMedium?.copyWith(
                  color: NeuroLinuxTheme.textSecondary,
                ),
              ),
            ),
          SizedBox(
            width: size,
            height: size,
            child: Stack(
              alignment: Alignment.center,
              children: [
                // Background circle
                SizedBox(
                  width: size,
                  height: size,
                  child: CircularProgressIndicator(
                    value: 1.0,
                    strokeWidth: 6,
                    backgroundColor: Colors.transparent,
                    valueColor: AlwaysStoppedAnimation(
                      NeuroLinuxTheme.textMuted.withOpacity(0.2),
                    ),
                  ),
                ),
                // Progress circle
                SizedBox(
                  width: size,
                  height: size,
                  child: CircularProgressIndicator(
                    value: level / 100,
                    strokeWidth: 6,
                    backgroundColor: Colors.transparent,
                    valueColor: AlwaysStoppedAnimation(_batteryColor),
                  ),
                ),
                // Battery icon and percentage
                Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(_batteryIcon, color: _batteryColor, size: size * 0.35),
                    if (showPercentage)
                      Text(
                        '${level.toInt()}%',
                        style: TextStyle(
                          color: _batteryColor,
                          fontSize: size * 0.18,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                  ],
                ),
              ],
            ),
          ),
          if (showTime && estimatedTime != null)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                _formatDuration(estimatedTime!),
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: NeuroLinuxTheme.textMuted,
                ),
              ),
            ),
          // Low battery warning
          if (level <= 20)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    Icons.warning_amber,
                    color: NeuroLinuxTheme.errorColor,
                    size: 14,
                  ),
                  const SizedBox(width: 4),
                  Text(
                    'LOW',
                    style: TextStyle(
                      color: NeuroLinuxTheme.errorColor,
                      fontSize: 10,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }

  String _formatDuration(Duration duration) {
    final hours = duration.inHours;
    final minutes = duration.inMinutes.remainder(60);
    if (hours > 0) {
      return '${hours}h ${minutes}m remaining';
    }
    return '${minutes}m remaining';
  }
}
