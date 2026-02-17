import 'package:flutter/material.dart';

import '../theme/neurolinux_theme.dart';
import '../models/robot_model.dart';

class NISStatusIndicator extends StatelessWidget {
  final RobotModel robot;
  final bool compact;

  const NISStatusIndicator({
    super.key,
    required this.robot,
    this.compact = false,
  });

  @override
  Widget build(BuildContext context) {
    if (compact) {
      return _buildCompact(context);
    }
    return _buildFull(context);
  }

  Widget _buildCompact(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.cardDark,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(
          color: robot.statusColor.withOpacity(0.3),
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 10,
            height: 10,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: robot.statusColor,
              boxShadow: [
                BoxShadow(
                  color: robot.statusColor.withOpacity(0.5),
                  blurRadius: 6,
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Text(
            robot.name,
            style: Theme.of(context).textTheme.labelMedium,
          ),
        ],
      ),
    );
  }

  Widget _buildFull(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.cardDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: robot.statusColor.withOpacity(0.3),
        ),
      ),
      child: Row(
        children: [
          // Robot icon with status glow
          Container(
            width: 48,
            height: 48,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: robot.statusColor.withOpacity(0.1),
              border: Border.all(
                color: robot.statusColor.withOpacity(0.5),
                width: 2,
              ),
            ),
            child: Icon(
              robot.icon,
              color: robot.statusColor,
              size: 24,
            ),
          ),
          const SizedBox(width: 16),
          // Robot info
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  robot.name,
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 4),
                Row(
                  children: [
                    _StatusChip(
                      label: robot.status.name.toUpperCase(),
                      color: robot.statusColor,
                    ),
                    const SizedBox(width: 8),
                    _StatusChip(
                      label: robot.typeLabel,
                      color: NeuroLinuxTheme.textMuted,
                    ),
                    if (robot.isArmed) ...[
                      const SizedBox(width: 8),
                      _StatusChip(
                        label: 'ARMED',
                        color: NeuroLinuxTheme.warningColor,
                      ),
                    ],
                  ],
                ),
              ],
            ),
          ),
          // Battery and IP
          Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    _getBatteryIcon(robot.batteryLevel),
                    color: _getBatteryColor(robot.batteryLevel),
                    size: 20,
                  ),
                  const SizedBox(width: 4),
                  Text(
                    '${robot.batteryLevel.toInt()}%',
                    style: TextStyle(
                      color: _getBatteryColor(robot.batteryLevel),
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
              if (robot.ipAddress != null)
                Padding(
                  padding: const EdgeInsets.only(top: 4),
                  child: Text(
                    robot.ipAddress!,
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: NeuroLinuxTheme.textMuted,
                      fontFamily: 'monospace',
                    ),
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }

  IconData _getBatteryIcon(double level) {
    if (level > 90) return Icons.battery_full;
    if (level > 70) return Icons.battery_6_bar;
    if (level > 50) return Icons.battery_5_bar;
    if (level > 30) return Icons.battery_3_bar;
    if (level > 15) return Icons.battery_2_bar;
    return Icons.battery_1_bar;
  }

  Color _getBatteryColor(double level) {
    if (level > 50) return NeuroLinuxTheme.accentColor;
    if (level > 20) return NeuroLinuxTheme.warningColor;
    return NeuroLinuxTheme.errorColor;
  }
}

class _StatusChip extends StatelessWidget {
  final String label;
  final Color color;

  const _StatusChip({
    required this.label,
    required this.color,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: color.withOpacity(0.1),
        borderRadius: BorderRadius.circular(4),
        border: Border.all(
          color: color.withOpacity(0.3),
        ),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: color,
          fontSize: 10,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}
