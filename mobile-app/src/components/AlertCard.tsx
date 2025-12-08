/**
 * Maintenance Alert Card Component
 */

import React from 'react';
import { View, Text, StyleSheet, TouchableOpacity } from 'react-native';

interface Alert {
  component: string;
  severity: 'info' | 'warning' | 'critical';
  message: string;
  estimatedRemaining?: string;
  confidence: number;
}

interface AlertCardProps {
  alert: Alert;
  onPress?: () => void;
}

const severityColors = {
  info: '#3b82f6',
  warning: '#eab308',
  critical: '#ef4444',
};

const severityIcons = {
  info: 'ℹ️',
  warning: '⚠️',
  critical: '🚨',
};

export default function AlertCard({ alert, onPress }: AlertCardProps) {
  const color = severityColors[alert.severity];
  const icon = severityIcons[alert.severity];
  
  return (
    <TouchableOpacity
      style={[styles.container, { borderLeftColor: color }]}
      onPress={onPress}
      activeOpacity={0.7}
    >
      <View style={styles.header}>
        <Text style={styles.icon}>{icon}</Text>
        <Text style={styles.component}>{alert.component}</Text>
        <View style={[styles.badge, { backgroundColor: color + '20' }]}>
          <Text style={[styles.badgeText, { color }]}>
            {alert.severity.toUpperCase()}
          </Text>
        </View>
      </View>
      
      <Text style={styles.message}>{alert.message}</Text>
      
      {alert.estimatedRemaining && (
        <Text style={styles.remaining}>
          Estimated: {alert.estimatedRemaining}
        </Text>
      )}
      
      <View style={styles.footer}>
        <Text style={styles.confidence}>
          Confidence: {Math.round(alert.confidence * 100)}%
        </Text>
      </View>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  container: {
    backgroundColor: '#1a1a2e',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    borderLeftWidth: 4,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 8,
  },
  icon: {
    fontSize: 16,
    marginRight: 8,
  },
  component: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
    flex: 1,
  },
  badge: {
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 4,
  },
  badgeText: {
    fontSize: 10,
    fontWeight: 'bold',
  },
  message: {
    color: '#d1d5db',
    fontSize: 14,
    lineHeight: 20,
  },
  remaining: {
    color: '#9ca3af',
    fontSize: 12,
    marginTop: 8,
  },
  footer: {
    marginTop: 8,
    flexDirection: 'row',
    justifyContent: 'flex-end',
  },
  confidence: {
    color: '#6b7280',
    fontSize: 11,
  },
});
