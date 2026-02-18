import 'dart:convert';
import 'package:http/http.dart' as http;

/// Cosmos Full Stack Service
///
/// Connects to Cosmos agent (port 8009) and NIS Protocol (port 8000).
/// Supports Reason 2, Predict 2.5, Transfer 2.5 on H100.
class CosmosService {
  static const String defaultCosmosHost = 'localhost';
  static const int defaultCosmosPort = 8009;
  static const String defaultNisHost = 'localhost';
  static const int defaultNisPort = 8000;

  final String cosmosHost;
  final int cosmosPort;
  final String nisHost;
  final int nisPort;

  CosmosService({
    this.cosmosHost = defaultCosmosHost,
    this.cosmosPort = defaultCosmosPort,
    this.nisHost = defaultNisHost,
    this.nisPort = defaultNisPort,
  });

  String get cosmosBaseUrl => 'http://$cosmosHost:$cosmosPort';
  String get nisBaseUrl => 'http://$nisHost:$nisPort';

  /// Cosmos agent health
  Future<Map<String, dynamic>> getCosmosHealth() async {
    try {
      final r = await http.get(Uri.parse('$cosmosBaseUrl/health')).timeout(
        const Duration(seconds: 5),
      );
      if (r.statusCode == 200) {
        return jsonDecode(r.body) as Map<String, dynamic>;
      }
      return {'status': 'error', 'code': r.statusCode};
    } catch (e) {
      return {'status': 'error', 'message': e.toString()};
    }
  }

  /// Full stack status (Reason, Predict, Transfer)
  Future<Map<String, dynamic>> getCosmosStatus() async {
    try {
      final r = await http.get(Uri.parse('$cosmosBaseUrl/status')).timeout(
        const Duration(seconds: 5),
      );
      if (r.statusCode == 200) {
        return jsonDecode(r.body) as Map<String, dynamic>;
      }
      return {'mode': 'unknown', 'cosmos_stack': {}};
    } catch (e) {
      return {'mode': 'offline', 'cosmos_stack': {}, 'error': e.toString()};
    }
  }

  /// Cosmos Reason 2 - vision-language reasoning
  Future<Map<String, dynamic>> reason({
    required String query,
    Map<String, dynamic>? robotState,
    String? imageBase64,
  }) async {
    try {
      final body = <String, dynamic>{
        'query': query,
        'robot_state': robotState ?? {},
      };
      if (imageBase64 != null) body['image_base64'] = imageBase64;

      final r = await http
          .post(
            Uri.parse('$cosmosBaseUrl/reason'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(body),
          )
          .timeout(const Duration(seconds: 30));

      if (r.statusCode == 200) {
        return jsonDecode(r.body) as Map<String, dynamic>;
      }
      return {
        'error': r.body,
        'status_code': r.statusCode,
      };
    } catch (e) {
      return {'error': e.toString()};
    }
  }

  /// NIS Protocol /cookoff/robot-plan (alternative path)
  Future<Map<String, dynamic>> robotPlan({
    required String query,
    Map<String, dynamic>? robotState,
    String? imageBase64,
  }) async {
    try {
      final body = <String, dynamic>{
        'query': query,
        'robot_state': robotState ?? {},
      };
      if (imageBase64 != null) body['image_base64'] = imageBase64;

      final r = await http
          .post(
            Uri.parse('$nisBaseUrl/cookoff/robot-plan'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(body),
          )
          .timeout(const Duration(seconds: 30));

      if (r.statusCode == 200) {
        return jsonDecode(r.body) as Map<String, dynamic>;
      }
      return {
        'error': r.body,
        'status_code': r.statusCode,
      };
    } catch (e) {
      return {'error': e.toString()};
    }
  }

  /// Run full pipeline: try Cosmos agent first, fallback to NIS cookoff
  Future<CosmosReasonResult> runReasoning({
    required String query,
    Map<String, dynamic>? robotState,
  }) async {
    // 1) Try Cosmos agent (8009)
    final cosmosResult = await reason(query: query, robotState: robotState);
    if (cosmosResult.containsKey('reasoning_chain') &&
        !cosmosResult.containsKey('error')) {
      return CosmosReasonResult(
        reasoningChain: cosmosResult['reasoning_chain'] as String? ?? '',
        actionPlan: List<String>.from(
          cosmosResult['action_plan'] ?? [],
        ),
        spatialUnderstanding:
            cosmosResult['spatial_understanding'] as Map<String, dynamic>? ?? {},
        confidence: (cosmosResult['confidence'] as num?)?.toDouble() ?? 0.0,
        physicsValidation:
            cosmosResult['physics_validation'] as Map<String, dynamic>? ?? {},
        mode: cosmosResult['mode'] as String? ?? 'unknown',
        latencyMs: (cosmosResult['latency_ms'] as num?)?.toDouble(),
      );
    }

    // 2) Fallback to NIS Protocol /cookoff/robot-plan
    final cookoffResult =
        await robotPlan(query: query, robotState: robotState);
    final cosmosReasoning =
        cookoffResult['cosmos_reasoning'] as Map<String, dynamic>? ?? {};
    final actions = cookoffResult['action_recommendations'];
    if (cosmosReasoning.isNotEmpty || actions != null) {
      return CosmosReasonResult(
        reasoningChain:
            cosmosReasoning['reasoning_chain'] as String? ?? '',
        actionPlan: List<String>.from(actions ?? []),
        spatialUnderstanding: cosmosReasoning['spatial_understanding']
                as Map<String, dynamic>? ??
            {},
        confidence:
            (cookoffResult['combined_confidence'] as num?)?.toDouble() ?? 0.0,
        physicsValidation: cookoffResult['nis_physics_validation']
                as Map<String, dynamic>? ??
            {},
        mode: 'nis',
      );
    }

    return CosmosReasonResult(
      reasoningChain: 'Unable to connect to Cosmos agent or NIS Protocol.',
      actionPlan: [],
      spatialUnderstanding: {},
      confidence: 0.0,
      physicsValidation: {},
      mode: 'error',
      error: cosmosResult['error'] ?? cookoffResult['error'],
    );
  }
}

class CosmosReasonResult {
  final String reasoningChain;
  final List<String> actionPlan;
  final Map<String, dynamic> spatialUnderstanding;
  final double confidence;
  final Map<String, dynamic> physicsValidation;
  final String mode;
  final double? latencyMs;
  final String? error;

  CosmosReasonResult({
    required this.reasoningChain,
    required this.actionPlan,
    required this.spatialUnderstanding,
    required this.confidence,
    required this.physicsValidation,
    required this.mode,
    this.latencyMs,
    this.error,
  });

  bool get isSuccess => error == null && reasoningChain.isNotEmpty;
}
