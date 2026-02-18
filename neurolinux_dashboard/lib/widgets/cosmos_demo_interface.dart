import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';

import '../theme/neurolinux_theme.dart';
import '../services/cosmos_service.dart';

/// Cosmos Cookoff Demo Interface
///
/// Natural language → Cosmos Reason 2 → Action plan
/// Displays stack status (Reason, Predict, Transfer) and reasoning chain.
class CosmosDemoInterface extends StatefulWidget {
  final CosmosService? cosmosService;
  final Function(String command)? onExecuteCommand;

  const CosmosDemoInterface({
    super.key,
    this.cosmosService,
    this.onExecuteCommand,
  });

  @override
  State<CosmosDemoInterface> createState() => _CosmosDemoInterfaceState();
}

class _CosmosDemoInterfaceState extends State<CosmosDemoInterface> {
  late CosmosService _cosmosService;
  final TextEditingController _controller = TextEditingController();
  final ScrollController _scrollController = ScrollController();

  Map<String, dynamic>? _stackStatus;
  CosmosReasonResult? _lastResult;
  bool _isLoading = false;
  String? _error;

  static const List<String> _suggestions = [
    'Pick up the red cube',
    'Place the cube in the green zone',
    'Wave hello',
    'Return home',
  ];

  @override
  void initState() {
    super.initState();
    _cosmosService = widget.cosmosService ?? CosmosService();
    _refreshStatus();
  }

  @override
  void dispose() {
    _controller.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  Future<void> _refreshStatus() async {
    setState(() {
      _error = null;
      _stackStatus = null;
    });
    final status = await _cosmosService.getCosmosStatus();
    if (mounted) {
      setState(() => _stackStatus = status);
    }
  }

  Future<void> _sendCommand(String command) async {
    if (command.trim().isEmpty) return;

    _controller.clear();
    setState(() {
      _isLoading = true;
      _error = null;
      _lastResult = null;
    });

    widget.onExecuteCommand?.call(command);

    final result = await _cosmosService.runReasoning(
      query: command.trim(),
      robotState: {},
    );

    if (mounted) {
      setState(() {
        _isLoading = false;
        _lastResult = result;
        _error = result.error;
      });
      _scrollToBottom();
    }
  }

  void _scrollToBottom() {
    Future.delayed(const Duration(milliseconds: 100), () {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.cardDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
        ),
      ),
      child: Column(
        children: [
          _buildHeader(),
          Expanded(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Expanded(
                  flex: 2,
                  child: _buildMainContent(),
                ),
                Container(
                  width: 1,
                  color: NeuroLinuxTheme.primaryColor.withOpacity(0.1),
                ),
                Expanded(
                  child: _buildSidePanel(),
                ),
              ],
            ),
          ),
          _buildInput(),
        ],
      ),
    );
  }

  Widget _buildHeader() {
    final mode = _stackStatus?['mode'] ?? 'unknown';
    final stack = _stackStatus?['cosmos_stack'] as Map<String, dynamic>? ?? {};
    final reason = stack['reason'] as Map<String, dynamic>? ?? {};
    final predict = stack['predict'] as Map<String, dynamic>? ?? {};
    final transfer = stack['transfer'] as Map<String, dynamic>? ?? {};

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: BoxDecoration(
        border: Border(
          bottom: BorderSide(
            color: NeuroLinuxTheme.primaryColor.withOpacity(0.1),
          ),
        ),
      ),
      child: Row(
        children: [
          Icon(
            Icons.psychology,
            color: NeuroLinuxTheme.primaryColor,
            size: 24,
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
                    ),
              ),
            ],
          ),
          const Spacer(),
          _StackChip(
            label: 'Reason',
            available: reason['available'] == true,
          ),
          const SizedBox(width: 8),
          _StackChip(
            label: 'Predict',
            available: predict['available'] == true,
          ),
          const SizedBox(width: 8),
          _StackChip(
            label: 'Transfer',
            available: transfer['available'] == true,
          ),
          const SizedBox(width: 16),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
            decoration: BoxDecoration(
              color: _modeColor(mode).withOpacity(0.2),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Text(
              mode.toUpperCase(),
              style: TextStyle(
                color: _modeColor(mode),
                fontSize: 11,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: _isLoading ? null : _refreshStatus,
            color: NeuroLinuxTheme.textMuted,
          ),
        ],
      ),
    );
  }

  Color _modeColor(String mode) {
    switch (mode) {
      case 'api':
        return NeuroLinuxTheme.accentColor;
      case 'simulation':
        return NeuroLinuxTheme.warningColor;
      case 'local':
        return NeuroLinuxTheme.primaryColor;
      default:
        return NeuroLinuxTheme.textMuted;
    }
  }

  Widget _buildMainContent() {
    return SingleChildScrollView(
      controller: _scrollController,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (_isLoading)
            const Center(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Column(
                  children: [
                    CircularProgressIndicator(),
                    SizedBox(height: 16),
                    Text('Cosmos Reason 2 thinking...'),
                  ],
                ),
              ),
            )
          else if (_error != null)
            _buildErrorCard()
          else if (_lastResult != null)
            _buildResultCard(_lastResult!)
          else
            _buildEmptyState(),
        ],
      ),
    );
  }

  Widget _buildErrorCard() {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.errorColor.withOpacity(0.1),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: NeuroLinuxTheme.errorColor.withOpacity(0.3)),
      ),
      child: Row(
        children: [
          Icon(Icons.error_outline, color: NeuroLinuxTheme.errorColor),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              _error ?? 'Unknown error',
              style: TextStyle(color: NeuroLinuxTheme.errorColor),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildResultCard(CosmosReasonResult result) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (result.reasoningChain.isNotEmpty) ...[
          Text(
            'Reasoning Chain',
            style: Theme.of(context).textTheme.titleSmall?.copyWith(
                  color: NeuroLinuxTheme.primaryColor,
                ),
          ),
          const SizedBox(height: 8),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: NeuroLinuxTheme.surfaceDark,
              borderRadius: BorderRadius.circular(8),
              border: Border.all(
                color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
              ),
            ),
            child: MarkdownBody(
              data: result.reasoningChain,
              styleSheet: MarkdownStyleSheet(
                p: const TextStyle(color: NeuroLinuxTheme.textSecondary),
              ),
            ),
          ),
          const SizedBox(height: 16),
        ],
        if (result.actionPlan.isNotEmpty) ...[
          Text(
            'Action Plan',
            style: Theme.of(context).textTheme.titleSmall?.copyWith(
                  color: NeuroLinuxTheme.accentColor,
                ),
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: result.actionPlan
                .asMap()
                .entries
                .map(
                  (e) => Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 6,
                    ),
                    decoration: BoxDecoration(
                      color: NeuroLinuxTheme.accentColor.withOpacity(0.2),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(
                        color: NeuroLinuxTheme.accentColor.withOpacity(0.5),
                      ),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          '${e.key + 1}',
                          style: TextStyle(
                            color: NeuroLinuxTheme.accentColor,
                            fontWeight: FontWeight.bold,
                            fontSize: 12,
                          ),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          e.value,
                          style: const TextStyle(
                            color: NeuroLinuxTheme.textPrimary,
                            fontSize: 13,
                          ),
                        ),
                      ],
                    ),
                  ),
                )
                .toList(),
          ),
          const SizedBox(height: 16),
        ],
        Row(
          children: [
            _MetricChip(
              label: 'Confidence',
              value: '${(result.confidence * 100).toInt()}%',
            ),
            const SizedBox(width: 12),
            if (result.latencyMs != null)
              _MetricChip(
                label: 'Latency',
                value: '${result.latencyMs!.toInt()}ms',
              ),
            const SizedBox(width: 12),
            _MetricChip(label: 'Mode', value: result.mode),
          ],
        ),
      ],
    );
  }

  Widget _buildEmptyState() {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            Icons.psychology_outlined,
            size: 64,
            color: NeuroLinuxTheme.primaryColor.withOpacity(0.5),
          ),
          const SizedBox(height: 16),
          Text(
            'Cosmos Reason 2 Ready',
            style: Theme.of(context).textTheme.titleLarge?.copyWith(
                  color: NeuroLinuxTheme.textSecondary,
                ),
          ),
          const SizedBox(height: 8),
          Text(
            'Enter a natural language command for the robot',
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  color: NeuroLinuxTheme.textMuted,
                ),
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 24),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            alignment: WrapAlignment.center,
            children: _suggestions
                .map(
                  (s) => _SuggestionChip(
                    label: s,
                    onTap: () => _sendCommand(s),
                  ),
                )
                .toList(),
          ),
        ],
      ),
    );
  }

  Widget _buildSidePanel() {
    return Container(
      padding: const EdgeInsets.all(16),
      color: NeuroLinuxTheme.surfaceDark.withOpacity(0.5),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Quick Commands',
            style: Theme.of(context).textTheme.titleSmall?.copyWith(
                  color: NeuroLinuxTheme.textMuted,
                ),
          ),
          const SizedBox(height: 12),
          ..._suggestions.map(
            (s) => Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: InkWell(
                onTap: () => _sendCommand(s),
                borderRadius: BorderRadius.circular(8),
                child: Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 10,
                  ),
                  decoration: BoxDecoration(
                    color: NeuroLinuxTheme.cardDark,
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(
                      color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
                    ),
                  ),
                  child: Text(
                    s,
                    style: const TextStyle(
                      color: NeuroLinuxTheme.textSecondary,
                      fontSize: 13,
                    ),
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildInput() {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        border: Border(
          top: BorderSide(
            color: NeuroLinuxTheme.primaryColor.withOpacity(0.1),
          ),
        ),
      ),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              controller: _controller,
              enabled: !_isLoading,
              decoration: InputDecoration(
                hintText: 'e.g. Pick up the red cube...',
                hintStyle: TextStyle(color: NeuroLinuxTheme.textMuted),
                border: InputBorder.none,
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 12,
                ),
              ),
              style: const TextStyle(color: Colors.white),
              onSubmitted: (_) => _sendCommand(_controller.text),
            ),
          ),
          const SizedBox(width: 8),
          IconButton(
            onPressed: _isLoading
                ? null
                : () => _sendCommand(_controller.text),
            icon: Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: NeuroLinuxTheme.primaryColor,
                borderRadius: BorderRadius.circular(8),
              ),
              child: const Icon(
                Icons.send,
                color: Colors.black,
                size: 18,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _StackChip extends StatelessWidget {
  final String label;
  final bool available;

  const _StackChip({required this.label, required this.available});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: (available ? NeuroLinuxTheme.accentColor : NeuroLinuxTheme.textMuted)
            .withOpacity(0.2),
        borderRadius: BorderRadius.circular(6),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 6,
            height: 6,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: available
                  ? NeuroLinuxTheme.accentColor
                  : NeuroLinuxTheme.textMuted,
            ),
          ),
          const SizedBox(width: 6),
          Text(
            label,
            style: TextStyle(
              color: available
                  ? NeuroLinuxTheme.accentColor
                  : NeuroLinuxTheme.textMuted,
              fontSize: 11,
            ),
          ),
        ],
      ),
    );
  }
}

class _MetricChip extends StatelessWidget {
  final String label;
  final String value;

  const _MetricChip({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.surfaceDark,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(
          color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            '$label: ',
            style: TextStyle(
              color: NeuroLinuxTheme.textMuted,
              fontSize: 12,
            ),
          ),
          Text(
            value,
            style: const TextStyle(
              color: NeuroLinuxTheme.primaryColor,
              fontSize: 12,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}

class _SuggestionChip extends StatelessWidget {
  final String label;
  final VoidCallback onTap;

  const _SuggestionChip({required this.label, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(20),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        decoration: BoxDecoration(
          color: NeuroLinuxTheme.surfaceDark,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: NeuroLinuxTheme.primaryColor.withOpacity(0.3),
          ),
        ),
        child: Text(
          label,
          style: const TextStyle(
            color: NeuroLinuxTheme.primaryColor,
            fontSize: 12,
          ),
        ),
      ),
    );
  }
}
