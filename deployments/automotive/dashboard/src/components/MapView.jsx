import React, { useState, useEffect } from 'react'
import { Navigation, MapPin, Compass } from 'lucide-react'

// Simple map component using OpenStreetMap tiles
// For production, consider using Leaflet or Mapbox

export default function MapView({ latitude, longitude, heading, speed }) {
  const [mapUrl, setMapUrl] = useState('')
  
  useEffect(() => {
    if (latitude && longitude) {
      // Use OpenStreetMap static image API
      const zoom = 15
      const width = 400
      const height = 300
      
      // Using a static map service (you can replace with your preferred provider)
      setMapUrl(
        `https://staticmap.openstreetmap.de/staticmap.php?` +
        `center=${latitude},${longitude}&zoom=${zoom}&size=${width}x${height}&maptype=mapnik`
      )
    }
  }, [latitude, longitude])
  
  const formatCoord = (value, isLat) => {
    if (!value) return '--'
    const dir = isLat ? (value >= 0 ? 'N' : 'S') : (value >= 0 ? 'E' : 'W')
    return `${Math.abs(value).toFixed(6)}° ${dir}`
  }
  
  const getHeadingDirection = (deg) => {
    if (deg === null || deg === undefined) return '--'
    const directions = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
    const index = Math.round(deg / 45) % 8
    return directions[index]
  }
  
  return (
    <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-4">
      <h3 className="text-sm font-medium text-gray-400 mb-4 flex items-center gap-2">
        <Navigation className="w-4 h-4" /> Location
      </h3>
      
      {/* Map Display */}
      <div className="relative w-full h-48 bg-gray-800 rounded-lg overflow-hidden mb-4">
        {mapUrl ? (
          <img 
            src={mapUrl} 
            alt="Map" 
            className="w-full h-full object-cover"
            onError={(e) => {
              e.target.style.display = 'none'
            }}
          />
        ) : (
          <div className="absolute inset-0 flex items-center justify-center text-gray-500">
            <MapPin className="w-8 h-8" />
          </div>
        )}
        
        {/* Heading indicator overlay */}
        {heading !== null && heading !== undefined && (
          <div 
            className="absolute top-2 right-2 w-10 h-10 bg-gray-900/80 rounded-full flex items-center justify-center"
            style={{ transform: `rotate(${heading}deg)` }}
          >
            <Compass className="w-6 h-6 text-neuro-500" />
          </div>
        )}
        
        {/* Center marker */}
        <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2">
          <div className="w-4 h-4 bg-neuro-500 rounded-full border-2 border-white shadow-lg" />
        </div>
      </div>
      
      {/* Coordinates */}
      <div className="grid grid-cols-2 gap-4 text-sm">
        <div>
          <span className="text-gray-500">Latitude</span>
          <p className="font-mono text-white">{formatCoord(latitude, true)}</p>
        </div>
        <div>
          <span className="text-gray-500">Longitude</span>
          <p className="font-mono text-white">{formatCoord(longitude, false)}</p>
        </div>
        <div>
          <span className="text-gray-500">Heading</span>
          <p className="font-mono text-white">
            {heading !== null ? `${heading.toFixed(0)}° ${getHeadingDirection(heading)}` : '--'}
          </p>
        </div>
        <div>
          <span className="text-gray-500">GPS Speed</span>
          <p className="font-mono text-white">
            {speed !== null ? `${speed.toFixed(1)} km/h` : '--'}
          </p>
        </div>
      </div>
    </div>
  )
}
