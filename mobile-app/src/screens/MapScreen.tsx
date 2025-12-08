/**
 * Map Screen - Vehicle Location Tracking
 */

import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet } from 'react-native';
import MapView, { Marker, Polyline, PROVIDER_GOOGLE } from 'react-native-maps';
import { api } from '../services/api';

interface Location {
  lat: number;
  lng: number;
  heading: number;
  timestamp?: string;
}

export default function MapScreen() {
  const [location, setLocation] = useState<Location | null>(null);
  const [history, setHistory] = useState<Location[]>([]);
  const [loading, setLoading] = useState(true);
  
  useEffect(() => {
    const fetchLocation = async () => {
      try {
        const loc = await api.getLocation();
        setLocation(loc);
      } catch (e) {
        console.error('Failed to fetch location:', e);
      } finally {
        setLoading(false);
      }
    };
    
    const fetchHistory = async () => {
      try {
        const hist = await api.getLocationHistory(4); // Last 4 hours
        setHistory(hist);
      } catch (e) {
        console.error('Failed to fetch history:', e);
      }
    };
    
    fetchLocation();
    fetchHistory();
    
    // Poll for updates
    const interval = setInterval(fetchLocation, 5000);
    return () => clearInterval(interval);
  }, []);
  
  if (loading || !location) {
    return (
      <View style={styles.loading}>
        <Text style={styles.loadingText}>Loading map...</Text>
      </View>
    );
  }
  
  return (
    <View style={styles.container}>
      <MapView
        style={styles.map}
        provider={PROVIDER_GOOGLE}
        initialRegion={{
          latitude: location.lat,
          longitude: location.lng,
          latitudeDelta: 0.01,
          longitudeDelta: 0.01,
        }}
        showsUserLocation={false}
        showsCompass
        showsScale
      >
        {/* Vehicle marker */}
        <Marker
          coordinate={{
            latitude: location.lat,
            longitude: location.lng,
          }}
          title="NIS Car"
          description={`Heading: ${Math.round(location.heading)}°`}
          rotation={location.heading}
        >
          <View style={styles.carMarker}>
            <Text style={styles.carIcon}>🚗</Text>
          </View>
        </Marker>
        
        {/* Trip history path */}
        {history.length > 1 && (
          <Polyline
            coordinates={history.map(h => ({
              latitude: h.lat,
              longitude: h.lng,
            }))}
            strokeColor="#3b82f6"
            strokeWidth={3}
          />
        )}
      </MapView>
      
      {/* Info overlay */}
      <View style={styles.infoCard}>
        <Text style={styles.infoTitle}>Current Location</Text>
        <Text style={styles.infoText}>
          {location.lat.toFixed(6)}, {location.lng.toFixed(6)}
        </Text>
        <Text style={styles.infoText}>
          Heading: {Math.round(location.heading)}°
        </Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  map: {
    flex: 1,
  },
  loading: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#0f0f1a',
  },
  loadingText: {
    color: '#9ca3af',
    fontSize: 16,
  },
  carMarker: {
    backgroundColor: '#1a1a2e',
    padding: 8,
    borderRadius: 20,
    borderWidth: 2,
    borderColor: '#3b82f6',
  },
  carIcon: {
    fontSize: 24,
  },
  infoCard: {
    position: 'absolute',
    bottom: 40,
    left: 20,
    right: 20,
    backgroundColor: '#1a1a2e',
    padding: 16,
    borderRadius: 12,
  },
  infoTitle: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
    marginBottom: 8,
  },
  infoText: {
    color: '#9ca3af',
    fontSize: 14,
  },
});
