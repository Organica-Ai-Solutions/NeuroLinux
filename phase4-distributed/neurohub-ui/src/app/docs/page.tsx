"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ScrollArea } from "@/components/ui/scroll-area"
import { 
  Book, Terminal, Cpu, MessageSquare, 
  Gamepad2, Mic, Zap, Shield, Radio
} from "lucide-react"

export default function DocsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Documentation</h2>
        <p className="text-muted-foreground">User manual, API reference, and guides</p>
      </div>

      <Tabs defaultValue="quickstart" className="space-y-4">
        <TabsList className="flex-wrap">
          <TabsTrigger value="quickstart">Quick Start</TabsTrigger>
          <TabsTrigger value="chat">Chat Commands</TabsTrigger>
          <TabsTrigger value="api">API Reference</TabsTrigger>
          <TabsTrigger value="robotics">Robotics</TabsTrigger>
          <TabsTrigger value="safety">Safety</TabsTrigger>
        </TabsList>

        <TabsContent value="quickstart">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Book className="h-5 w-5" />
                Quick Start Guide
              </CardTitle>
              <CardDescription>Get started with NeuroLinux in 5 minutes</CardDescription>
            </CardHeader>
            <CardContent className="prose prose-sm dark:prose-invert max-w-none">
              <h3>1. Connect to Your Device</h3>
              <p>Access the NeuroHub UI at <code>http://NeuroLinux.local:3000</code> or use the device&apos;s IP address.</p>
              
              <h3>2. Check System Status</h3>
              <p>The Dashboard shows real-time system health including CPU, memory, temperature, and connected hardware.</p>
              
              <h3>3. Control via Chat</h3>
              <p>Use the Chat page or Voice Control to send natural language commands:</p>
              <ul>
                <li><code>status</code> - Check system health</li>
                <li><code>help</code> - List all available commands</li>
                <li><code>move forward</code> - Control motors</li>
                <li><code>take snapshot</code> - Capture camera image</li>
              </ul>

              <h3>4. Connect Hardware</h3>
              <p>For robotics control, connect the CAN bus:</p>
              <ul>
                <li>Go to CAN Bus page or type <code>connect can</code></li>
                <li>Verify connection with <code>can status</code></li>
              </ul>

              <h3>5. Safety First</h3>
              <p>Always know where the Emergency Stop is:</p>
              <ul>
                <li>Type <code>emergency stop</code> or <code>e-stop</code></li>
                <li>Use the red E-STOP button on the Safety page</li>
                <li>Enable watchdog timer for automatic safety</li>
              </ul>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="chat">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <MessageSquare className="h-5 w-5" />
                Chat Commands Reference
              </CardTitle>
              <CardDescription>All available natural language commands</CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[500px]">
                <div className="space-y-6">
                  <div>
                    <h4 className="font-semibold flex items-center gap-2 mb-3">
                      <Cpu className="h-4 w-4" />
                      System Control
                    </h4>
                    <div className="grid gap-2 text-sm">
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>status</code>
                        <span className="text-muted-foreground">System health overview</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>list services</code>
                        <span className="text-muted-foreground">Show running services</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>restart [service]</code>
                        <span className="text-muted-foreground">Restart a service</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>docker status</code>
                        <span className="text-muted-foreground">List Docker containers</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>logs [service]</code>
                        <span className="text-muted-foreground">View service logs</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>temperature</code>
                        <span className="text-muted-foreground">CPU temperature</span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <h4 className="font-semibold flex items-center gap-2 mb-3">
                      <Gamepad2 className="h-4 w-4" />
                      Robotics & Motors
                    </h4>
                    <div className="grid gap-2 text-sm">
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>move forward/backward</code>
                        <span className="text-muted-foreground">Drive direction</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>turn left/right</code>
                        <span className="text-muted-foreground">Rotate robot</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>motor stop</code>
                        <span className="text-muted-foreground">Stop all motors</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>set speed [0-255]</code>
                        <span className="text-muted-foreground">Adjust motor speed</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>arm position [x] [y] [z]</code>
                        <span className="text-muted-foreground">Move robot arm</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>open/close gripper</code>
                        <span className="text-muted-foreground">Control gripper</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>emergency stop</code>
                        <span className="text-muted-foreground">🛑 Immediate stop</span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <h4 className="font-semibold flex items-center gap-2 mb-3">
                      CAN Bus
                    </h4>
                    <div className="grid gap-2 text-sm">
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>can status</code>
                        <span className="text-muted-foreground">Connection status</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>connect can</code>
                        <span className="text-muted-foreground">Connect to CAN bus</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>send can [id] [hex]</code>
                        <span className="text-muted-foreground">Send CAN message</span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <h4 className="font-semibold flex items-center gap-2 mb-3">
                      Camera
                    </h4>
                    <div className="grid gap-2 text-sm">
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>camera status</code>
                        <span className="text-muted-foreground">Check camera</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>take snapshot</code>
                        <span className="text-muted-foreground">Capture image</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>start stream</code>
                        <span className="text-muted-foreground">Begin video stream</span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <h4 className="font-semibold flex items-center gap-2 mb-3">
                      AI & Automation
                    </h4>
                    <div className="grid gap-2 text-sm">
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>ask ai [question]</code>
                        <span className="text-muted-foreground">Query local AI</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>create task [desc]</code>
                        <span className="text-muted-foreground">Create autonomous task</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>list tasks</code>
                        <span className="text-muted-foreground">Show active tasks</span>
                      </div>
                      <div className="flex justify-between p-2 bg-muted rounded">
                        <code>run automation [name]</code>
                        <span className="text-muted-foreground">Execute automation</span>
                      </div>
                    </div>
                  </div>
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="api">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Terminal className="h-5 w-5" />
                API Reference
              </CardTitle>
              <CardDescription>REST API endpoints</CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[500px]">
                <div className="space-y-4 text-sm">
                  <div className="p-4 border rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <Badge>POST</Badge>
                      <code>/v4/agentic/command</code>
                    </div>
                    <p className="text-muted-foreground mb-2">Send natural language command</p>
                    <pre className="bg-muted p-2 rounded text-xs">
{`curl -X POST "http://NeuroLinux.local:8080/v4/agentic/command?message=status"`}
                    </pre>
                  </div>

                  <div className="p-4 border rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <Badge variant="secondary">GET</Badge>
                      <code>/health</code>
                    </div>
                    <p className="text-muted-foreground mb-2">System health check</p>
                    <pre className="bg-muted p-2 rounded text-xs">
{`curl "http://NeuroLinux.local:8080/health"`}
                    </pre>
                  </div>

                  <div className="p-4 border rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <Badge variant="secondary">GET</Badge>
                      <code>/v4/dashboard</code>
                    </div>
                    <p className="text-muted-foreground mb-2">Dashboard data (metrics, agents, devices)</p>
                  </div>

                  <div className="p-4 border rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <Badge>POST</Badge>
                      <code>/v4/can/send</code>
                    </div>
                    <p className="text-muted-foreground mb-2">Send CAN message</p>
                    <pre className="bg-muted p-2 rounded text-xs">
{`curl -X POST "http://NeuroLinux.local:8080/v4/can/send?msg_id=512&data=01FF0064"`}
                    </pre>
                  </div>

                  <div className="p-4 border rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <Badge variant="secondary">GET</Badge>
                      <code>/v4/camera/stream</code>
                    </div>
                    <p className="text-muted-foreground mb-2">MJPEG camera stream</p>
                  </div>

                  <div className="p-4 border rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <Badge variant="secondary">GET</Badge>
                      <code>/v4/agents</code>
                    </div>
                    <p className="text-muted-foreground mb-2">List registered agents</p>
                  </div>
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="robotics">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Gamepad2 className="h-5 w-5" />
                Robotics Guide
              </CardTitle>
              <CardDescription>Hardware setup and control</CardDescription>
            </CardHeader>
            <CardContent className="prose prose-sm dark:prose-invert max-w-none">
              <h3>CAN Bus Setup</h3>
              <p>NeuroLinux uses CAN bus for motor control via an Arduino MCP2515 bridge.</p>
              
              <h4>Hardware Requirements</h4>
              <ul>
                <li>Arduino Uno/Nano with MCP2515 CAN module</li>
                <li>USB connection to Raspberry Pi</li>
                <li>CAN-compatible motor controllers</li>
              </ul>

              <h4>CAN Message IDs</h4>
              <table className="text-sm">
                <thead>
                  <tr><th>ID</th><th>Function</th></tr>
                </thead>
                <tbody>
                  <tr><td><code>0x000</code></td><td>Emergency Stop</td></tr>
                  <tr><td><code>0x100</code></td><td>Heartbeat</td></tr>
                  <tr><td><code>0x200</code></td><td>Motor Command</td></tr>
                  <tr><td><code>0x220</code></td><td>Arm Position</td></tr>
                  <tr><td><code>0x230</code></td><td>Speed Setting</td></tr>
                  <tr><td><code>0x240</code></td><td>Gripper Control</td></tr>
                </tbody>
              </table>

              <h3>Motor Control Protocol</h3>
              <p>Motor commands use ID 0x200 with 4 data bytes:</p>
              <ul>
                <li>Byte 0: Direction (0=stop, 1=forward, 2=backward, 3=left, 4=right)</li>
                <li>Byte 1: Speed (0-255)</li>
                <li>Bytes 2-3: Reserved</li>
              </ul>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="safety">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Shield className="h-5 w-5" />
                Safety Guidelines
              </CardTitle>
              <CardDescription>Important safety information</CardDescription>
            </CardHeader>
            <CardContent className="prose prose-sm dark:prose-invert max-w-none">
              <h3>⚠️ Emergency Stop</h3>
              <p>Always know how to stop the robot immediately:</p>
              <ul>
                <li>Voice: Say &quot;emergency stop&quot; or &quot;e-stop&quot;</li>
                <li>Chat: Type <code>emergency stop</code></li>
                <li>UI: Click the red E-STOP button on Safety page</li>
                <li>Hardware: Physical kill switch (if installed)</li>
              </ul>

              <h3>Watchdog Timer</h3>
              <p>Enable the watchdog timer to automatically stop motors if connection is lost:</p>
              <ul>
                <li>Go to Safety page</li>
                <li>Enable &quot;Watchdog Timer&quot;</li>
                <li>Set timeout (default: 5 seconds)</li>
              </ul>

              <h3>Collision Avoidance</h3>
              <p>When enabled, the robot will automatically stop when obstacles are detected within the safety threshold (30cm).</p>

              <h3>Speed Limits</h3>
              <p>Use the speed limiter to cap maximum motor speed during testing or in confined spaces.</p>

              <h3>Best Practices</h3>
              <ul>
                <li>Always test in a clear, open area first</li>
                <li>Keep the E-STOP command ready</li>
                <li>Enable watchdog timer for remote operation</li>
                <li>Start with low speed settings</li>
                <li>Never leave the robot unattended while motors are active</li>
              </ul>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
