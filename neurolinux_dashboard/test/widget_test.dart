import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:neurolinux_dashboard/main.dart';

void main() {
  testWidgets('NeuroLinux Dashboard loads', (WidgetTester tester) async {
    await tester.pumpWidget(const ProviderScope(child: NeuroLinuxApp()));

    expect(find.text('NeuroLinux'), findsOneWidget);
    expect(find.text('GenUI Dashboard'), findsOneWidget);
  });
}
