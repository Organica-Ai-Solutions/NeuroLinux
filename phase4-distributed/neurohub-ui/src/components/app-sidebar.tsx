"use client"

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"
import { 
  LayoutDashboard, 
  Bot, 
  Server, 
  Activity, 
  Settings, 
  Terminal,
  Cpu,
  Network,
  Package,
  Shield,
  Brain,
  Cable,
  Camera,
  Wrench,
  Sparkles,
  Atom,
  Key,
  MessageSquare,
  Mic,
  Gamepad2,
  Zap,
  Radio,
  Gauge,
  AlertTriangle,
  Book,
  FlaskConical,
  MonitorSpeaker,
  Target,
  TrendingUp
} from "lucide-react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Badge } from "@/components/ui/badge"

const mainNavItems = [
  { title: "Dashboard", url: "/", icon: LayoutDashboard },
  { title: "Trading Systems", url: "/trading", icon: TrendingUp, badge: "NEW" },
  { title: "Cosmos Cookoff", url: "/cosmos", icon: FlaskConical, badge: "H100" },
  { title: "Autonomy Engine", url: "/autonomy", icon: Target, badge: "NEW" },
  { title: "xArm Control", url: "/arm", icon: Bot, badge: "LIVE" },
  { title: "Chat", url: "/chat", icon: MessageSquare },
  { title: "Voice Control", url: "/voice", icon: Mic, badge: "NEW" },
  { title: "Robotics", url: "/robotics", icon: Gamepad2, badge: "NEW" },
  { title: "Agents", url: "/agents", icon: Bot },
  { title: "Devices", url: "/devices", icon: Server },
  { title: "CAN Bus", url: "/can", icon: Cable },
  { title: "Camera", url: "/camera", icon: Camera },
  { title: "Sensors", url: "/sensors", icon: Gauge, badge: "NEW" },
  { title: "Telemetry", url: "/telemetry", icon: Activity },
]

const systemNavItems = [
  { title: "AI Integration", url: "/ai", icon: Brain, badge: "NEW" },
  { title: "H100 Monitor", url: "/h100", icon: MonitorSpeaker, badge: "GPU" },
  { title: "NeuroKernel", url: "/neurokernel", icon: Cpu },
  { title: "NeuroGrid", url: "/neurogrid", icon: Network },
  { title: "NeuroStore", url: "/neurostore", icon: Package },
  { title: "BitNet Models", url: "/models", icon: Sparkles },
  { title: "Cognitive AI", url: "/cognitive", icon: Atom },
]

const toolsNavItems = [
  { title: "Automation", url: "/automation", icon: Zap, badge: "NEW" },
  { title: "Safety", url: "/safety", icon: AlertTriangle, badge: "NEW" },
  { title: "Fleet", url: "/fleet", icon: Radio, badge: "NEW" },
  { title: "Docs", url: "/docs", icon: Book, badge: "NEW" },
  { title: "Terminal", url: "/terminal", icon: Terminal },
  { title: "MCP Tools", url: "/tools", icon: Wrench },
  { title: "API Keys", url: "/settings/keys", icon: Key },
  { title: "Security", url: "/security", icon: Shield },
  { title: "Settings", url: "/settings", icon: Settings },
]

export function AppSidebar() {
  const pathname = usePathname()

  return (
    <Sidebar>
      <SidebarHeader className="border-b border-sidebar-border">
        <div className="flex items-center gap-2 px-4 py-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <Brain className="h-5 w-5" />
          </div>
          <div className="flex flex-col">
            <span className="text-sm font-semibold">NeuroLinux</span>
            <span className="text-xs text-muted-foreground">NIS Protocol v4.0</span>
          </div>
        </div>
      </SidebarHeader>
      
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>Main</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {mainNavItems.map((item) => (
                <SidebarMenuItem key={item.title}>
                  <SidebarMenuButton asChild isActive={pathname === item.url}>
                    <Link href={item.url}>
                      <item.icon className="h-4 w-4" />
                      <span>{item.title}</span>
                      {item.badge && (
                        <Badge variant="secondary" className="ml-auto text-xs">
                          {item.badge}
                        </Badge>
                      )}
                    </Link>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>

        <SidebarGroup>
          <SidebarGroupLabel>System</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {systemNavItems.map((item) => (
                <SidebarMenuItem key={item.title}>
                  <SidebarMenuButton asChild isActive={pathname === item.url}>
                    <Link href={item.url}>
                      <item.icon className="h-4 w-4" />
                      <span>{item.title}</span>
                      {item.badge && (
                        <Badge variant="secondary" className="ml-auto text-xs">
                          {item.badge}
                        </Badge>
                      )}
                    </Link>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>

        <SidebarGroup>
          <SidebarGroupLabel>Tools</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {toolsNavItems.map((item) => (
                <SidebarMenuItem key={item.title}>
                  <SidebarMenuButton asChild isActive={pathname === item.url}>
                    <Link href={item.url}>
                      <item.icon className="h-4 w-4" />
                      <span>{item.title}</span>
                      {item.badge && (
                        <Badge variant="secondary" className="ml-auto text-xs">
                          {item.badge}
                        </Badge>
                      )}
                    </Link>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter className="border-t border-sidebar-border">
        <div className="flex items-center gap-2 px-4 py-3">
          <div className="h-2 w-2 rounded-full bg-green-500" />
          <span className="text-xs text-muted-foreground">System Online</span>
        </div>
      </SidebarFooter>
    </Sidebar>
  )
}
