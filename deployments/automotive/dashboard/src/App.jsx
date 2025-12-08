import React, { useState, useEffect } from 'react'
import { 
  Car, Gauge, Thermometer, Battery, Fuel, 
  Activity, Wifi, WifiOff, AlertTriangle, 
  CheckCircle, Cpu, HardDrive, Clock,
  Zap, Wind, Droplets, Navigation
} from 'lucide-react'
import { LineChart, Line, XAxis, YAxis, ResponsiveContainer, AreaChart, Area } from 'recharts'
import { useTelemetry, fetchSystemStatus } from './hooks/useTelemetry'
import MapView from './components/MapView'
import AgentPanel from './components/AgentPanel'
import AlertsPanel, { AlertIndicator } from './components/AlertsPanel'

// Gauge Component
const CircularGauge = ({ value, max, label, unit, color = '#22c55e', size = 120 }) => {
  const percentage = Math.min((value / max) * 100, 100)
  const circumference = 2 * Math.PI * 45
  const strokeDashoffset = circumference - (percentage / 100) * circumference * 0.75
  
  return (
    <div className="flex flex-col items-center">
      <svg width={size} height={size} viewBox="0 0 100 100">
        {/* Background arc */}
        <circle
          cx="50" cy="50" r="45"
          fill="none"
          stroke="#1f2937"
          strokeWidth="8"
          strokeDasharray={`${circumference * 0.75} ${circumference * 0.25}`}
          transform="rotate(135 50 50)"
        />
        {/* Value arc */}
        <circle
          cx="50" cy="50" r="45"
          fill="none"
          stroke={color}
          strokeWidth="8"
          strokeDasharray={circumference}
          strokeDashoffset={strokeDashoffset}
          strokeLinecap="round"
          transform="rotate(135 50 50)"
          className="gauge-ring"
        />
        {/* Value text */}
        <text x="50" y="45" textAnchor="middle" className="fill-white text-2xl font-bold">
          {value}
        </text>
        <text x="50" y="62" textAnchor="middle" className="fill-gray-400 text-xs">
          {unit}
        </text>
      </svg>
      <span className="text-gray-400 text-sm mt-1">{label}</span>
    </div>
  )
}

// Status Card Component
const StatusCard = ({ icon: Icon, title, value, unit, status = 'normal', trend }) => {
  const statusColors = {
    normal: 'text-neuro-500',
    warning: 'text-yellow-500',
    critical: 'text-red-500',
  }
  
  return (
    <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-xl p-4 card-glow">
      <div className="flex items-center justify-between mb-2">
        <Icon className={`w-5 h-5 ${statusColors[status]}`} />
        {trend && (
          <span className={`text-xs ${trend > 0 ? 'text-green-400' : 'text-red-400'}`}>
            {trend > 0 ? '↑' : '↓'} {Math.abs(trend)}%
          </span>
        )}
      </div>
      <div className="text-2xl font-bold text-white">
        {value}<span className="text-sm text-gray-400 ml-1">{unit}</span>
      </div>
      <div className="text-xs text-gray-500 mt-1">{title}</div>
    </div>
  )
}

// Connection Status Component
const ConnectionStatus = ({ connected, endpoint }) => (
  <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs ${
    connected ? 'bg-neuro-500/20 text-neuro-400' : 'bg-red-500/20 text-red-400'
  }`}>
    {connected ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
    {endpoint}
  </div>
)

// Main App
export default function App() {
  // Use WebSocket hook for real-time telemetry
  const { telemetry: wsTelemetry, location, connected: wsConnected, history } = useTelemetry()
  
  // Map WebSocket telemetry to component format
  const telemetry = {
    speed: wsTelemetry.speed,
    rpm: wsTelemetry.rpm,
    engineTemp: wsTelemetry.coolantTemp,
    fuelLevel: wsTelemetry.fuelLevel,
    batteryVoltage: wsTelemetry.batteryVoltage,
    throttle: wsTelemetry.throttle,
    intakeTemp: wsTelemetry.intakeTemp,
    maf: wsTelemetry.maf,
    engineLoad: wsTelemetry.engineLoad,
    coolantTemp: wsTelemetry.coolantTemp,
  }
  
  const [systemStatus, setSystemStatus] = useState({
    nisProtocol: false,
    agent: false,
    telemetryServer: false,
  })
  
  const [dtcCodes, setDtcCodes] = useState([])
  
  // Check system health
  useEffect(() => {
    const checkHealth = async () => {
      const status = await fetchSystemStatus()
      setSystemStatus(status)
    }
    
    checkHealth()
    const healthInterval = setInterval(checkHealth, 10000)
    
    return () => clearInterval(healthInterval)
  }, [])
  
  return (
    <div className="min-h-screen bg-gray-950 text-white p-4 md:p-6">
      {/* Header */}
      <header className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-neuro-500 rounded-lg flex items-center justify-center">
            <Car className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold">NIS Car</h1>
            <p className="text-xs text-gray-500">Vehicle Telemetry Dashboard</p>
          </div>
        </div>
        
        <div className="flex items-center gap-2">
          <AlertIndicator telemetry={telemetry} />
          <ConnectionStatus connected={wsConnected} endpoint="Live Data" />
          <ConnectionStatus connected={systemStatus.nisProtocol} endpoint="NIS Protocol" />
        </div>
      </header>
      
      {/* Floating Alerts */}
      <AlertsPanel telemetry={telemetry} />
      
      {/* Main Gauges */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="col-span-2 md:col-span-2 bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-6 flex justify-around items-center">
          <CircularGauge 
            value={telemetry.speed} 
            max={200} 
            label="Speed" 
            unit="km/h"
            color="#22c55e"
            size={140}
          />
          <CircularGauge 
            value={telemetry.rpm} 
            max={8000} 
            label="RPM" 
            unit="x1000"
            color="#3b82f6"
            size={140}
          />
        </div>
        
        <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-4 flex flex-col items-center justify-center">
          <CircularGauge 
            value={telemetry.engineTemp} 
            max={120} 
            label="Engine Temp" 
            unit="°C"
            color={telemetry.engineTemp > 100 ? '#ef4444' : '#22c55e'}
            size={100}
          />
        </div>
        
        <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-4 flex flex-col items-center justify-center">
          <CircularGauge 
            value={telemetry.fuelLevel} 
            max={100} 
            label="Fuel Level" 
            unit="%"
            color={telemetry.fuelLevel < 20 ? '#ef4444' : '#22c55e'}
            size={100}
          />
        </div>
      </div>
      
      {/* Stats Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3 mb-6">
        <StatusCard icon={Battery} title="Battery" value={telemetry.batteryVoltage} unit="V" />
        <StatusCard icon={Zap} title="Throttle" value={telemetry.throttle} unit="%" />
        <StatusCard icon={Activity} title="Engine Load" value={telemetry.engineLoad} unit="%" />
        <StatusCard icon={Wind} title="MAF" value={telemetry.maf} unit="g/s" />
        <StatusCard icon={Thermometer} title="Intake Temp" value={telemetry.intakeTemp} unit="°C" />
        <StatusCard icon={Droplets} title="Coolant" value={telemetry.coolantTemp} unit="°C" />
      </div>
      
      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
        <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-4">
          <h3 className="text-sm font-medium text-gray-400 mb-4">Speed & RPM History</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={history}>
                <defs>
                  <linearGradient id="speedGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#22c55e" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#22c55e" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <XAxis dataKey="time" stroke="#4b5563" tick={{ fontSize: 10 }} />
                <YAxis stroke="#4b5563" tick={{ fontSize: 10 }} />
                <Area type="monotone" dataKey="speed" stroke="#22c55e" fill="url(#speedGradient)" />
                <Line type="monotone" dataKey="rpm" stroke="#3b82f6" dot={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
        
        <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-4">
          <h3 className="text-sm font-medium text-gray-400 mb-4">Engine Temperature</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={history}>
                <defs>
                  <linearGradient id="tempGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#f59e0b" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <XAxis dataKey="time" stroke="#4b5563" tick={{ fontSize: 10 }} />
                <YAxis stroke="#4b5563" tick={{ fontSize: 10 }} domain={[60, 120]} />
                <Area type="monotone" dataKey="temp" stroke="#f59e0b" fill="url(#tempGradient)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
      
      {/* Map, System Status & DTC */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Map View */}
        <MapView 
          latitude={location.latitude}
          longitude={location.longitude}
          heading={location.heading}
          speed={location.speedGps}
        />
        
        {/* System Status */}
        <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-4">
          <h3 className="text-sm font-medium text-gray-400 mb-4 flex items-center gap-2">
            <Cpu className="w-4 h-4" /> System Status
          </h3>
          <div className="space-y-3">
            {[
              { name: 'Live Telemetry', status: wsConnected, port: 8002 },
              { name: 'NIS Protocol', status: systemStatus.nisProtocol, port: 8000 },
              { name: 'NeuroKernel', status: true, port: null },
            ].map((service) => (
              <div key={service.name} className="flex items-center justify-between py-2 border-b border-gray-800 last:border-0">
                <div className="flex items-center gap-2">
                  {service.status ? (
                    <CheckCircle className="w-4 h-4 text-neuro-500" />
                  ) : (
                    <AlertTriangle className="w-4 h-4 text-yellow-500" />
                  )}
                  <span className="text-sm">{service.name}</span>
                </div>
                {service.port && (
                  <span className="text-xs text-gray-500">:{service.port}</span>
                )}
              </div>
            ))}
          </div>
        </div>
        
        {/* DTC Codes */}
        <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-4">
          <h3 className="text-sm font-medium text-gray-400 mb-4 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" /> Diagnostic Trouble Codes
          </h3>
          {dtcCodes.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-8 text-gray-500">
              <CheckCircle className="w-12 h-12 text-neuro-500 mb-2" />
              <span className="text-sm">No trouble codes detected</span>
            </div>
          ) : (
            <div className="space-y-2">
              {dtcCodes.map((code, i) => (
                <div key={i} className="flex items-center justify-between p-2 bg-red-500/10 rounded-lg">
                  <span className="font-mono text-red-400">{code.code}</span>
                  <span className="text-xs text-gray-400">{code.description}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
      
      {/* Agent Control Panel */}
      <div className="mt-4">
        <AgentPanel />
      </div>
      
      {/* Footer */}
      <footer className="mt-6 text-center text-xs text-gray-600">
        <p>NIS Car Dashboard v0.1.0 | NeuroLinux Runtime | {new Date().toLocaleDateString()}</p>
      </footer>
    </div>
  )
}
