import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:http/http.dart' as http;

import '../theme/neurolinux_theme.dart';
import '../models/robot_model.dart';

// ─────────────────────────────────────────────────────────────────────────────
//  Device type definitions
// ─────────────────────────────────────────────────────────────────────────────

enum _DeviceType {
  xArm,
  camera,
  sensor,
  generic,
}

class _DeviceDef {
  final _DeviceType type;
  final String label;
  final IconData icon;
  final String description;

  const _DeviceDef(this.type, this.label, this.icon, this.description);
}

const _deviceDefs = [
  _DeviceDef(
    _DeviceType.xArm,
    'Hiwonder xArm',
    Icons.precision_manufacturing,
    '6-DOF desktop robot arm via USB serial (xArm 1S / 1.6)',
  ),
  _DeviceDef(
    _DeviceType.camera,
    'Camera',
    Icons.videocam,
    'USB or CSI camera (/dev/video*)',
  ),
  _DeviceDef(
    _DeviceType.sensor,
    'Sensor / IMU',
    Icons.sensors,
    'Serial or I²C sensor (IMU, GPS, lidar, etc.)',
  ),
  _DeviceDef(
    _DeviceType.generic,
    'Generic Device',
    Icons.usb,
    'Any USB or serial device',
  ),
];

// ─────────────────────────────────────────────────────────────────────────────
//  Wizard widget
// ─────────────────────────────────────────────────────────────────────────────

class AddDeviceWizard extends StatefulWidget {
  /// Called when a device is successfully added. Passes the new RobotModel.
  final void Function(RobotModel)? onDeviceAdded;

  const AddDeviceWizard({super.key, this.onDeviceAdded});

  @override
  State<AddDeviceWizard> createState() => _AddDeviceWizardState();
}

class _AddDeviceWizardState extends State<AddDeviceWizard> {
  int _step = 0;
  _DeviceDef? _selected;

  // xArm fields
  String _xArmPort = '/dev/ttyUSB0';
  String _xArmModel = '1.6';
  String _xArmName = 'Hiwonder xArm 1.6';

  // Generic / camera fields
  String _genericPort = '';
  String _genericName = '';

  // Status
  bool _testing = false;
  bool? _testPassed;
  String _testMessage = '';

  // NeuroLinux Core base URL (adjust via env or settings)
  static const _coreUrl = 'http://localhost:8080';

  // ── step helpers ────────────────────────────────────────────────────────────

  void _nextStep() => setState(() {
        if (_step < 2) _step++;
      });

  void _prevStep() => setState(() {
        if (_step > 0) {
          _step--;
          _testPassed = null;
          _testMessage = '';
        }
      });

  // ── connection test ─────────────────────────────────────────────────────────

  Future<void> _testConnection() async {
    setState(() {
      _testing = true;
      _testPassed = null;
      _testMessage = 'Testing connection…';
    });

    try {
      if (_selected?.type == _DeviceType.xArm) {
        // Ask NeuroLinux Core for xArm status
        final uri = Uri.parse('$_coreUrl/v4/xarm/status');
        final resp = await http.get(uri).timeout(const Duration(seconds: 5));
        if (resp.statusCode == 200) {
          final data = jsonDecode(resp.body) as Map<String, dynamic>;
          final detected = data['detected'] == true;
          final port = data['port'] as String? ?? '';
          setState(() {
            _testPassed = detected;
            _testMessage = detected
                ? 'xArm detected on $port'
                : 'xArm not detected. Check USB cable and power.';
          });
        } else {
          setState(() {
            _testPassed = false;
            _testMessage = 'NeuroLinux Core responded with ${resp.statusCode}';
          });
        }
      } else if (_selected?.type == _DeviceType.camera) {
        // Ask NeuroLinux Core for device list
        final uri = Uri.parse('$_coreUrl/v4/devices');
        final resp = await http.get(uri).timeout(const Duration(seconds: 5));
        if (resp.statusCode == 200) {
          final data = jsonDecode(resp.body) as Map<String, dynamic>;
          final devices = data['devices'] as List? ?? [];
          final hasCam = devices.any((d) => (d['type'] as String?) == 'camera');
          setState(() {
            _testPassed = hasCam;
            _testMessage = hasCam ? 'Camera detected' : 'No camera found on /dev/video*';
          });
        } else {
          setState(() {
            _testPassed = false;
            _testMessage = 'NeuroLinux Core not reachable';
          });
        }
      } else {
        // Generic — just ping NeuroLinux Core
        final uri = Uri.parse('$_coreUrl/v4/health');
        final resp = await http.get(uri).timeout(const Duration(seconds: 5));
        setState(() {
          _testPassed = resp.statusCode == 200;
          _testMessage = resp.statusCode == 200
              ? 'NeuroLinux Core reachable — device can be added'
              : 'NeuroLinux Core not reachable (${resp.statusCode})';
        });
      }
    } catch (e) {
      setState(() {
        _testPassed = false;
        _testMessage = 'Connection failed: $e';
      });
    } finally {
      setState(() => _testing = false);
    }
  }

  // ── finish ──────────────────────────────────────────────────────────────────

  void _finish() {
    if (_selected == null) return;

    final RobotModel newDevice;
    if (_selected!.type == _DeviceType.xArm) {
      newDevice = RobotModel(
        id: 'xarm-${DateTime.now().millisecondsSinceEpoch}',
        name: _xArmName.isEmpty ? 'Hiwonder xArm $_xArmModel' : _xArmName,
        type: RobotType.arm,
        status: _testPassed == true ? RobotStatus.connected : RobotStatus.disconnected,
        ipAddress: 'localhost',
        batteryLevel: 100.0,
        capabilities: ['multi_dof_arm', 'gripper', 'vla', 'cosmos_cookoff', 'serial_usb'],
        telemetry: {
          'port': _xArmPort,
          'model': 'xArm $_xArmModel',
          'baud': _xArmModel == '1.6' ? 115200 : 9600,
        },
      );
    } else {
      newDevice = RobotModel(
        id: '${_selected!.type.name}-${DateTime.now().millisecondsSinceEpoch}',
        name: _genericName.isEmpty ? _selected!.label : _genericName,
        type: _selected!.type == _DeviceType.camera ? RobotType.mobile : RobotType.mobile,
        status: _testPassed == true ? RobotStatus.connected : RobotStatus.disconnected,
        ipAddress: 'localhost',
        capabilities: [_selected!.type.name],
        telemetry: {'port': _genericPort},
      );
    }

    widget.onDeviceAdded?.call(newDevice);
    Navigator.of(context).pop(newDevice);
  }

  // ── build ────────────────────────────────────────────────────────────────────

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: NeuroLinuxTheme.backgroundDark,
      appBar: AppBar(
        backgroundColor: NeuroLinuxTheme.surfaceDark,
        title: const Text('Add Device'),
        leading: IconButton(
          icon: const Icon(Icons.close),
          onPressed: () => Navigator.of(context).pop(),
        ),
      ),
      body: Column(
        children: [
          _StepIndicator(currentStep: _step),
          Expanded(
            child: AnimatedSwitcher(
              duration: const Duration(milliseconds: 250),
              child: _buildStepContent(),
            ),
          ),
          _buildFooter(),
        ],
      ),
    );
  }

  Widget _buildStepContent() {
    switch (_step) {
      case 0:
        return _buildSelectType();
      case 1:
        return _buildConfigure();
      case 2:
        return _buildTest();
      default:
        return const SizedBox.shrink();
    }
  }

  // ── Step 0: Select device type ───────────────────────────────────────────────

  Widget _buildSelectType() {
    return Padding(
      key: const ValueKey('step0'),
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'What type of device?',
            style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                  color: NeuroLinuxTheme.textPrimary,
                  fontWeight: FontWeight.bold,
                ),
          ),
          const SizedBox(height: 8),
          Text(
            'Select the device you want to connect to NeuroLinux.',
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  color: NeuroLinuxTheme.textSecondary,
                ),
          ),
          const SizedBox(height: 24),
          Expanded(
            child: GridView.count(
              crossAxisCount: 2,
              childAspectRatio: 1.6,
              crossAxisSpacing: 12,
              mainAxisSpacing: 12,
              children: _deviceDefs
                  .map((def) => _DeviceTypeCard(
                        def: def,
                        isSelected: _selected?.type == def.type,
                        onTap: () => setState(() => _selected = def),
                      ).animate().fadeIn().scale(begin: const Offset(0.95, 0.95)))
                  .toList(),
            ),
          ),
        ],
      ),
    );
  }

  // ── Step 1: Configure ────────────────────────────────────────────────────────

  Widget _buildConfigure() {
    return SingleChildScrollView(
      key: const ValueKey('step1'),
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Configure ${_selected?.label}',
            style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                  color: NeuroLinuxTheme.textPrimary,
                  fontWeight: FontWeight.bold,
                ),
          ),
          const SizedBox(height: 24),
          if (_selected?.type == _DeviceType.xArm) ..._buildXArmConfig(),
          if (_selected?.type != _DeviceType.xArm) ..._buildGenericConfig(),
        ],
      ),
    );
  }

  List<Widget> _buildXArmConfig() => [
        _FieldLabel('Device Name'),
        _StyledField(
          initial: _xArmName,
          hint: 'Hiwonder xArm 1.6',
          onChanged: (v) => setState(() => _xArmName = v),
        ),
        const SizedBox(height: 16),
        _FieldLabel('Serial Port'),
        _StyledField(
          initial: _xArmPort,
          hint: '/dev/ttyUSB0',
          onChanged: (v) => setState(() => _xArmPort = v),
        ),
        const SizedBox(height: 16),
        _FieldLabel('Model'),
        Row(
          children: ['1.6', '1s'].map((m) {
            final selected = _xArmModel == m;
            return Padding(
              padding: const EdgeInsets.only(right: 12),
              child: ChoiceChip(
                label: Text('xArm $m'),
                selected: selected,
                onSelected: (_) => setState(() => _xArmModel = m),
                selectedColor: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
                labelStyle: TextStyle(
                  color: selected
                      ? NeuroLinuxTheme.primaryColor
                      : NeuroLinuxTheme.textSecondary,
                ),
              ),
            );
          }).toList(),
        ),
        const SizedBox(height: 8),
        Text(
          'Baud rate: ${_xArmModel == '1.6' ? '115200' : '9600'}',
          style: TextStyle(color: NeuroLinuxTheme.textMuted, fontSize: 12),
        ),
      ];

  List<Widget> _buildGenericConfig() => [
        _FieldLabel('Device Name'),
        _StyledField(
          initial: _genericName,
          hint: _selected?.label ?? 'My Device',
          onChanged: (v) => setState(() => _genericName = v),
        ),
        const SizedBox(height: 16),
        _FieldLabel('Port / Address'),
        _StyledField(
          initial: _genericPort,
          hint: '/dev/ttyUSB0 or 192.168.1.x',
          onChanged: (v) => setState(() => _genericPort = v),
        ),
      ];

  // ── Step 2: Test ─────────────────────────────────────────────────────────────

  Widget _buildTest() {
    return Padding(
      key: const ValueKey('step2'),
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Test Connection',
            style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                  color: NeuroLinuxTheme.textPrimary,
                  fontWeight: FontWeight.bold,
                ),
          ),
          const SizedBox(height: 8),
          Text(
            'NeuroLinux will try to detect the device. Make sure it is connected.',
            style: TextStyle(color: NeuroLinuxTheme.textSecondary),
          ),
          const SizedBox(height: 32),
          Center(
            child: Column(
              children: [
                if (_testing)
                  CircularProgressIndicator(color: NeuroLinuxTheme.primaryColor)
                else if (_testPassed == null)
                  Icon(Icons.device_hub, size: 64, color: NeuroLinuxTheme.textMuted)
                else if (_testPassed == true)
                  Icon(Icons.check_circle, size: 64, color: NeuroLinuxTheme.accentColor)
                      .animate()
                      .scale()
                else
                  Icon(Icons.error_outline, size: 64, color: NeuroLinuxTheme.errorColor)
                      .animate()
                      .shake(),
                const SizedBox(height: 16),
                Text(
                  _testMessage.isEmpty ? 'Press Test to detect device' : _testMessage,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: _testPassed == true
                        ? NeuroLinuxTheme.accentColor
                        : _testPassed == false
                            ? NeuroLinuxTheme.errorColor
                            : NeuroLinuxTheme.textSecondary,
                  ),
                ),
                const SizedBox(height: 32),
                ElevatedButton.icon(
                  onPressed: _testing ? null : _testConnection,
                  icon: const Icon(Icons.sensors),
                  label: const Text('Test Connection'),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: NeuroLinuxTheme.primaryColor,
                    foregroundColor: Colors.black,
                    padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 14),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  // ── Footer navigation ────────────────────────────────────────────────────────

  Widget _buildFooter() {
    final canNext = _step == 0 ? _selected != null : true;
    final isLast = _step == 2;

    return Container(
      padding: const EdgeInsets.fromLTRB(24, 12, 24, 24),
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.surfaceDark,
        border: Border(
          top: BorderSide(color: NeuroLinuxTheme.primaryColor.withOpacity(0.15)),
        ),
      ),
      child: Row(
        children: [
          if (_step > 0)
            OutlinedButton(
              onPressed: _prevStep,
              style: OutlinedButton.styleFrom(
                foregroundColor: NeuroLinuxTheme.textSecondary,
                side: BorderSide(color: NeuroLinuxTheme.textMuted),
              ),
              child: const Text('Back'),
            ),
          const Spacer(),
          if (!isLast)
            ElevatedButton(
              onPressed: canNext ? _nextStep : null,
              style: ElevatedButton.styleFrom(
                backgroundColor: NeuroLinuxTheme.primaryColor,
                foregroundColor: Colors.black,
              ),
              child: const Text('Next'),
            ),
          if (isLast)
            ElevatedButton.icon(
              onPressed: _finish,
              icon: const Icon(Icons.add),
              label: const Text('Add Device'),
              style: ElevatedButton.styleFrom(
                backgroundColor: NeuroLinuxTheme.accentColor,
                foregroundColor: Colors.black,
              ),
            ),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Helper widgets
// ─────────────────────────────────────────────────────────────────────────────

class _StepIndicator extends StatelessWidget {
  final int currentStep;
  const _StepIndicator({required this.currentStep});

  static const _labels = ['Select Type', 'Configure', 'Test'];

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 24),
      color: NeuroLinuxTheme.surfaceDark,
      child: Row(
        children: List.generate(_labels.length, (i) {
          final active = i == currentStep;
          final done = i < currentStep;
          return Expanded(
            child: Row(
              children: [
                CircleAvatar(
                  radius: 14,
                  backgroundColor: done
                      ? NeuroLinuxTheme.accentColor
                      : active
                          ? NeuroLinuxTheme.primaryColor
                          : NeuroLinuxTheme.surfaceDark,
                  child: done
                      ? const Icon(Icons.check, size: 14, color: Colors.black)
                      : Text(
                          '${i + 1}',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.bold,
                            color: active ? Colors.black : NeuroLinuxTheme.textMuted,
                          ),
                        ),
                ),
                const SizedBox(width: 8),
                Text(
                  _labels[i],
                  style: TextStyle(
                    color: active
                        ? NeuroLinuxTheme.primaryColor
                        : done
                            ? NeuroLinuxTheme.accentColor
                            : NeuroLinuxTheme.textMuted,
                    fontSize: 12,
                    fontWeight: active ? FontWeight.bold : FontWeight.normal,
                  ),
                ),
                if (i < _labels.length - 1) ...[
                  const SizedBox(width: 8),
                  Expanded(
                    child: Container(
                      height: 1,
                      color: done
                          ? NeuroLinuxTheme.accentColor
                          : NeuroLinuxTheme.textMuted.withOpacity(0.3),
                    ),
                  ),
                  const SizedBox(width: 8),
                ],
              ],
            ),
          );
        }),
      ),
    );
  }
}

class _DeviceTypeCard extends StatelessWidget {
  final _DeviceDef def;
  final bool isSelected;
  final VoidCallback onTap;

  const _DeviceTypeCard({
    required this.def,
    required this.isSelected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: isSelected
              ? NeuroLinuxTheme.primaryColor.withOpacity(0.12)
              : NeuroLinuxTheme.cardDark,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: isSelected
                ? NeuroLinuxTheme.primaryColor
                : NeuroLinuxTheme.primaryColor.withOpacity(0.15),
            width: isSelected ? 2 : 1,
          ),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              def.icon,
              color: isSelected
                  ? NeuroLinuxTheme.primaryColor
                  : NeuroLinuxTheme.textSecondary,
              size: 28,
            ),
            const SizedBox(height: 8),
            Text(
              def.label,
              style: TextStyle(
                color: isSelected
                    ? NeuroLinuxTheme.primaryColor
                    : NeuroLinuxTheme.textPrimary,
                fontWeight: FontWeight.bold,
                fontSize: 13,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              def.description,
              style: TextStyle(
                color: NeuroLinuxTheme.textMuted,
                fontSize: 11,
              ),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
          ],
        ),
      ),
    );
  }
}

class _FieldLabel extends StatelessWidget {
  final String text;
  const _FieldLabel(this.text);

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Text(
        text,
        style: const TextStyle(
          color: NeuroLinuxTheme.textSecondary,
          fontSize: 13,
          fontWeight: FontWeight.w500,
        ),
      ),
    );
  }
}

class _StyledField extends StatefulWidget {
  final String initial;
  final String hint;
  final ValueChanged<String> onChanged;

  const _StyledField({
    required this.initial,
    required this.hint,
    required this.onChanged,
  });

  @override
  State<_StyledField> createState() => _StyledFieldState();
}

class _StyledFieldState extends State<_StyledField> {
  late final TextEditingController _ctrl;

  @override
  void initState() {
    super.initState();
    _ctrl = TextEditingController(text: widget.initial);
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: _ctrl,
      onChanged: widget.onChanged,
      style: const TextStyle(color: NeuroLinuxTheme.textPrimary),
      decoration: InputDecoration(
        hintText: widget.hint,
        hintStyle: const TextStyle(color: NeuroLinuxTheme.textMuted),
        filled: true,
        fillColor: NeuroLinuxTheme.surfaceDark,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(8),
          borderSide:
              BorderSide(color: NeuroLinuxTheme.primaryColor.withOpacity(0.2)),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(8),
          borderSide:
              BorderSide(color: NeuroLinuxTheme.primaryColor.withOpacity(0.2)),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(8),
          borderSide: const BorderSide(color: NeuroLinuxTheme.primaryColor),
        ),
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      ),
    );
  }
}
