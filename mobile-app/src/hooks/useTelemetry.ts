/**
 * Real-time telemetry hook
 */

import { useState, useEffect, useCallback } from 'react';
import { api, VehicleTelemetry } from '../services/api';

interface UseTelemetryOptions {
  pollInterval?: number;  // ms, for fallback polling
  useWebSocket?: boolean;
}

export function useTelemetry(options: UseTelemetryOptions = {}) {
  const { pollInterval = 1000, useWebSocket = true } = options;
  
  const [telemetry, setTelemetry] = useState<VehicleTelemetry | null>(null);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  useEffect(() => {
    let interval: NodeJS.Timeout | null = null;
    
    if (useWebSocket) {
      // Try WebSocket first
      try {
        const socket = api.connectWebSocket(
          'wss://hub.neurolinux.io',
          (data) => {
            setTelemetry(data);
            setConnected(true);
            setError(null);
          }
        );
        
        socket.on('connect', () => setConnected(true));
        socket.on('disconnect', () => setConnected(false));
        socket.on('error', (e) => setError(e.message));
        
        return () => {
          api.disconnectWebSocket();
        };
      } catch (e) {
        console.log('WebSocket failed, falling back to polling');
      }
    }
    
    // Fallback to polling
    const poll = async () => {
      try {
        const data = await api.getLatestTelemetry();
        setTelemetry(data);
        setConnected(true);
        setError(null);
      } catch (e: any) {
        setError(e.message);
        setConnected(false);
      }
    };
    
    poll();
    interval = setInterval(poll, pollInterval);
    
    return () => {
      if (interval) clearInterval(interval);
    };
  }, [pollInterval, useWebSocket]);
  
  const refresh = useCallback(async () => {
    try {
      const data = await api.getLatestTelemetry();
      setTelemetry(data);
    } catch (e: any) {
      setError(e.message);
    }
  }, []);
  
  return { telemetry, connected, error, refresh };
}

export function useVehicleStatus() {
  const [status, setStatus] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getVehicleStatus();
      setStatus(data);
      setError(null);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);
  
  useEffect(() => {
    fetch();
    const interval = setInterval(fetch, 30000);
    return () => clearInterval(interval);
  }, [fetch]);
  
  return { status, loading, error, refresh: fetch };
}

export function useMaintenanceAlerts() {
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  
  useEffect(() => {
    const fetch = async () => {
      try {
        const data = await api.getAlerts();
        setAlerts(data);
      } catch (e) {
        console.error('Failed to fetch alerts:', e);
      } finally {
        setLoading(false);
      }
    };
    
    fetch();
    const interval = setInterval(fetch, 60000);
    return () => clearInterval(interval);
  }, []);
  
  return { alerts, loading };
}
