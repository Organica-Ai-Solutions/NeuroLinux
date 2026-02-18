import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../theme/neurolinux_theme.dart';
import '../models/robot_model.dart';
import '../widgets/nis_status_indicator.dart';
import 'add_device_wizard.dart';

class RobotSelectScreen extends StatefulWidget {
  const RobotSelectScreen({super.key});

  @override
  State<RobotSelectScreen> createState() => _RobotSelectScreenState();
}

class _RobotSelectScreenState extends State<RobotSelectScreen> {
  List<RobotModel> _robots = List.from(RobotModel.demoRobots);
  RobotModel? _selectedRobot;
  String _searchQuery = '';

  List<RobotModel> get _filteredRobots {
    if (_searchQuery.isEmpty) return _robots;
    return _robots.where((robot) {
      return robot.name.toLowerCase().contains(_searchQuery.toLowerCase()) ||
          robot.typeLabel.toLowerCase().contains(_searchQuery.toLowerCase());
    }).toList();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Header
              _buildHeader(),
              const SizedBox(height: 32),
              // Search
              _buildSearchBar(),
              const SizedBox(height: 24),
              // Robot grid
              Expanded(
                child: _buildRobotGrid(),
              ),
              // Connect button
              if (_selectedRobot != null) _buildConnectButton(),
            ],
          ),
        ),
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _openAddDeviceWizard,
        backgroundColor: NeuroLinuxTheme.primaryColor,
        foregroundColor: Colors.black,
        icon: const Icon(Icons.add),
        label: const Text('Add Device'),
      ).animate().fadeIn(delay: 600.ms).scale(begin: const Offset(0.8, 0.8)),
    );
  }

  void _openAddDeviceWizard() async {
    final result = await Navigator.push<RobotModel>(
      context,
      MaterialPageRoute(
        builder: (_) => AddDeviceWizard(
          onDeviceAdded: (device) {
            setState(() => _robots = [..._robots, device]);
          },
        ),
        fullscreenDialog: true,
      ),
    );
    if (result != null && mounted) {
      setState(() {
        if (!_robots.any((r) => r.id == result.id)) {
          _robots = [..._robots, result];
        }
      });
    }
  }

  Widget _buildHeader() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: NeuroLinuxTheme.primaryColor.withOpacity(0.1),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(
                Icons.smart_toy,
                color: NeuroLinuxTheme.primaryColor,
                size: 32,
              ),
            ),
            const SizedBox(width: 16),
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'NeuroLinux',
                  style: Theme.of(context).textTheme.displayMedium?.copyWith(
                    color: NeuroLinuxTheme.primaryColor,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                Text(
                  'GenUI Dashboard',
                  style: Theme.of(context).textTheme.bodyLarge?.copyWith(
                    color: NeuroLinuxTheme.textSecondary,
                  ),
                ),
              ],
            ),
          ],
        ).animate().fadeIn(duration: 500.ms).slideX(begin: -0.1),
        const SizedBox(height: 16),
        Text(
          'Select a robot to control',
          style: Theme.of(context).textTheme.titleLarge?.copyWith(
            color: NeuroLinuxTheme.textPrimary,
          ),
        ).animate().fadeIn(delay: 200.ms),
      ],
    );
  }

  Widget _buildSearchBar() {
    return Container(
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.surfaceDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
        ),
      ),
      child: TextField(
        onChanged: (value) => setState(() => _searchQuery = value),
        decoration: InputDecoration(
          hintText: 'Search robots...',
          hintStyle: TextStyle(color: NeuroLinuxTheme.textMuted),
          prefixIcon: Icon(
            Icons.search,
            color: NeuroLinuxTheme.textMuted,
          ),
          border: InputBorder.none,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 14,
          ),
        ),
        style: const TextStyle(color: Colors.white),
      ),
    ).animate().fadeIn(delay: 300.ms);
  }

  Widget _buildRobotGrid() {
    return GridView.builder(
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 2,
        childAspectRatio: 1.5,
        crossAxisSpacing: 16,
        mainAxisSpacing: 16,
      ),
      itemCount: _filteredRobots.length + 1,
      itemBuilder: (context, index) {
        if (index == 0) {
          return _CosmosDemoCard(
            onTap: () {
              Navigator.pushNamed(context, '/cosmos-demo');
            },
          ).animate(delay: Duration(milliseconds: 100 * index))
              .fadeIn()
              .scale(begin: const Offset(0.9, 0.9));
        }
        final robot = _filteredRobots[index - 1];
        final isSelected = _selectedRobot?.id == robot.id;
        
        return _RobotCard(
          robot: robot,
          isSelected: isSelected,
          onTap: () {
            setState(() {
              _selectedRobot = isSelected ? null : robot;
            });
          },
        ).animate(delay: Duration(milliseconds: 100 * index))
            .fadeIn()
            .scale(begin: const Offset(0.9, 0.9));
      },
    );
  }

  Widget _buildConnectButton() {
    return Padding(
      padding: const EdgeInsets.only(top: 16),
      child: SizedBox(
        width: double.infinity,
        child: ElevatedButton(
          onPressed: () {
            Navigator.pushNamed(
              context,
              '/dashboard',
              arguments: _selectedRobot,
            );
          },
          style: ElevatedButton.styleFrom(
            backgroundColor: NeuroLinuxTheme.primaryColor,
            foregroundColor: Colors.black,
            padding: const EdgeInsets.symmetric(vertical: 16),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(12),
            ),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.link),
              const SizedBox(width: 8),
              Text(
                'Connect to ${_selectedRobot!.name}',
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  fontSize: 16,
                ),
              ),
            ],
          ),
        ),
      ),
    ).animate().fadeIn().slideY(begin: 0.2);
  }
}

class _CosmosDemoCard extends StatelessWidget {
  final VoidCallback onTap;

  const _CosmosDemoCard({required this.onTap});

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              NeuroLinuxTheme.primaryColor.withOpacity(0.15),
              NeuroLinuxTheme.secondaryColor.withOpacity(0.1),
            ],
          ),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: NeuroLinuxTheme.primaryColor.withOpacity(0.5),
            width: 2,
          ),
          boxShadow: [
            BoxShadow(
              color: NeuroLinuxTheme.primaryColor.withOpacity(0.15),
              blurRadius: 16,
              spreadRadius: 0,
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Icon(
                    Icons.psychology,
                    color: NeuroLinuxTheme.primaryColor,
                    size: 24,
                  ),
                ),
                const Spacer(),
                Icon(
                  Icons.arrow_forward,
                  color: NeuroLinuxTheme.primaryColor,
                  size: 20,
                ),
              ],
            ),
            const Spacer(),
            Text(
              'Cosmos Cookoff',
              style: Theme.of(context).textTheme.titleMedium?.copyWith(
                    color: NeuroLinuxTheme.primaryColor,
                    fontWeight: FontWeight.bold,
                  ),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 4),
            Text(
              'Reason 2 • Predict • Transfer',
              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                    color: NeuroLinuxTheme.textMuted,
                  ),
            ),
          ],
        ),
      ),
    );
  }
}

class _RobotCard extends StatelessWidget {
  final RobotModel robot;
  final bool isSelected;
  final VoidCallback onTap;

  const _RobotCard({
    required this.robot,
    required this.isSelected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: isSelected
              ? NeuroLinuxTheme.primaryColor.withOpacity(0.1)
              : NeuroLinuxTheme.cardDark,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: isSelected
                ? NeuroLinuxTheme.primaryColor
                : robot.statusColor.withOpacity(0.3),
            width: isSelected ? 2 : 1,
          ),
          boxShadow: isSelected
              ? [
                  BoxShadow(
                    color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
                    blurRadius: 20,
                    spreadRadius: 2,
                  ),
                ]
              : null,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: robot.statusColor.withOpacity(0.1),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Icon(
                    robot.icon,
                    color: robot.statusColor,
                    size: 24,
                  ),
                ),
                const Spacer(),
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
              ],
            ),
            const Spacer(),
            Text(
              robot.name,
              style: Theme.of(context).textTheme.titleMedium?.copyWith(
                color: isSelected
                    ? NeuroLinuxTheme.primaryColor
                    : NeuroLinuxTheme.textPrimary,
              ),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 4),
            Row(
              children: [
                Text(
                  robot.typeLabel,
                  style: Theme.of(context).textTheme.bodySmall?.copyWith(
                    color: NeuroLinuxTheme.textMuted,
                  ),
                ),
                const Spacer(),
                if (robot.status == RobotStatus.connected)
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        Icons.battery_std,
                        size: 14,
                        color: NeuroLinuxTheme.textMuted,
                      ),
                      const SizedBox(width: 2),
                      Text(
                        '${robot.batteryLevel.toInt()}%',
                        style: Theme.of(context).textTheme.bodySmall?.copyWith(
                          color: NeuroLinuxTheme.textMuted,
                        ),
                      ),
                    ],
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
