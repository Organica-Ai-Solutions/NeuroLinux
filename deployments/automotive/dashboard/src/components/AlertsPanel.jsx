import React, { useState, useEffect } from 'react'
import { 
  AlertTriangle, AlertCircle, Info, X, Bell, 
  Thermometer, Fuel, Battery, Gauge, CheckCircle
} from 'lucide-react'

const ALERT_ICONS = {
  high_temp: Thermometer,
  low_fuel: Fuel,
  low_battery: Battery,
  over_rev: Gauge,
  default: AlertTriangle,
}

const SEVERITY_STYLES = {
  critical: {
    bg: 'bg-red-500/20',
    border: 'border-red-500/50',
    text: 'text-red-400',
    icon: AlertCircle,
  },
  warning: {
    bg: 'bg-yellow-500/20',
    border: 'border-yellow-500/50',
    text: 'text-yellow-400',
    icon: AlertTriangle,
  },
  info: {
    bg: 'bg-blue-500/20',
    border: 'border-blue-500/50',
    text: 'text-blue-400',
    icon: Info,
  },
}

export default function AlertsPanel({ telemetry }) {
  const [alerts, setAlerts] = useState([])
  const [dismissed, setDismissed] = useState(new Set())
  
  // Check telemetry for alert conditions
  useEffect(() => {
    if (!telemetry) return
    
    const newAlerts = []
    const now = Date.now()
    
    // High temperature
    if (telemetry.coolantTemp > 105) {
      newAlerts.push({
        id: 'high_temp_critical',
        type: 'high_temp',
        severity: 'critical',
        message: `Engine temperature critical: ${telemetry.coolantTemp}°C`,
        timestamp: now,
      })
    } else if (telemetry.coolantTemp > 95) {
      newAlerts.push({
        id: 'high_temp_warning',
        type: 'high_temp',
        severity: 'warning',
        message: `Engine temperature high: ${telemetry.coolantTemp}°C`,
        timestamp: now,
      })
    }
    
    // Low fuel
    if (telemetry.fuelLevel < 10) {
      newAlerts.push({
        id: 'low_fuel',
        type: 'low_fuel',
        severity: 'warning',
        message: `Fuel level low: ${telemetry.fuelLevel}%`,
        timestamp: now,
      })
    }
    
    // Low battery
    if (telemetry.batteryVoltage < 11.5) {
      newAlerts.push({
        id: 'low_battery',
        type: 'low_battery',
        severity: 'warning',
        message: `Battery voltage low: ${telemetry.batteryVoltage}V`,
        timestamp: now,
      })
    }
    
    // Over-rev
    if (telemetry.rpm > 6500) {
      newAlerts.push({
        id: 'over_rev',
        type: 'over_rev',
        severity: 'warning',
        message: `Engine over-revving: ${telemetry.rpm} RPM`,
        timestamp: now,
      })
    }
    
    // Filter out dismissed alerts
    const activeAlerts = newAlerts.filter(a => !dismissed.has(a.id))
    setAlerts(activeAlerts)
    
  }, [telemetry, dismissed])
  
  const dismissAlert = (alertId) => {
    setDismissed(prev => new Set([...prev, alertId]))
  }
  
  const clearDismissed = () => {
    setDismissed(new Set())
  }
  
  if (alerts.length === 0) {
    return null // Don't show panel if no alerts
  }
  
  return (
    <div className="fixed top-4 right-4 z-50 w-80 space-y-2">
      {alerts.map((alert) => {
        const style = SEVERITY_STYLES[alert.severity] || SEVERITY_STYLES.warning
        const Icon = ALERT_ICONS[alert.type] || ALERT_ICONS.default
        const SeverityIcon = style.icon
        
        return (
          <div
            key={alert.id}
            className={`${style.bg} ${style.border} border rounded-lg p-3 backdrop-blur shadow-lg animate-pulse`}
          >
            <div className="flex items-start gap-3">
              <div className={`p-1.5 rounded-full ${style.bg}`}>
                <Icon className={`w-4 h-4 ${style.text}`} />
              </div>
              
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <SeverityIcon className={`w-3 h-3 ${style.text}`} />
                  <span className={`text-xs font-medium uppercase ${style.text}`}>
                    {alert.severity}
                  </span>
                </div>
                <p className="text-sm text-white mt-1">{alert.message}</p>
              </div>
              
              <button
                onClick={() => dismissAlert(alert.id)}
                className="p-1 text-gray-400 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>
        )
      })}
    </div>
  )
}

// Compact alert indicator for header
export function AlertIndicator({ telemetry }) {
  const [alertCount, setAlertCount] = useState(0)
  const [hasWarning, setHasWarning] = useState(false)
  const [hasCritical, setHasCritical] = useState(false)
  
  useEffect(() => {
    if (!telemetry) return
    
    let count = 0
    let warning = false
    let critical = false
    
    if (telemetry.coolantTemp > 105) {
      count++
      critical = true
    } else if (telemetry.coolantTemp > 95) {
      count++
      warning = true
    }
    
    if (telemetry.fuelLevel < 10) {
      count++
      warning = true
    }
    
    if (telemetry.batteryVoltage < 11.5) {
      count++
      warning = true
    }
    
    if (telemetry.rpm > 6500) {
      count++
      warning = true
    }
    
    setAlertCount(count)
    setHasWarning(warning)
    setHasCritical(critical)
  }, [telemetry])
  
  if (alertCount === 0) {
    return (
      <div className="flex items-center gap-1.5 px-2 py-1 rounded-full bg-neuro-500/20 text-neuro-400">
        <CheckCircle className="w-3 h-3" />
        <span className="text-xs">OK</span>
      </div>
    )
  }
  
  const bgColor = hasCritical ? 'bg-red-500/20' : 'bg-yellow-500/20'
  const textColor = hasCritical ? 'text-red-400' : 'text-yellow-400'
  
  return (
    <div className={`flex items-center gap-1.5 px-2 py-1 rounded-full ${bgColor} ${textColor} animate-pulse`}>
      <Bell className="w-3 h-3" />
      <span className="text-xs font-medium">{alertCount}</span>
    </div>
  )
}
