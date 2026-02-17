import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/robot_model.dart';
import '../models/genui_layout.dart';
import '../services/nis_protocol_service.dart';

final nisServiceProvider = Provider<NISProtocolService>((ref) {
  return NISProtocolService();
});

final selectedRobotProvider = StateProvider<RobotModel?>((ref) => null);

final robotsProvider = StateNotifierProvider<RobotsNotifier, List<RobotModel>>((ref) {
  return RobotsNotifier();
});

class RobotsNotifier extends StateNotifier<List<RobotModel>> {
  RobotsNotifier() : super(RobotModel.demoRobots);

  void addRobot(RobotModel robot) {
    state = [...state, robot];
  }

  void updateRobot(String id, RobotModel Function(RobotModel) update) {
    state = state.map((r) => r.id == id ? update(r) : r).toList();
  }

  void removeRobot(String id) {
    state = state.where((r) => r.id != id).toList();
  }

  void updateTelemetry(String id, Map<String, dynamic> telemetry) {
    state = state.map((r) {
      if (r.id == id) {
        return r.copyWith(telemetry: {...r.telemetry, ...telemetry});
      }
      return r;
    }).toList();
  }

  void updateStatus(String id, RobotStatus status) {
    state = state.map((r) {
      if (r.id == id) {
        return r.copyWith(status: status);
      }
      return r;
    }).toList();
  }
}

final layoutProvider = FutureProvider.family<GenUILayout, RobotModel>((ref, robot) async {
  final service = ref.watch(nisServiceProvider);
  return service.getLayout(
    robotType: robot.type.name,
    robotId: robot.id,
    capabilities: robot.capabilities,
  );
});

final telemetryStreamProvider = StreamProvider.family<Map<String, dynamic>, String>((ref, robotId) {
  final service = ref.watch(nisServiceProvider);
  return service.telemetryStream;
});
