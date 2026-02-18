import 'dart:async';
import 'dart:convert';
import 'package:web_socket_channel/web_socket_channel.dart';
import 'package:http/http.dart' as http;

import '../models/robot_model.dart';
import '../models/genui_layout.dart';

class NISProtocolService {
  static const String defaultHost = 'localhost';
  static const int defaultPort = 8000;
  
  final String host;
  final int port;
  
  WebSocketChannel? _wsChannel;
  final StreamController<Map<String, dynamic>> _telemetryController = 
      StreamController<Map<String, dynamic>>.broadcast();
  final StreamController<GenUILayout> _layoutController = 
      StreamController<GenUILayout>.broadcast();
  
  bool _isConnected = false;
  
  NISProtocolService({
    this.host = defaultHost,
    this.port = defaultPort,
  });
  
  String get baseUrl => 'http://$host:$port';
  String get wsUrl => 'ws://$host:$port';
  
  bool get isConnected => _isConnected;
  
  Stream<Map<String, dynamic>> get telemetryStream => _telemetryController.stream;
  Stream<GenUILayout> get layoutStream => _layoutController.stream;

  Future<void> connect(String robotId) async {
    try {
      _wsChannel = WebSocketChannel.connect(
        Uri.parse('$wsUrl/genui/ws/$robotId'),
      );
      
      _wsChannel!.stream.listen(
        (message) {
          final data = jsonDecode(message as String) as Map<String, dynamic>;
          _handleWebSocketMessage(data);
        },
        onError: (error) {
          _isConnected = false;
          print('WebSocket error: $error');
        },
        onDone: () {
          _isConnected = false;
          print('WebSocket closed');
        },
      );
      
      _isConnected = true;
    } catch (e) {
      _isConnected = false;
      print('Failed to connect: $e');
    }
  }
  
  void _handleWebSocketMessage(Map<String, dynamic> data) {
    final type = data['type'] as String?;
    
    switch (type) {
      case 'telemetry':
        _telemetryController.add(data['data'] as Map<String, dynamic>);
        break;
      case 'layout':
        final layout = GenUILayout.fromJson(data['layout'] as Map<String, dynamic>);
        _layoutController.add(layout);
        break;
      case 'recommendations':
        // Handle UI recommendations
        break;
      case 'intent':
        // Handle intent analysis results
        break;
    }
  }

  Future<GenUILayout> getLayout({
    required String robotType,
    required String robotId,
    String? context,
    List<String>? capabilities,
    String? userCommand,
  }) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/genui/layout'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'robot_type': robotType,
          'robot_id': robotId,
          'context': context,
          'capabilities': capabilities,
          'user_command': userCommand,
        }),
      );
      
      if (response.statusCode == 200) {
        return GenUILayout.fromJson(jsonDecode(response.body) as Map<String, dynamic>);
      } else {
        throw Exception('Failed to get layout: ${response.statusCode}');
      }
    } catch (e) {
      // Return a default layout if API is unavailable
      return _getDefaultLayout(robotType, context ?? 'default');
    }
  }

  Future<Map<String, dynamic>> analyzeCommand(String command) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/genui/analyze-command'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'command': command}),
      );
      
      if (response.statusCode == 200) {
        return jsonDecode(response.body) as Map<String, dynamic>;
      }
    } catch (e) {
      print('Failed to analyze command: $e');
    }
    
    return {'intent': 'unknown', 'parameters': {}};
  }

  void sendCommand(String robotId, String command, Map<String, dynamic> params) {
    if (_wsChannel != null && _isConnected) {
      _wsChannel!.sink.add(jsonEncode({
        'type': 'command',
        'robotId': robotId,
        'command': command,
        'params': params,
      }));
    }
  }

  void requestLayout(String robotType, String context, List<String> capabilities) {
    if (_wsChannel != null && _isConnected) {
      _wsChannel!.sink.add(jsonEncode({
        'type': 'request_layout',
        'robotType': robotType,
        'context': context,
        'capabilities': capabilities,
      }));
    }
  }

  void updateContext(String robotType, Map<String, dynamic> state, String? command) {
    if (_wsChannel != null && _isConnected) {
      _wsChannel!.sink.add(jsonEncode({
        'type': 'context_update',
        'robotType': robotType,
        'state': state,
        'command': command,
      }));
    }
  }

  void disconnect() {
    _wsChannel?.sink.close();
    _isConnected = false;
  }

  void dispose() {
    disconnect();
    _telemetryController.close();
    _layoutController.close();
  }

  GenUILayout _getDefaultLayout(String robotType, String context) {
    // Default layouts when API is unavailable
    switch (robotType) {
      case 'drone':
        return _getDroneLayout();
      case 'arm':
        return _getArmLayout();
      case 'quadruped':
        return _getQuadrupedLayout();
      case 'mobile':
        return _getMobileLayout();
      default:
        return _getGenericLayout();
    }
  }

  GenUILayout _getDroneLayout() {
    return const GenUILayout(
      id: 'drone_default',
      name: 'Drone Dashboard',
      robotType: 'drone',
      context: 'navigation',
      components: [
        GenUIComponent(
          id: 'camera',
          widgetType: 'camera_feed',
          label: 'Front Camera',
          position: {'x': 0, 'y': 0},
          size: {'width': 8, 'height': 5},
        ),
        GenUIComponent(
          id: 'joystick',
          widgetType: 'joystick',
          label: 'Flight Control',
          position: {'x': 8, 'y': 0},
          size: {'width': 4, 'height': 4},
        ),
        GenUIComponent(
          id: 'altitude',
          widgetType: 'slider',
          label: 'Altitude',
          position: {'x': 8, 'y': 4},
          size: {'width': 4, 'height': 1},
        ),
        GenUIComponent(
          id: 'battery',
          widgetType: 'battery_gauge',
          label: 'Battery',
          position: {'x': 0, 'y': 5},
          size: {'width': 2, 'height': 2},
        ),
        GenUIComponent(
          id: 'map',
          widgetType: 'map_view',
          label: 'Position',
          position: {'x': 2, 'y': 5},
          size: {'width': 4, 'height': 3},
        ),
      ],
    );
  }

  GenUILayout _getArmLayout() {
    return const GenUILayout(
      id: 'arm_default',
      name: 'Robot Arm Dashboard',
      robotType: 'arm',
      context: 'manipulation',
      components: [
        GenUIComponent(
          id: 'camera',
          widgetType: 'camera_feed',
          label: 'Wrist Camera',
          position: {'x': 0, 'y': 0},
          size: {'width': 6, 'height': 4},
        ),
        GenUIComponent(
          id: 'joints',
          widgetType: 'joint_visualizer',
          label: 'Joint Positions',
          position: {'x': 6, 'y': 0},
          size: {'width': 3, 'height': 3},
        ),
        GenUIComponent(
          id: 'arm_control',
          widgetType: 'arm_controller',
          label: 'Arm Control',
          position: {'x': 9, 'y': 0},
          size: {'width': 3, 'height': 5},
        ),
        GenUIComponent(
          id: 'gripper',
          widgetType: 'slider',
          label: 'Gripper',
          position: {'x': 6, 'y': 3},
          size: {'width': 3, 'height': 1},
        ),
      ],
    );
  }

  GenUILayout _getQuadrupedLayout() {
    return const GenUILayout(
      id: 'quadruped_default',
      name: 'Quadruped Dashboard',
      robotType: 'quadruped',
      context: 'navigation',
      components: [
        GenUIComponent(
          id: 'camera',
          widgetType: 'camera_feed',
          label: 'Front Camera',
          position: {'x': 0, 'y': 0},
          size: {'width': 6, 'height': 4},
        ),
        GenUIComponent(
          id: 'gait',
          widgetType: 'quadruped_gait',
          label: 'Gait Control',
          position: {'x': 6, 'y': 0},
          size: {'width': 3, 'height': 4},
        ),
        GenUIComponent(
          id: 'joystick',
          widgetType: 'joystick',
          label: 'Movement',
          position: {'x': 9, 'y': 0},
          size: {'width': 3, 'height': 3},
        ),
        GenUIComponent(
          id: 'battery',
          widgetType: 'battery_gauge',
          label: 'Battery',
          position: {'x': 0, 'y': 4},
          size: {'width': 2, 'height': 2},
        ),
      ],
    );
  }

  GenUILayout _getMobileLayout() {
    return const GenUILayout(
      id: 'mobile_default',
      name: 'Mobile Robot Dashboard',
      robotType: 'mobile',
      context: 'navigation',
      components: [
        GenUIComponent(
          id: 'camera',
          widgetType: 'camera_feed',
          label: 'Main Camera',
          position: {'x': 0, 'y': 0},
          size: {'width': 6, 'height': 4},
        ),
        GenUIComponent(
          id: 'map',
          widgetType: 'mobile_nav',
          label: 'Navigation',
          position: {'x': 6, 'y': 0},
          size: {'width': 6, 'height': 4},
        ),
        GenUIComponent(
          id: 'joystick',
          widgetType: 'joystick',
          label: 'Drive',
          position: {'x': 0, 'y': 4},
          size: {'width': 3, 'height': 3},
        ),
        GenUIComponent(
          id: 'battery',
          widgetType: 'battery_gauge',
          label: 'Battery',
          position: {'x': 3, 'y': 4},
          size: {'width': 2, 'height': 2},
        ),
      ],
    );
  }

  GenUILayout _getGenericLayout() {
    return const GenUILayout(
      id: 'generic_default',
      name: 'Robot Dashboard',
      robotType: 'generic',
      context: 'monitoring',
      components: [
        GenUIComponent(
          id: 'status',
          widgetType: 'status_indicator',
          label: 'Robot Status',
          position: {'x': 0, 'y': 0},
          size: {'width': 12, 'height': 1},
        ),
        GenUIComponent(
          id: 'chat',
          widgetType: 'chat_interface',
          label: 'NIS Chat',
          position: {'x': 0, 'y': 1},
          size: {'width': 12, 'height': 7},
        ),
      ],
    );
  }

  // ──────────────────────────────────────────────────────────────────────────
  //  OpenClaw Bridge Methods
  // ──────────────────────────────────────────────────────────────────────────

  /// Invoke any NIS Protocol tool via the OpenClaw bridge.
  Future<Map<String, dynamic>> callOpenClawTool(
    String tool,
    Map<String, dynamic> args,
  ) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/openclaw/invoke'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'tool': tool, 'args': args}),
      );
      if (response.statusCode == 200) {
        return jsonDecode(response.body) as Map<String, dynamic>;
      }
      return {'status': 'error', 'detail': 'HTTP ${response.statusCode}'};
    } catch (e) {
      return {'status': 'error', 'detail': e.toString()};
    }
  }

  /// Get a Cosmos robot action plan for a natural language query.
  Future<Map<String, dynamic>> cosmosRobotPlan(
    String query, {
    Map<String, dynamic>? robotState,
    String? imageBase64,
  }) async {
    try {
      final body = <String, dynamic>{
        'query': query,
        if (robotState != null) 'robot_state': robotState,
        if (imageBase64 != null) 'image_base64': imageBase64,
      };
      final response = await http.post(
        Uri.parse('$baseUrl/cookoff/robot-plan'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode(body),
      );
      if (response.statusCode == 200) {
        return jsonDecode(response.body) as Map<String, dynamic>;
      }
      return {'error': 'HTTP ${response.statusCode}'};
    } catch (e) {
      return {'error': e.toString()};
    }
  }

  /// Send a chat message to NIS Protocol LLM.
  Future<String> chat(String message, {String userId = 'flutter'}) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/chat/simple'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'message': message, 'user_id': userId}),
      );
      if (response.statusCode == 200) {
        final data = jsonDecode(response.body) as Map<String, dynamic>;
        return data['response'] as String? ??
            data['message'] as String? ??
            'No response';
      }
      return 'Error ${response.statusCode}';
    } catch (e) {
      return 'NIS Protocol offline: $e';
    }
  }

  /// Get OpenClaw bridge status (which capabilities are live).
  Future<Map<String, dynamic>> getOpenClawStatus() async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/openclaw/status'));
      if (response.statusCode == 200) {
        return jsonDecode(response.body) as Map<String, dynamic>;
      }
      return {'status': 'error'};
    } catch (e) {
      return {'status': 'offline', 'error': e.toString()};
    }
  }

  /// List available OpenClaw-compatible skills.
  Future<List<Map<String, dynamic>>> getSkills() async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/v4/skills'));
      if (response.statusCode == 200) {
        final data = jsonDecode(response.body) as Map<String, dynamic>;
        return List<Map<String, dynamic>>.from(data['skills'] ?? []);
      }
      return [];
    } catch (e) {
      return [];
    }
  }
}
