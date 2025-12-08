import { useState, useEffect, useCallback, useRef } from 'react'

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8002/ws/telemetry'
const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8002'

export function useTelemetry() {
  const [telemetry, setTelemetry] = useState({
    speed: 0,
    rpm: 800,
    engineLoad: 0,
    coolantTemp: 20,
    intakeTemp: 20,
    throttle: 0,
    maf: 0,
    fuelLevel: 75,
    batteryVoltage: 12.6,
    ambientTemp: 25,
  })
  
  const [location, setLocation] = useState({
    latitude: null,
    longitude: null,
    altitude: null,
    heading: null,
    speedGps: null,
    satellites: null,
  })
  
  const [connected, setConnected] = useState(false)
  const [history, setHistory] = useState([])
  const wsRef = useRef(null)
  const reconnectTimeoutRef = useRef(null)
  
  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return
    
    try {
      wsRef.current = new WebSocket(WS_URL)
      
      wsRef.current.onopen = () => {
        console.log('WebSocket connected')
        setConnected(true)
      }
      
      wsRef.current.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          
          // Skip heartbeat messages
          if (data.type === 'heartbeat' || data.type === 'pong') return
          
          if (data.telemetry) {
            const t = data.telemetry
            setTelemetry({
              speed: Math.round(t.speed || 0),
              rpm: Math.round(t.rpm || 800),
              engineLoad: Math.round(t.engine_load || 0),
              coolantTemp: Math.round(t.coolant_temp || 20),
              intakeTemp: Math.round(t.intake_temp || 20),
              throttle: Math.round(t.throttle || 0),
              maf: parseFloat((t.maf || 0).toFixed(1)),
              fuelLevel: Math.round(t.fuel_level || 0),
              batteryVoltage: parseFloat((t.control_voltage || 12.6).toFixed(1)),
              ambientTemp: Math.round(t.ambient_temp || 25),
            })
          }
          
          // Update location if present
          if (data.location) {
            const loc = data.location
            setLocation({
              latitude: loc.latitude,
              longitude: loc.longitude,
              altitude: loc.altitude,
              heading: loc.heading,
              speedGps: loc.speed_gps,
              satellites: loc.satellites,
            })
          }
            
          // Update history
          if (data.telemetry) {
            const t = data.telemetry
            // Update history
            setHistory(prev => {
              const now = new Date()
              const newPoint = {
                time: now.toLocaleTimeString('en-US', { 
                  hour12: false, 
                  hour: '2-digit', 
                  minute: '2-digit', 
                  second: '2-digit' 
                }),
                speed: Math.round(t.speed || 0),
                rpm: Math.round((t.rpm || 800) / 100),
                temp: Math.round(t.coolant_temp || 85),
              }
              return [...prev.slice(-60), newPoint]
            })
          }
        } catch (e) {
          console.error('Failed to parse telemetry:', e)
        }
      }
      
      wsRef.current.onclose = () => {
        console.log('WebSocket disconnected')
        setConnected(false)
        
        // Reconnect after 2 seconds
        reconnectTimeoutRef.current = setTimeout(connect, 2000)
      }
      
      wsRef.current.onerror = (error) => {
        console.error('WebSocket error:', error)
        wsRef.current?.close()
      }
      
    } catch (e) {
      console.error('Failed to connect:', e)
      reconnectTimeoutRef.current = setTimeout(connect, 2000)
    }
  }, [])
  
  useEffect(() => {
    connect()
    
    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current)
      }
      if (wsRef.current) {
        wsRef.current.close()
      }
    }
  }, [connect])
  
  return { telemetry, location, connected, history }
}

export async function fetchSystemStatus() {
  try {
    const [nisRes, agentRes, telemetryRes] = await Promise.all([
      fetch('/api/health').catch(() => null),
      fetch('/agent/status').catch(() => null),
      fetch(`${API_URL}/api/status`).catch(() => null),
    ])
    
    return {
      nisProtocol: nisRes?.ok || false,
      agent: agentRes?.ok || false,
      telemetryServer: telemetryRes?.ok || false,
    }
  } catch (e) {
    return {
      nisProtocol: false,
      agent: false,
      telemetryServer: false,
    }
  }
}
