import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../theme/neurolinux_theme.dart';
import '../services/cosmos_service.dart';
import '../widgets/cosmos_demo_interface.dart';
import '../widgets/nis_camera_feed.dart';

/// Cosmos Cookoff Demo Screen
///
/// Full-screen interface for the NVIDIA Cosmos Cookoff challenge:
/// Natural language → Cosmos Reason 2 → NIS PINN Physics → xArm
class CosmosDemoScreen extends StatefulWidget {
  final String? cosmosHost;
  final int? cosmosPort;
  final String? nisHost;
  final int? nisPort;

  const CosmosDemoScreen({
    super.key,
    this.cosmosHost,
    this.cosmosPort,
    this.nisHost,
    this.nisPort,
  });

  @override
  State<CosmosDemoScreen> createState() => _CosmosDemoScreenState();
}

class _CosmosDemoScreenState extends State<CosmosDemoScreen> {
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: _buildAppBar(),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            // Status banner
            _buildBanner(),
            const SizedBox(height: 16),
            // Main content: Camera + Cosmos interface
            Expanded(
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // Left: Camera feed
                  Expanded(
                    flex: 1,
                    child: NISCameraFeed(
                      label: 'Cosmos Vision',
                    ).animate().fadeIn(duration: 400.ms).slideX(begin: -0.05),
                  ),
                  const SizedBox(width: 16),
                  // Right: Cosmos demo interface
                  Expanded(
                    flex: 2,
                    child: CosmosDemoInterface(
                      cosmosService: CosmosService(
                        cosmosHost: widget.cosmosHost ?? 'localhost',
                        cosmosPort: widget.cosmosPort ?? 8009,
                        nisHost: widget.nisHost ?? 'localhost',
                        nisPort: widget.nisPort ?? 8000,
                      ),
                      onExecuteCommand: (cmd) {
                        // Optional: send to robot executor
                        debugPrint('Cosmos command: $cmd');
                      },
                    ).animate().fadeIn(delay: 200.ms, duration: 400.ms).slideX(begin: 0.05),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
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
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Icon(
              Icons.psychology,
              color: NeuroLinuxTheme.primaryColor,
              size: 24,
            ),
          ),
          const SizedBox(width: 12),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Cosmos Cookoff',
                style: Theme.of(context).textTheme.titleMedium?.copyWith(
                      color: NeuroLinuxTheme.primaryColor,
                      fontWeight: FontWeight.bold,
                    ),
              ),
              Text(
                'Reason 2 • Predict 2.5 • Transfer 2.5',
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: NeuroLinuxTheme.textMuted,
                      fontSize: 11,
                    ),
              ),
            ],
          ),
        ],
      ),
      actions: [
        IconButton(
          icon: const Icon(Icons.info_outline),
          onPressed: () {
            _showInfoDialog(context);
          },
          color: NeuroLinuxTheme.textMuted,
        ),
        const SizedBox(width: 8),
      ],
    );
  }

  Widget _buildBanner() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.surfaceDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
        ),
      ),
      child: Row(
        children: [
          Icon(
            Icons.auto_awesome,
            color: NeuroLinuxTheme.primaryColor,
            size: 20,
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              'Natural language → Cosmos Reason 2 → NIS PINN Physics → xArm',
              style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                    color: NeuroLinuxTheme.textSecondary,
                  ),
            ),
          ),
        ],
      ),
    );
  }

  void _showInfoDialog(BuildContext context) {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: NeuroLinuxTheme.cardDark,
        title: Text(
          'Cosmos Cookoff',
          style: TextStyle(color: NeuroLinuxTheme.primaryColor),
        ),
        content: SingleChildScrollView(
          child: Text(
            'NVIDIA Cosmos Cookoff Challenge — Organica AI Solutions\n\n'
            'Pipeline:\n'
            '1. Enter a natural language command (e.g. "Pick up the red cube")\n'
            '2. Cosmos Reason 2 analyzes the scene and generates an action plan\n'
            '3. NIS Protocol validates physics with PINN\n'
            '4. NeuroLinux executes on the xArm robot\n\n'
            'Full Stack (H100):\n'
            '• Reason 2 (8100) — Vision-language reasoning\n'
            '• Predict 2.5 (8200) — Future state prediction\n'
            '• Transfer 2.5 (8300) — Sim-to-real transfer',
            style: TextStyle(color: NeuroLinuxTheme.textSecondary),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: Text(
              'OK',
              style: TextStyle(color: NeuroLinuxTheme.primaryColor),
            ),
          ),
        ],
      ),
    );
  }
}
