/**
 * Connection Status Badge
 */

import React from 'react';
import { View, Text, StyleSheet } from 'react-native';

interface StatusBadgeProps {
  connected: boolean;
}

export default function StatusBadge({ connected }: StatusBadgeProps) {
  return (
    <View style={[
      styles.container,
      { backgroundColor: connected ? '#22c55e20' : '#ef444420' }
    ]}>
      <View style={[
        styles.dot,
        { backgroundColor: connected ? '#22c55e' : '#ef4444' }
      ]} />
      <Text style={[
        styles.text,
        { color: connected ? '#22c55e' : '#ef4444' }
      ]}>
        {connected ? 'Connected' : 'Offline'}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 20,
  },
  dot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: 6,
  },
  text: {
    fontSize: 12,
    fontWeight: '600',
  },
});
