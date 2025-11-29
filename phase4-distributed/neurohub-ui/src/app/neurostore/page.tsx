"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Package, Download, Star, Search, Plus } from "lucide-react"

const packages = [
  { 
    name: 'nis-vision-agent', 
    version: '4.0.0', 
    description: 'YOLO + WALDO vision processing agent',
    downloads: 1234,
    stars: 45,
    installed: true
  },
  { 
    name: 'nis-robotics-agent', 
    version: '4.0.0', 
    description: 'TMR + Inverse Kinematics motor control',
    downloads: 987,
    stars: 38,
    installed: true
  },
  { 
    name: 'nis-voice-agent', 
    version: '3.2.0', 
    description: 'Multi-speaker voice synthesis',
    downloads: 756,
    stars: 29,
    installed: false
  },
  { 
    name: 'nis-memory-enhanced', 
    version: '4.0.0', 
    description: 'Persistent conversation intelligence',
    downloads: 543,
    stars: 22,
    installed: true
  },
  { 
    name: 'nis-physics-validator', 
    version: '2.1.0', 
    description: 'PINN physics validation module',
    downloads: 321,
    stars: 15,
    installed: false
  },
]

export default function NeuroStorePage() {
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
          <Input placeholder="Search packages..." className="pl-10" />
        </div>
        <Button variant="outline">Filters</Button>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Packages</CardTitle>
            <Package className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">127</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Installed</CardTitle>
            <Download className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-500">3</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Updates Available</CardTitle>
            <Package className="h-4 w-4 text-yellow-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-yellow-500">1</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Downloads</CardTitle>
            <Download className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">12.4K</div>
          </CardContent>
        </Card>
      </div>

      <div className="space-y-4">
        <h3 className="text-lg font-semibold">Available Packages</h3>
        {packages.map((pkg) => (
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
              <Button variant={pkg.installed ? "outline" : "default"}>
                {pkg.installed ? "Uninstall" : "Install"}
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
