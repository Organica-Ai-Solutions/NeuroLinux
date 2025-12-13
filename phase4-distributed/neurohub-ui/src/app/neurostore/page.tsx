"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Package, Download, Star, Search, Plus, RefreshCw, CheckCircle, Loader2 } from "lucide-react"

const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}

interface PackageInfo {
  name: string
  version: string
  description: string
  downloads: number
  stars: number
  installed: boolean
  category: string
}

const defaultPackages: PackageInfo[] = [
  { 
    name: 'nis-vision-agent', 
    version: '4.0.0', 
    description: 'YOLO + WALDO vision processing agent',
    downloads: 1234,
    stars: 45,
    installed: true,
    category: 'agent'
  },
  { 
    name: 'nis-robotics-agent', 
    version: '4.0.0', 
    description: 'TMR + Inverse Kinematics motor control',
    downloads: 987,
    stars: 38,
    installed: true,
    category: 'agent'
  },
  { 
    name: 'nis-voice-agent', 
    version: '3.2.0', 
    description: 'Multi-speaker voice synthesis',
    downloads: 756,
    stars: 29,
    installed: false,
    category: 'agent'
  },
  { 
    name: 'nis-memory-enhanced', 
    version: '4.0.0', 
    description: 'Persistent conversation intelligence',
    downloads: 543,
    stars: 22,
    installed: true,
    category: 'module'
  },
  { 
    name: 'nis-physics-validator', 
    version: '2.1.0', 
    description: 'PINN physics validation module',
    downloads: 321,
    stars: 15,
    installed: false,
    category: 'module'
  },
  { 
    name: 'nis-can-bridge', 
    version: '4.0.1', 
    description: 'Arduino CAN bus communication bridge',
    downloads: 892,
    stars: 31,
    installed: true,
    category: 'hardware'
  },
  { 
    name: 'nis-camera-agent', 
    version: '4.0.0', 
    description: 'Pi Camera 3 integration with streaming',
    downloads: 1567,
    stars: 52,
    installed: true,
    category: 'hardware'
  },
]

export default function NeuroStorePage() {
  const [packages, setPackages] = useState<PackageInfo[]>(defaultPackages)
  const [searchQuery, setSearchQuery] = useState('')
  const [installing, setInstalling] = useState<string | null>(null)
  const [filter, setFilter] = useState<string>('all')

  const filteredPackages = packages.filter(pkg => {
    const matchesSearch = pkg.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                         pkg.description.toLowerCase().includes(searchQuery.toLowerCase())
    const matchesFilter = filter === 'all' || 
                         (filter === 'installed' && pkg.installed) ||
                         (filter === 'available' && !pkg.installed) ||
                         pkg.category === filter
    return matchesSearch && matchesFilter
  })

  const installedCount = packages.filter(p => p.installed).length
  const totalDownloads = packages.reduce((sum, p) => sum + p.downloads, 0)

  const handleInstall = async (pkgName: string) => {
    setInstalling(pkgName)
    // Simulate installation
    await new Promise(resolve => setTimeout(resolve, 1500))
    setPackages(prev => prev.map(p => 
      p.name === pkgName ? { ...p, installed: !p.installed } : p
    ))
    setInstalling(null)
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">NeuroStore</h2>
          <p className="text-muted-foreground">
            Package registry for NIS Protocol agents and modules
          </p>
        </div>
        <Button>
          <Plus className="mr-2 h-4 w-4" />
          Publish Package
        </Button>
      </div>

      <div className="flex gap-4">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input 
            placeholder="Search packages..." 
            className="pl-10" 
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
        <div className="flex gap-2">
          {['all', 'installed', 'agent', 'module', 'hardware'].map(f => (
            <Button 
              key={f} 
              variant={filter === f ? 'default' : 'outline'} 
              size="sm"
              onClick={() => setFilter(f)}
            >
              {f.charAt(0).toUpperCase() + f.slice(1)}
            </Button>
          ))}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Packages</CardTitle>
            <Package className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{packages.length}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Installed</CardTitle>
            <CheckCircle className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-500">{installedCount}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Available</CardTitle>
            <Package className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-blue-500">{packages.length - installedCount}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Downloads</CardTitle>
            <Download className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{(totalDownloads / 1000).toFixed(1)}K</div>
          </CardContent>
        </Card>
      </div>

      <div className="space-y-4">
        <h3 className="text-lg font-semibold">
          {filter === 'all' ? 'All Packages' : filter.charAt(0).toUpperCase() + filter.slice(1)} 
          ({filteredPackages.length})
        </h3>
        {filteredPackages.map((pkg) => (
          <Card key={pkg.name}>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Package className="h-5 w-5" />
                  {pkg.name}
                  <Badge variant="outline">v{pkg.version}</Badge>
                  {pkg.installed && <Badge variant="secondary">Installed</Badge>}
                </CardTitle>
                <CardDescription>{pkg.description}</CardDescription>
              </div>
              <Button 
                variant={pkg.installed ? "outline" : "default"}
                onClick={() => handleInstall(pkg.name)}
                disabled={installing === pkg.name}
              >
                {installing === pkg.name ? (
                  <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Installing...</>
                ) : pkg.installed ? (
                  <><CheckCircle className="mr-2 h-4 w-4" /> Installed</>
                ) : (
                  <><Download className="mr-2 h-4 w-4" /> Install</>
                )}
              </Button>
            </CardHeader>
            <CardContent>
              <div className="flex gap-4 text-sm text-muted-foreground">
                <span className="flex items-center gap-1">
                  <Download className="h-4 w-4" />
                  {pkg.downloads.toLocaleString()}
                </span>
                <span className="flex items-center gap-1">
                  <Star className="h-4 w-4" />
                  {pkg.stars}
                </span>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}
