"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { 
  Compass, Navigation, Gauge, Thermometer, 
  Radio, Activity, MapPin, RotateCcw
} from "lucide-react"
import { API_BASE_URL } from "@/config/api"

interface SensorData {
  imu: {
    accel: { x: number; y: number; z: number }
    gyro: { x: number; y: number; z: number }
    mag: { x: number; y: number; z: number }
    temperature: number
  }
  gps: {
    latitude: number
    longitude: number
    altitude: number
    speed: number
    satellites: number
    fix: boolean
  }
  distance: {
    front: number
    left: number
    right: number
    rear: number
  }
  battery: {
    voltage: number
    current: number
    percentage: number
    charging: boolean
  }
}

const defaultSensorData: SensorData = {
  imu: {
    accel: { x: 0.02, y: -0.01, z: 9.81 },
    gyro: { x: 0.1, y: -0.05, z: 0.02 },
    mag: { x: 25.3, y: -12.1, z: 42.5 },
    temperature: 32.5
  },
  gps: {
    latitude: 37.7749,
    longitude: -122.4194,
    altitude: 15.2,
    speed: 0,
    satellites: 8,
    fix: true
  },
  distance: {
    front: 150,
    left: 85,
    right: 120,
    rear: 200
  },
  battery: {
    voltage: 11.8,
    current: 1.2,
    percentage: 78,
    charging: false
  }
}

export default function SensorsPage() {
  const [sensors, setSensors] = useState<SensorData>(defaultSensorData)
  const [connected, setConnected] = useState(true)

  useEffect(() => {
    // Fetch real sensor data from backend
    const fetchSensors = async () => {
      try {
        const [imuRes, gpsRes, distRes, batRes] = await Promise.all([
          fetch(`${API_BASE_URL}/v4/sensors/imu`).catch(() => null),
          fetch(`${API_BASE_URL}/v4/sensors/gps`).catch(() => null),
          fetch(`${API_BASE_URL}/v4/sensors/distance`).catch(() => null),
          fetch(`${API_BASE_URL}/v4/sensors/battery`).catch(() => null)
        ])
        
        const imu = imuRes ? await imuRes.json() : null
        const gps = gpsRes ? await gpsRes.json() : null
        const dist = distRes ? await distRes.json() : null
        const bat = batRes ? await batRes.json() : null
        
        setSensors(prev => ({
          imu: imu ? {
            accel: imu.accel,
            gyro: imu.gyro,
            mag: prev.imu.mag,
            temperature: imu.temperature
          } : prev.imu,
          gps: gps ? {
            latitude: gps.latitude,
            longitude: gps.longitude,
            altitude: gps.altitude,
            speed: gps.speed || 0,
            satellites: gps.satellites,
            fix: gps.fix
          } : prev.gps,
          distance: dist?.distances || prev.distance,
          battery: bat ? {
            voltage: bat.voltage,
            current: bat.current,
            percentage: bat.percentage,
            charging: bat.charging
          } : prev.battery
        }))
        setConnected(true)
      } catch (e) {
        console.error("Sensor fetch error:", e)
        setConnected(false)
      }
    }

    fetchSensors()
    const interval = setInterval(fetchSensors, 1000)
    return () => clearInterval(interval)
  }, [])

  const getDistanceColor = (distance: number) => {
    if (distance < 30) return "text-red-500"
    if (distance < 60) return "text-yellow-500"
    return "text-green-500"
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Sensors</h2>
          <p className="text-muted-foreground">Real-time sensor data</p>
        </div>
        <Badge variant={connected ? "default" : "destructive"}>
          {connected ? "Connected" : "Disconnected"}
        </Badge>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {/* IMU / Accelerometer */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Activity className="h-5 w-5" />
              IMU / Accelerometer
            </CardTitle>
            <CardDescription>Motion and orientation data</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <div className="text-sm font-medium mb-2">Acceleration (m/s²)</div>
              <div className="grid grid-cols-3 gap-4 text-center">
                <div className="p-2 bg-muted rounded">
                  <div className="text-xs text-muted-foreground">X</div>
                  <div className="font-mono">{sensors.imu.accel.x.toFixed(2)}</div>
                </div>
                <div className="p-2 bg-muted rounded">
                  <div className="text-xs text-muted-foreground">Y</div>
                  <div className="font-mono">{sensors.imu.accel.y.toFixed(2)}</div>
                </div>
                <div className="p-2 bg-muted rounded">
                  <div className="text-xs text-muted-foreground">Z</div>
                  <div className="font-mono">{sensors.imu.accel.z.toFixed(2)}</div>
                </div>
              </div>
            </div>
            <div>
              <div className="text-sm font-medium mb-2">Gyroscope (°/s)</div>
              <div className="grid grid-cols-3 gap-4 text-center">
                <div className="p-2 bg-muted rounded">
                  <div className="text-xs text-muted-foreground">Roll</div>
                  <div className="font-mono">{sensors.imu.gyro.x.toFixed(2)}</div>
                </div>
                <div className="p-2 bg-muted rounded">
                  <div className="text-xs text-muted-foreground">Pitch</div>
                  <div className="font-mono">{sensors.imu.gyro.y.toFixed(2)}</div>
                </div>
                <div className="p-2 bg-muted rounded">
                  <div className="text-xs text-muted-foreground">Yaw</div>
                  <div className="font-mono">{sensors.imu.gyro.z.toFixed(2)}</div>
                </div>
              </div>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted-foreground">IMU Temperature</span>
              <span className="font-mono">{sensors.imu.temperature.toFixed(1)}°C</span>
            </div>
          </CardContent>
        </Card>

        {/* GPS */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <MapPin className="h-5 w-5" />
              GPS Position
            </CardTitle>
            <CardDescription>Location and navigation</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="p-3 bg-muted rounded">
                <div className="text-xs text-muted-foreground">Latitude</div>
                <div className="font-mono text-lg">{sensors.gps.latitude.toFixed(6)}°</div>
              </div>
              <div className="p-3 bg-muted rounded">
                <div className="text-xs text-muted-foreground">Longitude</div>
                <div className="font-mono text-lg">{sensors.gps.longitude.toFixed(6)}°</div>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-4 text-center">
              <div>
                <div className="text-xs text-muted-foreground">Altitude</div>
                <div className="font-mono">{sensors.gps.altitude.toFixed(1)}m</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground">Speed</div>
                <div className="font-mono">{sensors.gps.speed.toFixed(1)} m/s</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground">Satellites</div>
                <div className="font-mono">{sensors.gps.satellites}</div>
              </div>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">GPS Fix</span>
              <Badge variant={sensors.gps.fix ? "default" : "destructive"}>
                {sensors.gps.fix ? "3D Fix" : "No Fix"}
              </Badge>
            </div>
          </CardContent>
        </Card>

        {/* Distance Sensors */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Radio className="h-5 w-5" />
              Distance Sensors
            </CardTitle>
            <CardDescription>Ultrasonic / LiDAR proximity</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="relative w-48 h-48 mx-auto">
              {/* Robot representation */}
              <div className="absolute inset-1/4 bg-muted rounded-lg flex items-center justify-center">
                <RotateCcw className="h-8 w-8 text-muted-foreground" />
              </div>
              
              {/* Distance readings */}
              <div className={`absolute top-0 left-1/2 -translate-x-1/2 text-center ${getDistanceColor(sensors.distance.front)}`}>
                <div className="font-mono text-lg">{sensors.distance.front.toFixed(0)}</div>
                <div className="text-xs">cm</div>
              </div>
              <div className={`absolute bottom-0 left-1/2 -translate-x-1/2 text-center ${getDistanceColor(sensors.distance.rear)}`}>
                <div className="font-mono text-lg">{sensors.distance.rear.toFixed(0)}</div>
                <div className="text-xs">cm</div>
              </div>
              <div className={`absolute left-0 top-1/2 -translate-y-1/2 text-center ${getDistanceColor(sensors.distance.left)}`}>
                <div className="font-mono text-lg">{sensors.distance.left.toFixed(0)}</div>
                <div className="text-xs">cm</div>
              </div>
              <div className={`absolute right-0 top-1/2 -translate-y-1/2 text-center ${getDistanceColor(sensors.distance.right)}`}>
                <div className="font-mono text-lg">{sensors.distance.right.toFixed(0)}</div>
                <div className="text-xs">cm</div>
              </div>
            </div>
            <div className="text-center text-xs text-muted-foreground mt-4">
              <span className="text-green-500">●</span> Safe (&gt;60cm)
              <span className="text-yellow-500 ml-4">●</span> Caution (30-60cm)
              <span className="text-red-500 ml-4">●</span> Warning (&lt;30cm)
            </div>
          </CardContent>
        </Card>

        {/* Battery */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Gauge className="h-5 w-5" />
              Battery Status
            </CardTitle>
            <CardDescription>Power monitoring</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm">Charge Level</span>
                <span className="font-mono">{sensors.battery.percentage}%</span>
              </div>
              <Progress value={sensors.battery.percentage} />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="p-3 bg-muted rounded">
                <div className="text-xs text-muted-foreground">Voltage</div>
                <div className="font-mono text-lg">{sensors.battery.voltage.toFixed(1)}V</div>
              </div>
              <div className="p-3 bg-muted rounded">
                <div className="text-xs text-muted-foreground">Current</div>
                <div className="font-mono text-lg">{sensors.battery.current.toFixed(2)}A</div>
              </div>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Status</span>
              <Badge variant={sensors.battery.charging ? "default" : "secondary"}>
                {sensors.battery.charging ? "Charging" : "Discharging"}
              </Badge>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
