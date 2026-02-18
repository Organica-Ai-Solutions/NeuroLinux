import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_fonts/google_fonts.dart';

import 'screens/dashboard_screen.dart';
import 'screens/robot_select_screen.dart';
import 'screens/cosmos_demo_screen.dart';
import 'screens/add_device_wizard.dart';
import 'theme/neurolinux_theme.dart';

void main() {
  runApp(
    const ProviderScope(
      child: NeuroLinuxApp(),
    ),
  );
}

class NeuroLinuxApp extends StatelessWidget {
  const NeuroLinuxApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'NeuroLinux Dashboard',
      debugShowCheckedModeBanner: false,
      theme: NeuroLinuxTheme.darkTheme,
      initialRoute: '/',
      routes: {
        '/': (context) => const RobotSelectScreen(),
        '/dashboard': (context) => const DashboardScreen(),
        '/cosmos-demo': (context) => const CosmosDemoScreen(),
        '/add-device': (context) => const AddDeviceWizard(),
      },
    );
  }
}
