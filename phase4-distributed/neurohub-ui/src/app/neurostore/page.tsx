"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Package, Download, Star, Search, Plus, RefreshCw, CheckCircle, Loader2 } from "lucide-react"

const getNsBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8006`
  }
  return 'http://localhost:8006'
}

interface PackageInfo {
  id: string
  name: string
  version: string
  description: string
  size_mb: number
  type: string
  installed: boolean
  registry: string
}

export default function NeuroStorePage() {
  const [packages, setPackages] = useState<PackageInfo[]>([])
  const [searchQuery, setSearchQuery] = useState('')
  const [installing, setInstalling] = useState<string | null>(null)
  const [filter, setFilter] = useState<string>('all')
  const [loading, setLoading] = useState(true)
  const [diskFreeGb, setDiskFreeGb] = useState<number | null>(null)

  useEffect(() => {
    const fetchPackages = async () => {
      try {
        const NS = getNsBase()
        const [catResp, instResp, storResp] = await Promise.all([
          fetch(`${NS}/catalog`, { signal: AbortSignal.timeout(6000) }),
          fetch(`${NS}/installed`, { signal: AbortSignal.timeout(6000) }),
          fetch(`${NS}/storage`, { signal: AbortSignal.timeout(6000) }),
        ])
        const catalog = catResp.ok ? await catResp.json() : []
        const instData = instResp.ok ? await instResp.json() : { packages: [] }
        const installedIds = new Set((instData.packages ?? []).map((p: PackageInfo) => p.id))
        const storData = storResp.ok ? await storResp.json() : {}
        setDiskFreeGb(storData.disk_free_gb ?? null)
        setPackages(catalog.map((p: PackageInfo) => ({ ...p, installed: installedIds.has(p.id) })))
      } catch (error) {
        console.error('Failed to fetch packages:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchPackages()
  }, [])

  const filteredPackages = packages.filter(pkg => {
    const matchesSearch = pkg.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                         pkg.description.toLowerCase().includes(searchQuery.toLowerCase())
    const matchesFilter = filter === 'all' || 
                         (filter === 'installed' && pkg.installed) ||
                         (filter === 'available' && !pkg.installed) ||
                         pkg.type === filter
    return matchesSearch && matchesFilter
  })

  const installedCount = packages.filter(p => p.installed).length
  const totalSizeMb = packages.filter(p => p.installed).reduce((sum, p) => sum + (p.size_mb ?? 0), 0)

  const handleInstall = async (pkgId: string) => {
    setInstalling(pkgId)
    try {
      const NS = getNsBase()
      const pkg = packages.find(p => p.id === pkgId)
      const action = pkg?.installed ? 'uninstall' : 'install'
      const resp = await fetch(`${NS}/${action}/${pkgId}`, { method: 'POST' })
      if (resp.ok) {
        setPackages(prev => prev.map(p =>
          p.id === pkgId ? { ...p, installed: !p.installed } : p
        ))
      }
    } catch (error) {
      console.error('Failed to install package:', error)
    } finally {
      setInstalling(null)
    }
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
          {['all', 'installed', 'available', 'model', 'agent', 'tool'].map(f => (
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
            <CardTitle className="text-sm font-medium">Disk Free</CardTitle>
            <Download className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{diskFreeGb != null ? `${diskFreeGb.toFixed(0)}GB` : `${totalSizeMb}MB`}</div>
          </CardContent>
        </Card>
      </div>

      <div className="space-y-4">
        <h3 className="text-lg font-semibold">
          {filter === 'all' ? 'All Packages' : filter.charAt(0).toUpperCase() + filter.slice(1)} 
          ({filteredPackages.length})
        </h3>
        {filteredPackages.map((pkg) => (
          <Card key={pkg.id}>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Package className="h-5 w-5" />
                  {pkg.name}
                  <Badge variant="outline">v{pkg.version}</Badge>
                  <Badge variant="secondary" className="capitalize">{pkg.type}</Badge>
                  {pkg.installed && <Badge className="bg-green-500/20 text-green-400 hover:bg-green-500/20">Installed</Badge>}
                </CardTitle>
                <CardDescription>{pkg.description}</CardDescription>
              </div>
              <Button 
                variant={pkg.installed ? "outline" : "default"}
                onClick={() => handleInstall(pkg.id)}
                disabled={installing === pkg.id}
              >
                {installing === pkg.id ? (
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
                <span className="flex items-center gap-1">
                  <Download className="h-4 w-4" />
                  {pkg.size_mb} MB
                </span>
                <span className="font-mono text-xs text-muted-foreground">{pkg.id}</span>
                </span>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}
