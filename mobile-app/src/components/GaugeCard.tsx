/**
 * Circular Gauge Card Component
 */

import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import Svg, { Circle } from 'react-native-svg';

interface GaugeCardProps {
  label: string;
  value: number;
  unit: string;
  max: number;
  color: string;
  warning?: number;
  warningBelow?: boolean;
}

export default function GaugeCard({
  label,
  value,
  unit,
  max,
  color,
  warning,
  warningBelow = false,
}: GaugeCardProps) {
  const percentage = Math.min(100, (value / max) * 100);
  const radius = 40;
  const strokeWidth = 8;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (percentage / 100) * circumference;
  
  // Check warning threshold
  const isWarning = warning !== undefined && (
    warningBelow ? value < warning : value > warning
  );
  const displayColor = isWarning ? '#ef4444' : color;
  
  return (
    <View style={styles.container}>
      <View style={styles.gaugeContainer}>
        <Svg width={100} height={100}>
          {/* Background circle */}
          <Circle
            cx={50}
            cy={50}
            r={radius}
            stroke="#2a2a3e"
            strokeWidth={strokeWidth}
            fill="none"
          />
          {/* Progress circle */}
          <Circle
            cx={50}
            cy={50}
            r={radius}
            stroke={displayColor}
            strokeWidth={strokeWidth}
            fill="none"
            strokeDasharray={circumference}
            strokeDashoffset={strokeDashoffset}
            strokeLinecap="round"
            transform="rotate(-90 50 50)"
          />
        </Svg>
        <View style={styles.valueContainer}>
          <Text style={[styles.value, { color: displayColor }]}>
            {Math.round(value)}
          </Text>
          <Text style={styles.unit}>{unit}</Text>
        </View>
      </View>
      <Text style={styles.label}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    width: '48%',
    backgroundColor: '#1a1a2e',
    borderRadius: 16,
    padding: 16,
    marginBottom: 12,
    alignItems: 'center',
  },
  gaugeContainer: {
    position: 'relative',
    width: 100,
    height: 100,
    alignItems: 'center',
    justifyContent: 'center',
  },
  valueContainer: {
    position: 'absolute',
    alignItems: 'center',
  },
  value: {
    fontSize: 24,
    fontWeight: 'bold',
  },
  unit: {
    fontSize: 12,
    color: '#9ca3af',
  },
  label: {
    color: '#9ca3af',
    fontSize: 14,
    marginTop: 8,
  },
});
