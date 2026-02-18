import 'package:flutter/material.dart';

enum RobotType {
  drone,
  arm,
  quadruped,
  mobile,
  humanoid,
}

enum RobotStatus {
  connected,
  disconnected,
  armed,
  error,
  calibrating,
}

class RobotModel {
  final String id;
  final String name;
  final RobotType type;
  final RobotStatus status;
  final String? ipAddress;
  final double batteryLevel;
  final bool isArmed;
  final List<String> capabilities;
  final Map<String, dynamic> telemetry;

  const RobotModel({
    required this.id,
    required this.name,
    required this.type,
    this.status = RobotStatus.disconnected,
    this.ipAddress,
    this.batteryLevel = 100.0,
    this.isArmed = false,
    this.capabilities = const [],
    this.telemetry = const {},
  });

  IconData get icon {
    switch (type) {
      case RobotType.drone:
        return Icons.flight;
      case RobotType.arm:
        return Icons.precision_manufacturing;
      case RobotType.quadruped:
        return Icons.pets;
      case RobotType.mobile:
        return Icons.smart_toy;
      case RobotType.humanoid:
        return Icons.accessibility_new;
    }
  }

  Color get statusColor {
    switch (status) {
      case RobotStatus.connected:
        return const Color(0xFF10B981);
      case RobotStatus.disconnected:
        return const Color(0xFF6B7280);
      case RobotStatus.armed:
        return const Color(0xFFF59E0B);
      case RobotStatus.error:
        return const Color(0xFFEF4444);
      case RobotStatus.calibrating:
        return const Color(0xFF3B82F6);
    }
  }

  String get typeLabel {
    switch (type) {
      case RobotType.drone:
        return 'Drone';
      case RobotType.arm:
        return 'Robot Arm';
      case RobotType.quadruped:
        return 'Quadruped';
      case RobotType.mobile:
        return 'Mobile Robot';
      case RobotType.humanoid:
        return 'Humanoid';
    }
  }

  RobotModel copyWith({
    String? id,
    String? name,
    RobotType? type,
    RobotStatus? status,
    String? ipAddress,
    double? batteryLevel,
    bool? isArmed,
    List<String>? capabilities,
    Map<String, dynamic>? telemetry,
  }) {
    return RobotModel(
      id: id ?? this.id,
      name: name ?? this.name,
      type: type ?? this.type,
      status: status ?? this.status,
      ipAddress: ipAddress ?? this.ipAddress,
      batteryLevel: batteryLevel ?? this.batteryLevel,
      isArmed: isArmed ?? this.isArmed,
      capabilities: capabilities ?? this.capabilities,
      telemetry: telemetry ?? this.telemetry,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'name': name,
      'type': type.name,
      'status': status.name,
      'ipAddress': ipAddress,
      'batteryLevel': batteryLevel,
      'isArmed': isArmed,
      'capabilities': capabilities,
      'telemetry': telemetry,
    };
  }

  factory RobotModel.fromJson(Map<String, dynamic> json) {
    return RobotModel(
      id: json['id'] as String,
      name: json['name'] as String,
      type: RobotType.values.firstWhere(
        (t) => t.name == json['type'],
        orElse: () => RobotType.mobile,
      ),
      status: RobotStatus.values.firstWhere(
        (s) => s.name == json['status'],
        orElse: () => RobotStatus.disconnected,
      ),
      ipAddress: json['ipAddress'] as String?,
      batteryLevel: (json['batteryLevel'] as num?)?.toDouble() ?? 100.0,
      isArmed: json['isArmed'] as bool? ?? false,
      capabilities: List<String>.from(json['capabilities'] ?? []),
      telemetry: Map<String, dynamic>.from(json['telemetry'] ?? {}),
    );
  }

  static List<RobotModel> get demoRobots => [
    const RobotModel(
      id: 'drone-001',
      name: 'Scout Drone',
      type: RobotType.drone,
      status: RobotStatus.connected,
      ipAddress: '192.168.1.101',
      batteryLevel: 87.0,
      capabilities: ['fly', 'camera', 'imu', 'gps', 'voice', 'vla'],
    ),
    const RobotModel(
      id: 'arm-001',
      name: 'UR5e Arm',
      type: RobotType.arm,
      status: RobotStatus.connected,
      ipAddress: '192.168.1.102',
      batteryLevel: 100.0,
      capabilities: ['multi_dof_arm', 'gripper', 'camera', 'depth_camera', 'force_torque', 'vla'],
    ),
    const RobotModel(
      id: 'xarm-1.6',
      name: 'Hiwonder xArm 1.6',
      type: RobotType.arm,
      status: RobotStatus.disconnected,
      ipAddress: 'localhost',
      batteryLevel: 100.0,
      capabilities: ['multi_dof_arm', 'gripper', 'vla', 'cosmos_cookoff', 'serial_usb'],
    ),
    const RobotModel(
      id: 'quad-001',
      name: 'Unitree Go2',
      type: RobotType.quadruped,
      status: RobotStatus.disconnected,
      capabilities: ['walk', 'camera', 'depth_camera', 'imu', 'lidar', 'slam', 'vla'],
    ),
    const RobotModel(
      id: 'mobile-001',
      name: 'Husky UGV',
      type: RobotType.mobile,
      status: RobotStatus.connected,
      ipAddress: '192.168.1.104',
      batteryLevel: 65.0,
      capabilities: ['drive', 'camera', 'lidar', 'imu', 'gps', 'slam', 'vla'],
    ),
    const RobotModel(
      id: 'pi5-001',
      name: 'NeuroLinux Pi 5',
      type: RobotType.mobile,
      status: RobotStatus.disconnected,
      capabilities: ['camera', 'voice', 'vla'],
    ),
  ];
}
