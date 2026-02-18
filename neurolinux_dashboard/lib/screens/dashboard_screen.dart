import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../theme/neurolinux_theme.dart';
import '../models/robot_model.dart';
import '../models/genui_layout.dart';
import '../services/nis_protocol_service.dart';
import '../widgets/widgets.dart';
import '../genui/genui_renderer.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  late RobotModel _robot;
  late NISProtocolService _nisService;
  GenUILayout? _layout;
  bool _isLoading = true;
  final List<ChatMessage> _chatMessages = [];

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final args = ModalRoute.of(context)?.settings.arguments;
    if (args is RobotModel) {
      _robot = args;
    } else {
      _robot = RobotModel.demoRobots.first;
    }
    _initializeService();
  }

  Future<void> _initializeService() async {
    _nisService = NISProtocolService();
    
    // Try to connect and get layout
    try {
      await _nisService.connect(_robot.id);
      _layout = await _nisService.getLayout(
        robotType: _robot.type.name,
        robotId: _robot.id,
        capabilities: _robot.capabilities,
      );
    } catch (e) {
      // Use default layout if connection fails
      _layout = await _nisService.getLayout(
        robotType: _robot.type.name,
        robotId: _robot.id,
        capabilities: _robot.capabilities,
      );
    }

    setState(() => _isLoading = false);
  }

  @override
  void dispose() {
    _nisService.dispose();
    super.dispose();
  }

  void _handleJoystickMove(double x, double y) {
    _nisService.sendCommand(_robot.id, 'move', {'x': x, 'y': y});
  }

  void _handleChatMessage(String message) {
    setState(() {
      _chatMessages.add(ChatMessage(
        content: message,
        isUser: true,
        timestamp: DateTime.now(),
      ));
    });

    // Route cosmos/pick/place commands to NIS Protocol Cosmos plan
    final lower = message.toLowerCase();
    final isCosmosCommand = _robot.capabilities.contains('cosmos_cookoff') &&
        (lower.contains('pick') ||
            lower.contains('place') ||
            lower.contains('grab') ||
            lower.contains('move arm') ||
            lower.contains('stack') ||
            lower.contains('sort'));

    if (isCosmosCommand) {
      _nisService.cosmosRobotPlan(message).then((result) {
        if (mounted) {
          final actions = result['action_recommendations'] as List? ?? [];
          final plan = actions.isNotEmpty
              ? actions.map((a) => '• $a').join('\n')
              : 'No plan generated.';
          setState(() {
            _chatMessages.add(ChatMessage(
              content: '**Cosmos Plan:**\n$plan',
              isUser: false,
              timestamp: DateTime.now(),
              action: 'cosmos.plan',
            ));
          });
        }
      });
      return;
    }

    // For other commands try NIS Protocol chat, then local fallback
    _nisService.chat(message).then((nisResponse) {
      if (!mounted) return;
      final isOffline = nisResponse.startsWith('NIS Protocol offline');
      final fallbackResult = _processCommand(message);
      setState(() {
        _chatMessages.add(ChatMessage(
          content: isOffline ? fallbackResult['message'] as String : nisResponse,
          isUser: false,
          timestamp: DateTime.now(),
          action: isOffline ? fallbackResult['action'] as String? : null,
        ));
      });
    });
  }

  Map<String, dynamic> _processCommand(String command) {
    final lower = command.toLowerCase();
    
    if (lower.contains('move') || lower.contains('forward') || lower.contains('go')) {
      return {
        'message': 'Executing movement command. Use the joystick for precise control.',
        'action': 'robot.move',
      };
    } else if (lower.contains('stop') || lower.contains('halt')) {
      return {
        'message': '⚠️ Emergency stop activated. Robot is now stationary.',
        'action': 'robot.emergency_stop',
      };
    } else if (lower.contains('status') || lower.contains('battery')) {
      return {
        'message': '**Robot Status:**\n- Battery: ${_robot.batteryLevel.toInt()}%\n- Status: ${_robot.status.name}\n- Type: ${_robot.typeLabel}',
        'action': null,
      };
    } else if (lower.contains('photo') || lower.contains('picture') || lower.contains('snapshot')) {
      return {
        'message': '📸 Snapshot captured and saved to device.',
        'action': 'camera.snapshot',
      };
    } else if (lower.contains('arm') && _robot.type == RobotType.arm) {
      return {
        'message': 'Arm control activated. Use the arm controller widget for manipulation.',
        'action': 'arm.activate',
      };
    } else if (lower.contains('takeoff') && _robot.type == RobotType.drone) {
      return {
        'message': '🚁 Initiating takeoff sequence...',
        'action': 'drone.takeoff',
      };
    } else if (lower.contains('land') && _robot.type == RobotType.drone) {
      return {
        'message': '🛬 Landing sequence initiated.',
        'action': 'drone.land',
      };
    }
    
    return {
      'message': 'Command received: "$command"\n\nI can help you with:\n- Movement commands (move, forward, stop)\n- Status checks (status, battery)\n- Camera controls (photo, snapshot)\n- Robot-specific commands',
      'action': null,
    };
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: _buildAppBar(),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _buildDashboard(),
    );
  }

  PreferredSizeWidget _buildAppBar() {
    return AppBar(
      backgroundColor: NeuroLinuxTheme.backgroundDark,
      leading: IconButton(
        icon: const Icon(Icons.arrow_back),
        onPressed: () => Navigator.pop(context),
      ),
      title: Row(
        children: [
          Container(
            width: 10,
            height: 10,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: _robot.statusColor,
              boxShadow: [
                BoxShadow(
                  color: _robot.statusColor.withOpacity(0.5),
                  blurRadius: 6,
                ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          Text(_robot.name),
        ],
      ),
      actions: [
        if (_robot.type == RobotType.arm)
          IconButton(
            icon: const Icon(Icons.psychology),
            tooltip: 'Cosmos Cookoff',
            onPressed: () => Navigator.pushNamed(context, '/cosmos-demo'),
            color: NeuroLinuxTheme.primaryColor,
          ),
        IconButton(
          icon: const Icon(Icons.settings),
          onPressed: () {
            // Show settings
          },
        ),
        IconButton(
          icon: Icon(
            _robot.isArmed ? Icons.lock_open : Icons.lock,
            color: _robot.isArmed 
                ? NeuroLinuxTheme.warningColor 
                : NeuroLinuxTheme.textMuted,
          ),
          onPressed: () {
            // Toggle arm state
          },
        ),
        const SizedBox(width: 8),
      ],
    );
  }

  Widget _buildDashboard() {
    // Use GenUI renderer if layout is available
    if (_layout != null) {
      return GenUIRenderer(
        layout: _layout!,
        robot: _robot,
        onJoystickMove: _handleJoystickMove,
        onChatMessage: _handleChatMessage,
        chatMessages: _chatMessages,
      );
    }

    // Fallback to default layout
    return _buildDefaultLayout();
  }

  Widget _buildDefaultLayout() {
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        children: [
          // Status bar
          NISStatusIndicator(robot: _robot)
              .animate()
              .fadeIn()
              .slideY(begin: -0.1),
          const SizedBox(height: 16),
          // Main content
          Expanded(
            child: Row(
              children: [
                // Left panel - Camera and controls
                Expanded(
                  flex: 2,
                  child: Column(
                    children: [
                      Expanded(
                        flex: 2,
                        child: NISCameraFeed(
                          label: '${_robot.name} Camera',
                        ).animate().fadeIn(delay: 100.ms),
                      ),
                      const SizedBox(height: 16),
                      Expanded(
                        child: Row(
                          children: [
                            Expanded(
                              child: NISJoystick(
                                onMove: _handleJoystickMove,
                                label: 'Movement',
                              ).animate().fadeIn(delay: 200.ms),
                            ),
                            const SizedBox(width: 16),
                            NISBatteryGauge(
                              level: _robot.batteryLevel,
                              label: 'Battery',
                            ).animate().fadeIn(delay: 300.ms),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 16),
                // Right panel - Chat
                Expanded(
                  child: NISChatInterface(
                    messages: _chatMessages,
                    onMessage: _handleChatMessage,
                  ).animate().fadeIn(delay: 400.ms),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
