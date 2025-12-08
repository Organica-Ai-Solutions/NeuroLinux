/**
 * Main Dashboard Screen
 * Shows real-time vehicle telemetry
 */

import React from 'react';
import {
  View,
  Text,
  ScrollView,
  RefreshControl,
  StyleSheet,
} from 'react-native';
import { useTelemetry, useVehicleStatus, useMaintenanceAlerts } from '../hooks/useTelemetry';
import GaugeCard from '../components/GaugeCard';
import AlertCard from '../components/AlertCard';
import StatusBadge from '../components/StatusBadge';

export default function DashboardScreen() {
  const { telemetry, connected, refresh } = useTelemetry();
  const { status } = useVehicleStatus();
  const { alerts } = useMaintenanceAlerts();
  
  const [refreshing, setRefreshing] = React.useState(false);
  
  const onRefresh = async () => {
    setRefreshing(true);
    await refresh();
    setRefreshing(false);
  };
  
  return (
    <ScrollView
      style={styles.container}
      refreshControl={
        <RefreshControl refreshing={refreshing} onRefresh={onRefresh} />
      }
    >
      {/* Connection Status */}
      <View style={styles.header}>
        <Text style={styles.title}>NIS Car</Text>
        <StatusBadge connected={connected} />
      </View>
      
      {/* Health Score */}
      {status && (
        <View style={styles.healthCard}>
          <Text style={styles.healthLabel}>Vehicle Health</Text>
          <Text style={[
            styles.healthScore,
            { color: status.overallHealth > 70 ? '#22c55e' : status.overallHealth > 40 ? '#eab308' : '#ef4444' }
          ]}>
            {Math.round(status.overallHealth)}%
          </Text>
        </View>
      )}
      
      {/* Gauges */}
      <View style={styles.gaugeGrid}>
        <GaugeCard
          label="Speed"
          value={telemetry?.speed ?? 0}
          unit="mph"
          max={160}
          color="#3b82f6"
        />
        <GaugeCard
          label="RPM"
          value={telemetry?.rpm ?? 0}
          unit=""
          max={8000}
          color="#8b5cf6"
        />
        <GaugeCard
          label="Coolant"
          value={telemetry?.coolantTemp ?? 0}
          unit="°F"
          max={260}
          color="#ef4444"
          warning={220}
        />
        <GaugeCard
          label="Fuel"
          value={telemetry?.fuelLevel ?? 0}
          unit="%"
          max={100}
          color="#22c55e"
          warning={20}
          warningBelow
        />
      </View>
      
      {/* Additional Stats */}
      <View style={styles.statsRow}>
        <View style={styles.statItem}>
          <Text style={styles.statValue}>{telemetry?.engineLoad ?? 0}%</Text>
          <Text style={styles.statLabel}>Engine Load</Text>
        </View>
        <View style={styles.statItem}>
          <Text style={styles.statValue}>{telemetry?.throttle ?? 0}%</Text>
          <Text style={styles.statLabel}>Throttle</Text>
        </View>
        <View style={styles.statItem}>
          <Text style={styles.statValue}>{telemetry?.batteryVoltage?.toFixed(1) ?? '0.0'}V</Text>
          <Text style={styles.statLabel}>Battery</Text>
        </View>
      </View>
      
      {/* Alerts */}
      {alerts.length > 0 && (
        <View style={styles.alertsSection}>
          <Text style={styles.sectionTitle}>Maintenance Alerts</Text>
          {alerts.slice(0, 3).map((alert, i) => (
            <AlertCard key={i} alert={alert} />
          ))}
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0f0f1a',
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 20,
    paddingTop: 60,
  },
  title: {
    fontSize: 28,
    fontWeight: 'bold',
    color: '#fff',
  },
  healthCard: {
    backgroundColor: '#1a1a2e',
    margin: 20,
    marginTop: 0,
    padding: 20,
    borderRadius: 16,
    alignItems: 'center',
  },
  healthLabel: {
    color: '#9ca3af',
    fontSize: 14,
  },
  healthScore: {
    fontSize: 48,
    fontWeight: 'bold',
  },
  gaugeGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    padding: 10,
    justifyContent: 'space-between',
  },
  statsRow: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    padding: 20,
    backgroundColor: '#1a1a2e',
    marginHorizontal: 20,
    borderRadius: 16,
  },
  statItem: {
    alignItems: 'center',
  },
  statValue: {
    color: '#fff',
    fontSize: 24,
    fontWeight: 'bold',
  },
  statLabel: {
    color: '#9ca3af',
    fontSize: 12,
    marginTop: 4,
  },
  alertsSection: {
    padding: 20,
  },
  sectionTitle: {
    color: '#fff',
    fontSize: 18,
    fontWeight: '600',
    marginBottom: 12,
  },
});
