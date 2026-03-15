    # ══════════════════════════════════════════════════════════════════════════
    # TAB 3: NIS Chat  (Claude CLI style)
    # ══════════════════════════════════════════════════════════════════════════
    def draw_chat(self,y0):
        h,w=self.scr.getmaxyx()
        self.put(y0,2,"NIS CHAT  ·  OpenClaw-powered NIS Protocol  ·  CPU mode",self.attr(P_CYAN,bold=True))
        oc_ok=self.oc_status.get("capabilities",{}).get("nis_chat",False)
        self.put(y0,w-14,"● LIVE" if oc_ok else "○ offline",self.attr(P_GREEN if oc_ok else P_RED,bold=True))
        self.hline(y0+1)
        rendered=[]
        for msg in self.chat_msgs:
            role=msg["role"]; text=msg["text"]; meta=msg.get("meta","")
            if role=="user":
                rendered.append((f"  you ›  {text}",P_CYAN,True))
            elif role=="nis":
                rendered.append((f"  NIS ›  {meta}" if meta else "  NIS ›",P_GREEN,True))
                for line in wrap_lines(text,w-10,indent=9): rendered.append((line,P_WHITE,False))
                rendered.append(("",P_WHITE,False))
            elif role=="system":
                for line in wrap_lines(text,w-6,indent=2): rendered.append((f"  {line}",P_YELLOW,False))
                rendered.append(("",P_WHITE,False))
            elif role=="error":
                rendered.append((f"  ERR ›  {text}",P_RED,True)); rendered.append(("",P_WHITE,False))
            elif role=="cmd":
                rendered.append((f"  cmd ›  {text}",P_MAGENTA,True))
        viewport_h=h-y0-5; total=len(rendered)
        scroll=min(self.chat_scroll,max(0,total-viewport_h))
        start=max(0,total-viewport_h-scroll); shown=rendered[start:start+viewport_h]
        for i,(line,color,bold) in enumerate(shown): self.put(y0+2+i,0,line[:w-1],self.attr(color,bold=bold))
        if total>viewport_h:
            pct=int((start/max(1,total-viewport_h))*100); self.put(y0+2,w-8,f"[{pct:3d}%]",self.attr(P_DIM))
        self.hline(h-4)
        if self.chat_busy:
            self.put(h-3,2,"  ⟳  NIS Protocol thinking...",self.attr(P_YELLOW,bold=True))
        else:
            self.put(h-3,2,"  ›  ",self.attr(P_CYAN,bold=True))
            self.put(h-3,7,(self.chat_input or "")+"█",self.attr(P_WHITE))
        self.put(h-2,2,"Enter:send  Esc:clear  ↑↓:scroll  /arm wave  /cosmos <task>  /skills  /status  /help",self.attr(P_WHITE))

    # ══════════════════════════════════════════════════════════════════════════
    # TAB 4: OpenClaw bridge
    # ══════════════════════════════════════════════════════════════════════════
    def draw_openclaw(self,y0):
        h,w=self.scr.getmaxyx()
        self.put(y0,2,"OPENCLAW BRIDGE  ·  NIS Protocol as OpenClaw Agent",self.attr(P_CYAN,bold=True))
        self.hline(y0+1)
        caps=self.oc_status.get("capabilities",{}); skills_n=self.oc_status.get("skills_loaded",0)
        ver=self.oc_status.get("bridge_version","?")
        self.put(y0+2,2,f"Bridge v{ver}  Skills: {skills_n}  Endpoint: {NIS_URL}/openclaw/",self.attr(P_WHITE))
        bx=2
        for key,label in [("nis_chat","NIS Chat"),("nis_xarm","xArm"),("nis_cosmos_plan","Cosmos"),("nis_skills","Skills")]:
            ok=caps.get(key,False); badge=f" {'✓' if ok else '○'} {label} "
            self.put(y0+3,bx,badge,self.attr(P_GREEN if ok else P_RED)); bx+=len(badge)+1
        self.hline(y0+5)
        self.put(y0+6,2,"QUICK INVOKE  [↑↓] select  [Enter] run  [R] refresh status",self.attr(P_CYAN,bold=True))
        for i,(label,tool,_) in enumerate(self.OC_QUICK):
            sel=(i==self.oc_quick_sel)
            self.put(y0+7+i,2,f"  {'▶' if sel else ' '} {label:<36} tool={tool}",
                self.attr(P_CYAN if sel else P_WHITE,bold=sel,reverse=sel))
        result_y=y0+7+len(self.OC_QUICK)+1; self.hline(result_y-1)
        if self.oc_busy:
            self.put(result_y,2,"⟳ Invoking OpenClaw bridge...",self.attr(P_YELLOW,bold=True))
        elif self.oc_result:
            r=self.oc_result; status=r.get("status","?"); tool=r.get("tool","?")
            self.put(result_y,2,f"Result [{tool}]  status={status}",self.attr(P_GREEN if status=="ok" else P_RED,bold=True))
            lines=json.dumps(r.get("result",{}),indent=2).split("\n")
            for i,line in enumerate(lines[:6]): self.put(result_y+1+i,4,line[:w-6],self.attr(P_WHITE))
        else:
            self.put(result_y,2,"Select an action above and press Enter to invoke the NIS bridge.",self.attr(P_WHITE))
        self.put(h-2,2,"↑↓:select  Enter:invoke  R:refresh  — POST /openclaw/invoke",self.attr(P_WHITE))

    # ══════════════════════════════════════════════════════════════════════════
    # TAB 5: Services
    # ══════════════════════════════════════════════════════════════════════════
    def draw_services(self,y0):
        h,w=self.scr.getmaxyx()
        self.put(y0,2,"SERVICES",self.attr(P_CYAN,bold=True))
        SVCS=[("neurolinux-agent",":8085","xArm 1S control + /system metrics"),
              ("nis-protocol",":8000","AI router, cookoff, OpenClaw bridge, arm proxy"),
              ("neurohub-ui",":3000","Next.js web dashboard"),
              ("neurostore",":8006","Package & skill store")]
        sys_svc=self.sys_data.get("services",{})
        for i,(svc,port,desc) in enumerate(SVCS):
            status=sys_svc.get(svc,"unknown")
            color=P_GREEN if status=="active" else P_YELLOW if status=="activating" else P_RED
            self.put(y0+2+i*3,2,f"{'●' if status=='active' else '○'} {svc:<28} {port}  {status}",self.attr(color,bold=True))
            self.put(y0+3+i*3,4,desc,self.attr(P_WHITE))
        self.hline(y0+2+len(SVCS)*3)
        self.put(y0+3+len(SVCS)*3,2,"H100 relay → 192.168.1.160:8101-8104",self.attr(P_CYAN))
        cs=self.cookoff_st.get("h100_services",{})
        for i,(svc,info) in enumerate(cs.items()):
            ok=info.get("healthy",False)
            self.put(y0+4+len(SVCS)*3+i,4,f"{'●' if ok else '○'} {svc:<14} {'online' if ok else 'offline'}",
                self.attr(P_GREEN if ok else P_RED))

    # ══════════════════════════════════════════════════════════════════════════
    # TAB 6: Logs
    # ══════════════════════════════════════════════════════════════════════════
    def draw_logs(self,y0):
        h,w=self.scr.getmaxyx()
        self.put(y0,2,f"LOGS — {self.log_service}   [Tab] switch  [R] reload  [↑↓] scroll",self.attr(P_CYAN,bold=True))
        sx=2
        for svc in self.LOG_SVCS:
            label=f" {svc} "; sel=(svc==self.log_service)
            self.put(y0+1,sx,label,self.attr(P_MAGENTA,bold=True,reverse=True) if sel else self.attr(P_WHITE))
            sx+=len(label)+1
        self.hline(y0+2)
        lines=self.log_lines; visible=max(1,h-y0-6)
        start=max(0,len(lines)-visible-self.log_scroll); shown=lines[start:start+visible]
        for i,line in enumerate(shown):
            color=P_RED if any(k in line for k in ("ERROR","FAIL","error","critical")) else \
                  P_YELLOW if any(k in line for k in ("WARN","WARNING","warn")) else \
                  P_GREEN if any(k in line for k in ("INFO","OK","ready","started")) else P_WHITE
            self.put(y0+3+i,2,line[:w-4],self.attr(color))

    # ══════════════════════════════════════════════════════════════════════════
    # TAB 7: System
    # ══════════════════════════════════════════════════════════════════════════
    def draw_system(self,y0):
        h,w=self.scr.getmaxyx(); d=self.sys_data
        self.put(y0,2,"SYSTEM INFORMATION",self.attr(P_CYAN,bold=True))
        rows=[("Hostname",d.get("hostname","--")),("OS",d.get("os","--")),
              ("Kernel",d.get("kernel","--")),("CPU",f"{d.get('cpu_pct','--')}%"),
              ("Memory",f"{d.get('mem_pct','--')}%  ({d.get('mem_used_gb','--')}GB / {d.get('mem_total_gb','--')}GB)"),
              ("Disk",f"{d.get('disk_pct','--')}%"),("Temp",f"{d.get('temp_c','--')}°C"),
              ("Uptime",d.get("uptime","--"))]
        for i,(k,v) in enumerate(rows): self.put(y0+2+i,4,f"{k:<14} {v}",self.attr(P_WHITE))
        self.hline(y0+11)
        self.put(y0+12,2,"API ENDPOINTS",self.attr(P_CYAN,bold=True))
        endpoints=[("NIS Protocol",f"{NIS_URL}","/health  /cookoff/*  /arm/*  /cosmos/*  /openclaw/*"),
                   ("Agent API",f"{AGENT_URL}","/health  /system  /arm/*"),
                   ("NeuroHub UI","http://localhost:3000","Web dashboard"),
                   ("NeuroStore","http://localhost:8006","Package manager"),
                   ("H100 Relay","→192.168.1.160:8101-8104","Cosmos Reason2/Predict2/Transfer/Orch")]
        for i,(name,url,hint) in enumerate(endpoints):
            self.put(y0+13+i*2,2,f"{name:<20} {url}",self.attr(P_WHITE,bold=True))
            self.put(y0+14+i*2,4,hint,self.attr(P_WHITE))

    # ══════════════════════════════════════════════════════════════════════════
    # Draw dispatch
    # ══════════════════════════════════════════════════════════════════════════
    def draw(self):
        try:
            self.scr.erase(); h,w=self.scr.getmaxyx()
            if h<22 or w<70:
                self.put(0,0,f"Terminal too small ({w}x{h}) — need 70x22 minimum"); self.scr.refresh(); return
            self.draw_header(); y0=3
            if   self.tab==0: self.draw_dashboard(y0)
            elif self.tab==1: self.draw_xarm(y0)
            elif self.tab==2: self.draw_cosmos(y0)
            elif self.tab==3: self.draw_chat(y0)
            elif self.tab==4: self.draw_openclaw(y0)
            elif self.tab==5: self.draw_services(y0)
            elif self.tab==6: self.draw_logs(y0)
            elif self.tab==7: self.draw_system(y0)
            FOOTER={
                0:["1-8: tabs","Q: quit","Auto-refresh: 5s"],
                1:["↑↓: select","Enter: execute","Q: quit"],
                2:["←→: demo","D: load","X: toggle arm","Enter: run","Q: quit"],
                3:["Type: chat","Enter: send","Esc: clear","↑↓: scroll","Q: quit"],
                4:["↑↓: select","Enter: invoke","R: refresh","Q: quit"],
                5:["Q: quit"],
                6:["Tab: switch","R: reload","↑↓: scroll","Q: quit"],
                7:["Q: quit"],
            }
            self.draw_footer(FOOTER.get(self.tab,["Q: quit"]))
            self.scr.refresh()
        except curses.error: pass

    # ══════════════════════════════════════════════════════════════════════════
    # Input handling
    # ══════════════════════════════════════════════════════════════════════════
    def handle_input(self):
        try: key=self.scr.getch()
        except curses.error: return
        if key==-1: return
        if ord('1')<=key<=ord('8'): self.tab=key-ord('1'); return
        if key in (ord('q'),ord('Q')): self.running=False; return
        if   self.tab==1: self._input_xarm(key)
        elif self.tab==2: self._input_cosmos(key)
        elif self.tab==3: self._input_chat(key)
        elif self.tab==4: self._input_openclaw(key)
        elif self.tab==6: self._input_logs(key)

    def _input_xarm(self,key):
        if key==curses.KEY_UP: self.arm_sel=(self.arm_sel-1)%len(self.ARM_CMDS)
        elif key==curses.KEY_DOWN: self.arm_sel=(self.arm_sel+1)%len(self.ARM_CMDS)
        elif key in (curses.KEY_ENTER,10,13):
            _,endpoint=self.ARM_CMDS[self.arm_sel]
            threading.Thread(target=self._exec_arm,args=(endpoint,),daemon=True).start()

    def _exec_arm(self,endpoint):
        self.arm_result=f"⟳ Sending {endpoint}..."
        r=http_post(f"{AGENT_URL}{endpoint}",{},timeout=20)
        if r and "error" not in r:
            ok=r.get("ok",True); sim=r.get("simulation",False)
            self.arm_result=f"{'OK' if ok else 'FAIL'} [{'PHYSICAL' if not sim else 'SIM'}] — {endpoint}"
        else:
            self.arm_result=f"Error: {(r or {}).get('error','no response')}"

    def _input_cosmos(self,key):
        if key==curses.KEY_LEFT: self.cosmos_demo_sel=(self.cosmos_demo_sel-1)%len(self.COSMOS_DEMOS)
        elif key==curses.KEY_RIGHT: self.cosmos_demo_sel=(self.cosmos_demo_sel+1)%len(self.COSMOS_DEMOS)
        elif key in (ord('d'),ord('D')): self.cosmos_input=self.COSMOS_DEMOS[self.cosmos_demo_sel]
        elif key in (ord('x'),ord('X')): self.cosmos_execute=not self.cosmos_execute
        elif key in (curses.KEY_ENTER,10,13):
            if self.cosmos_input.strip() and not self.cosmos_running:
                cmd=self.cosmos_input.strip(); self.cosmos_input=""
                threading.Thread(target=self._run_cosmos,args=(cmd,),daemon=True).start()
        elif key in (curses.KEY_BACKSPACE,127): self.cosmos_input=self.cosmos_input[:-1]
        elif 32<=key<=126: self.cosmos_input+=chr(key)

    def _run_cosmos(self,cmd):
        self.cosmos_running=True; self.cosmos_result=None
        r=http_post(f"{NIS_URL}/cookoff/execute",{"command":cmd,"execute_arm":self.cosmos_execute,"simulation":False},timeout=90)
        if r and "error" not in r: self.cosmos_result=r
        else:
            r2=http_post(f"{NIS_URL}/cookoff/robot-plan",{"query":cmd,"robot_state":{}},timeout=45)
            self.cosmos_result=r2
        self.cosmos_running=False

    def _input_chat(self,key):
        if key in (curses.KEY_ENTER,10,13):
            msg=self.chat_input.strip()
            if msg:
                self.chat_input=""
                if msg.startswith("/"):
                    threading.Thread(target=self._handle_slash,args=(msg,),daemon=True).start()
                else:
                    self._chat_add("user",msg)
                    threading.Thread(target=self._send_chat,args=(msg,),daemon=True).start()
        elif key==27: self.chat_input=""
        elif key==curses.KEY_UP: self.chat_scroll=min(self.chat_scroll+3,999)
        elif key==curses.KEY_DOWN: self.chat_scroll=max(0,self.chat_scroll-3)
        elif key in (curses.KEY_BACKSPACE,127): self.chat_input=self.chat_input[:-1]
        elif 32<=key<=126: self.chat_input+=chr(key)

    def _handle_slash(self,msg):
        """Handle /slash commands in NIS Chat."""
        parts=msg.strip().split(None,2); cmd=parts[0].lower()
        self._chat_add("cmd",msg)
        if cmd=="/help":
            self._chat_add("system",
                "/arm <cmd>      — send arm command (wave, home, pick, place, open, close, stop)\n"
                "/cosmos <task>  — run Cosmos Reason2 plan via H100\n"
                "/skills         — list all NIS Protocol skills\n"
                "/status         — show system + H100 status\n"
                "/clear          — clear chat history\n"
                "/help           — show this help")
        elif cmd=="/clear":
            self.chat_msgs=[]
            self._chat_add("system","Chat cleared.")
        elif cmd=="/status":
            self.chat_busy=True
            cs=http_get(f"{NIS_URL}/cookoff/status",timeout=5) or {}
            a=http_get(f"{AGENT_URL}/health",timeout=3) or {}
            sim=a.get("xarm_simulation",True)
            h100=cs.get("h100_services",{})
            lines=[f"xArm: {'PHYSICAL' if not sim else 'SIM'}  {a.get('xarm_port','--')}"]
            for k,v in h100.items():
                ok=v.get("healthy",False)
                lines.append(f"H100 {k}: {'● LIVE' if ok else '○ offline'}")
            self._chat_add("nis","\n".join(lines),meta="system status")
            self.chat_busy=False
        elif cmd=="/arm":
            arm_cmd=" ".join(parts[1:]) if len(parts)>1 else "status"
            self.chat_busy=True
            r=http_post(f"{NIS_URL}/openclaw/invoke",{"tool":"nis_xarm","args":{"command":arm_cmd}},timeout=20)
            if r and r.get("status")=="ok":
                result=r.get("result",{})
                text=result.get("result",{}).get("result",str(result))
                self._chat_add("nis",str(text),meta=f"xArm/{arm_cmd}")
            else:
                self._chat_add("error",f"arm error: {(r or {}).get('detail','no response')}")
            self.chat_busy=False
        elif cmd=="/cosmos":
            task=" ".join(parts[1:]) if len(parts)>1 else ""
            if not task:
                self._chat_add("error","Usage: /cosmos <task description>"); return
            self.chat_busy=True
            r=http_post(f"{NIS_URL}/openclaw/invoke",{"tool":"nis_cosmos_plan","args":{"query":task}},timeout=60)
            if r and r.get("status")=="ok":
                result=r.get("result",{})
                actions=result.get("action_recommendations",[])
                conf=result.get("combined_confidence",0)
                text=f"Confidence: {conf*100:.0f}%\nActions:\n"+" \n".join(f"  {i+1}. {a}" for i,a in enumerate(actions))
                self._chat_add("nis",text,meta=f"cosmos/{task[:30]}")
            else:
                self._chat_add("error",f"cosmos error: {(r or {}).get('detail','no response')}")
            self.chat_busy=False
        elif cmd=="/skills":
            self.chat_busy=True
            r=http_post(f"{NIS_URL}/openclaw/invoke",{"tool":"nis_skills","args":{}},timeout=10)
            if r and r.get("status")=="ok":
                skills=r.get("result",{}).get("skills",[])
                count=r.get("result",{}).get("count",0)
                text=f"{count} skills loaded:\n"+" \n".join(f"  • {s['name']}: {s['description'][:60]}" for s in skills[:15])
                self._chat_add("nis",text,meta="skills list")
            else:
                self._chat_add("error","skills fetch failed")
            self.chat_busy=False
        else:
            self._chat_add("error",f"Unknown command: {cmd}  (try /help)")

    def _send_chat(self,msg):
        """Send free-text message via NIS Protocol OpenClaw bridge."""
        self.chat_busy=True
        r=http_post(f"{NIS_URL}/openclaw/invoke",{"tool":"nis_chat","args":{"message":msg}},timeout=30)
        if r and r.get("status")=="ok":
            result=r.get("result",{})
            response=result.get("response","(no response)")
            model=result.get("model","cpu")
            self._chat_add("nis",response,meta=model)
        else:
            # fallback to /chat endpoint
            r2=http_post(f"{NIS_URL}/chat",{"message":msg},timeout=25)
            if r2 and "error" not in r2:
                self._chat_add("nis",r2.get("response",str(r2)),meta="nis/chat")
            else:
                self._chat_add("error",f"Chat error: {(r2 or {}).get('error','no response')}")
        self.chat_busy=False

    def _input_openclaw(self,key):
        if key==curses.KEY_UP: self.oc_quick_sel=max(0,self.oc_quick_sel-1)
        elif key==curses.KEY_DOWN: self.oc_quick_sel=min(len(self.OC_QUICK)-1,self.oc_quick_sel+1)
        elif key in (curses.KEY_ENTER,10,13):
            if not self.oc_busy:
                label,tool,args=self.OC_QUICK[self.oc_quick_sel]
                threading.Thread(target=self._run_oc_invoke,args=(tool,args),daemon=True).start()
        elif key in (ord('r'),ord('R')):
            self.oc_status=http_get(f"{NIS_URL}/openclaw/status",timeout=4) or {}

    def _run_oc_invoke(self,tool,args):
        self.oc_busy=True; self.oc_result=None
        r=http_post(f"{NIS_URL}/openclaw/invoke",{"tool":tool,"args":args},timeout=30)
        self.oc_result=r or {"status":"error","tool":tool,"result":{"error":"no response"}}
        self.oc_busy=False

    def _input_logs(self,key):
        if key==9:
            idx=self.LOG_SVCS.index(self.log_service) if self.log_service in self.LOG_SVCS else 0
            self.log_service=self.LOG_SVCS[(idx+1)%len(self.LOG_SVCS)]; self._reload_logs()
        elif key in (ord('r'),ord('R')): self._reload_logs()
        elif key==curses.KEY_UP: self.log_scroll=min(self.log_scroll+3,max(0,len(self.log_lines)-5))
        elif key==curses.KEY_DOWN: self.log_scroll=max(0,self.log_scroll-3)

    def run(self):
        while self.running:
            self.draw(); self.handle_input()
        self._stop.set()


if __name__=="__main__":
    import curses
    curses.wrapper(lambda s: NeuroLinuxPanel(s).run())
