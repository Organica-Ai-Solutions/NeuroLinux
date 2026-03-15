#!/usr/bin/env python3
"""NeuroLinux Control Panel v4.1 — Part 1 of 2"""
import curses, json, textwrap, threading, time, subprocess
from datetime import datetime
from urllib.request import urlopen, Request

AGENT_URL="http://localhost:8085"; NIS_URL="http://localhost:8000"; VERSION="4.1.0"
TABS=["Dashboard","xArm","Cosmos AI","NIS Chat","OpenClaw","Services","Logs","System"]
P_GREEN=1;P_RED=2;P_YELLOW=3;P_CYAN=4;P_MAGENTA=5;P_WHITE=6;P_BLUE=7;P_DIM=8

def http_get(url,timeout=3):
    try:
        with urlopen(url,timeout=timeout) as r: return json.loads(r.read())
    except: return None

def http_post(url,data=None,timeout=15):
    try:
        body=json.dumps(data or {}).encode()
        req=Request(url,data=body,headers={"Content-Type":"application/json"},method="POST")
        with urlopen(req,timeout=timeout) as r: return json.loads(r.read())
    except Exception as e: return {"error":str(e)}

def wrap_lines(text,width,indent=0):
    out=[]
    for para in str(text).split("\n"):
        if not para.strip(): out.append(""); continue
        wrapped=textwrap.wrap(para,max(1,width-indent)) or [""]
        for i,l in enumerate(wrapped): out.append((" "*indent if i>0 else "")+l)
    return out

class NeuroLinuxPanel:
    def __init__(self,stdscr):
        self.scr=stdscr; self.tab=0; self.running=True
        self.sys_data={}; self.arm_status={}; self.cookoff_st={}; self.oc_status={}
        # xArm
        self.arm_sel=0; self.arm_result=""
        self.ARM_CMDS=[("Home","/arm/home"),("Wave","/arm/wave"),("Pick Table","/arm/named/pick_table"),
            ("Place Left","/arm/named/place_left"),("Place Right","/arm/named/place_right"),
            ("Reach Fwd","/arm/named/reach_forward"),("Ready","/arm/named/ready"),
            ("Inspect","/arm/named/inspect"),("Grip Open","/arm/gripper/open"),
            ("Grip Close","/arm/gripper/close"),("Stop","/arm/stop")]
        # Cosmos
        self.cosmos_input=""; self.cosmos_result=None; self.cosmos_running=False
        self.cosmos_execute=True; self.cosmos_demo_sel=0
        self.COSMOS_DEMOS=["Wave hello to the audience","Pick up the red cube",
            "Place the cube in the green zone","Return home"]
        # NIS Chat
        self.chat_msgs=[]; self.chat_input=""; self.chat_busy=False; self.chat_scroll=0
        self._chat_add("system","NIS Protocol Chat  (CPU mode — no GPU required)\n"
            "Slash commands:  /arm <cmd>   /cosmos <task>   /skills   /status   /clear   /help")
        # OpenClaw
        self.oc_result=None; self.oc_busy=False; self.oc_quick_sel=0
        self.OC_QUICK=[
            ("Chat: Hello NIS","nis_chat",{"message":"Hello! What can you do?"}),
            ("xArm: Status","nis_xarm",{"command":"status"}),
            ("xArm: Wave","nis_xarm",{"command":"wave"}),
            ("xArm: Home","nis_xarm",{"command":"home"}),
            ("xArm: Grip Open","nis_xarm",{"command":"open"}),
            ("xArm: Grip Close","nis_xarm",{"command":"close"}),
            ("Cosmos: Pick cube","nis_cosmos_plan",{"query":"Pick up the red cube"}),
            ("Cosmos: Wave","nis_cosmos_plan",{"query":"Wave hello to the audience"}),
            ("Skills: List all","nis_skills",{})]
        # Logs
        self.log_lines=["Loading..."]; self.log_service="nis-protocol"; self.log_scroll=0
        self.LOG_SVCS=["nis-protocol","neurolinux-agent","neurohub-ui","neurostore"]
        self._stop=threading.Event()
        threading.Thread(target=self._bg_refresh,daemon=True).start()
        self._reload_logs()
        curses.start_color(); curses.use_default_colors()
        for pid,fg in [(P_GREEN,curses.COLOR_GREEN),(P_RED,curses.COLOR_RED),
            (P_YELLOW,curses.COLOR_YELLOW),(P_CYAN,curses.COLOR_CYAN),
            (P_MAGENTA,curses.COLOR_MAGENTA),(P_WHITE,curses.COLOR_WHITE),
            (P_BLUE,curses.COLOR_BLUE),(P_DIM,curses.COLOR_BLACK)]:
            curses.init_pair(pid,fg,-1)
        curses.curs_set(0); self.scr.timeout(120)

    def _chat_add(self,role,text,meta=""):
        self.chat_msgs.append({"role":role,"text":str(text),"meta":meta}); self.chat_scroll=0

    def _bg_refresh(self):
        while not self._stop.is_set():
            self.sys_data=http_get(f"{AGENT_URL}/system",timeout=3) or {}
            self.arm_status=http_get(f"{AGENT_URL}/health",timeout=3) or {}
            self.cookoff_st=http_get(f"{NIS_URL}/cookoff/status",timeout=5) or {}
            self.oc_status=http_get(f"{NIS_URL}/openclaw/status",timeout=4) or {}
            self._stop.wait(5)

    def _reload_logs(self):
        try:
            r=subprocess.run(["journalctl","-u",self.log_service,"-n","80",
                "--no-pager","--output=short"],capture_output=True,text=True,timeout=5)
            self.log_lines=r.stdout.splitlines() or ["No logs"]
        except Exception as e: self.log_lines=[f"Error: {e}"]
        self.log_scroll=0

    def attr(self,color=P_WHITE,bold=False,reverse=False):
        a=curses.color_pair(color)
        if bold: a|=curses.A_BOLD
        if reverse: a|=curses.A_REVERSE
        return a

    def put(self,y,x,text,attr=None):
        h,w=self.scr.getmaxyx()
        if y<0 or y>=h or x<0 or x>=w: return
        text=str(text)[:max(0,w-x-1)]
        try: self.scr.addstr(y,x,text,attr or curses.A_NORMAL)
        except curses.error: pass

    def hline(self,y):
        h,w=self.scr.getmaxyx()
        if 0<=y<h:
            try: self.scr.hline(y,0,curses.ACS_HLINE,w)
            except curses.error: pass

    def draw_header(self):
        h,w=self.scr.getmaxyx()
        ts=datetime.now().strftime("%H:%M:%S")
        cpu=self.sys_data.get("cpu_pct","--"); mem=self.sys_data.get("mem_pct","--")
        tmp=self.sys_data.get("temp_c","--")
        title=f" NeuroLinux v{VERSION}  CPU:{cpu}%  MEM:{mem}%  TEMP:{tmp}°C  {ts} "
        self.put(0,0,title.ljust(w),self.attr(P_GREEN,bold=True,reverse=True))
        x=0
        for i,name in enumerate(TABS):
            label=f" {i+1}:{name} "
            self.put(1,x,label,self.attr(P_CYAN,bold=True,reverse=True) if i==self.tab else self.attr(P_WHITE))
            x+=len(label)
        self.hline(2)

    def draw_footer(self,hints):
        h,w=self.scr.getmaxyx()
        self.put(h-1,0,("  ".join(hints)).ljust(w),self.attr(P_WHITE,reverse=True))

    def draw_dashboard(self,y0):
        h,w=self.scr.getmaxyx(); d=self.sys_data; a=self.arm_status; cs=self.cookoff_st
        self.put(y0,2,"NEUROLINUX DASHBOARD",self.attr(P_CYAN,bold=True))
        self.put(y0+2,2,"SYSTEM",self.attr(P_WHITE,bold=True))
        for i,(k,v) in enumerate([("CPU",f"{d.get('cpu_pct','--')}%"),("Memory",f"{d.get('mem_pct','--')}%"),
            ("Disk",f"{d.get('disk_pct','--')}%"),("Temp",f"{d.get('temp_c','--')}°C"),("Uptime",d.get("uptime","--"))]):
            self.put(y0+3+i,4,f"{k:<10} {v}",self.attr(P_WHITE))
        self.hline(y0+9)
        self.put(y0+10,2,"xARM",self.attr(P_WHITE,bold=True))
        sim=a.get("xarm_simulation",True)
        self.put(y0+11,4,f"{'PHYSICAL' if not sim else 'SIMULATION'}  {a.get('xarm_port','--')}",
            self.attr(P_GREEN if not sim else P_YELLOW,bold=True))
        self.hline(y0+13)
        self.put(y0+14,2,"H100 COSMOS",self.attr(P_WHITE,bold=True))
        h100=cs.get("h100_services",{})
        for i,(key,label) in enumerate([("reason2","Reason2   :8100"),("predict25","Predict2  :8200"),("transfer25","Transfer  :8300")]):
            ok=h100.get(key,{}).get("healthy",False)
            self.put(y0+15+i,4,f"{'●' if ok else '○'} {label}  {'LIVE' if ok else 'offline'}",self.attr(P_GREEN if ok else P_RED))
        self.hline(y0+19)
        self.put(y0+20,2,"OPENCLAW BRIDGE",self.attr(P_WHITE,bold=True))
        caps=self.oc_status.get("capabilities",{}); ox=4
        for key,label in [("nis_chat","NIS Chat"),("nis_xarm","xArm"),("nis_cosmos_plan","Cosmos"),("nis_skills","Skills")]:
            ok=caps.get(key,False); badge=f" {'✓' if ok else '○'} {label} "
            self.put(y0+21,ox,badge,self.attr(P_GREEN if ok else P_WHITE)); ox+=len(badge)+1

    def draw_xarm(self,y0):
        h,w=self.scr.getmaxyx(); a=self.arm_status; sim=a.get("xarm_simulation",True)
        self.put(y0,2,"xARM CONTROL",self.attr(P_CYAN,bold=True))
        self.put(y0,16,f"{'PHYSICAL' if not sim else 'SIMULATION'}  {a.get('xarm_port','--')}",
            self.attr(P_GREEN if not sim else P_YELLOW,bold=True))
        self.hline(y0+1); cols=2; col_w=(w-4)//cols
        for i,(label,endpoint) in enumerate(self.ARM_CMDS):
            col=i%cols; row=i//cols; sel=(i==self.arm_sel)
            self.put(y0+2+row*2,2+col*col_w,f" {label:<16} ",
                self.attr(P_CYAN,bold=True,reverse=True) if sel else self.attr(P_WHITE))
            self.put(y0+3+row*2,2+col*col_w,f"   {endpoint}",self.attr(P_DIM))
        result_y=y0+2+((len(self.ARM_CMDS)+1)//cols)*2+2; self.hline(result_y-1)
        if self.arm_result:
            color=P_GREEN if("OK" in self.arm_result or "PHYSICAL" in self.arm_result) else P_RED if "Error" in self.arm_result else P_YELLOW
            self.put(result_y,2,f"Result: {self.arm_result}",self.attr(color,bold=True))

    def draw_cosmos(self,y0):
        h,w=self.scr.getmaxyx(); cs=self.cookoff_st
        self.put(y0,2,"COSMOS AI  ·  H100 Reason2 + NIS PINN Physics + xArm",self.attr(P_CYAN,bold=True))
        h100=cs.get("h100_services",{}); bx=2
        for key,label,port in [("reason2","Reason2",":8100"),("predict25","Predict2",":8200"),("transfer25","Transfer",":8300")]:
            ok=h100.get(key,{}).get("healthy",False); badge=f" {'●' if ok else '○'} {label}{port} "
            self.put(y0+1,bx,badge,self.attr(P_GREEN if ok else P_RED)); bx+=len(badge)+1
        self.hline(y0+2)
        stages=[("perception",self.cosmos_result is not None),("reasoning",self.cosmos_result is not None),
            ("sim",self.cosmos_result is not None),("physics",self.cosmos_result is not None),
            ("execution",bool(self.cosmos_result and self.cosmos_result.get("arm_execution")))]
        x=2
        for i,(name,done) in enumerate(stages):
            active=self.cosmos_running and not done
            color,icon=(P_GREEN,"✓") if done else (P_YELLOW,"⟳") if active else (P_WHITE,"○")
            label=f"[{icon} {name}]"; self.put(y0+3,x,label,self.attr(color,bold=done)); x+=len(label)
            if i<len(stages)-1: self.put(y0+3,x," → ",self.attr(P_WHITE)); x+=3
        self.hline(y0+5)
        self.put(y0+6,2,"DEMO COMMANDS  [←→] select  [D] load  [X] toggle arm  [Enter] run",self.attr(P_CYAN,bold=True))
        cx=2
        for i,cmd in enumerate(self.COSMOS_DEMOS):
            sel=(i==self.cosmos_demo_sel); label=f" {cmd} "
            if cx+len(label)>w-2: break
            self.put(y0+7,cx,label,self.attr(P_MAGENTA,bold=True,reverse=True) if sel else self.attr(P_WHITE)); cx+=len(label)+1
        exec_icon="☑" if self.cosmos_execute else "☐"
        self.put(y0+9,2,"Command › ",self.attr(P_CYAN,bold=True))
        self.put(y0+9,12,(self.cosmos_input or "")+"█",self.attr(P_WHITE))
        self.put(y0+10,2,f"{exec_icon} Execute on xArm   [X toggle]",self.attr(P_WHITE))
        if self.cosmos_running: self.put(y0+11,2,"⟳ Cosmos Reason 2 thinking on H100...",self.attr(P_YELLOW,bold=True))
        r=self.cosmos_result
        if not r: return
        self.hline(y0+12)
        src=r.get("source",r.get("pipeline_stages",{}).get("reasoning",""))
        conf=r.get("combined_confidence",0); lat=r.get("total_latency_ms",r.get("latency_ms",0))
        self.put(y0+13,2,f"Source: {src}   Conf: {conf*100:.0f}%   Lat: {lat}ms",self.attr(P_GREEN))
        chain=r.get("cosmos_reasoning",{}).get("reasoning_chain","")
        if chain:
            self.put(y0+14,2,"Reasoning:",self.attr(P_WHITE,bold=True))
            sents=[s.strip() for s in chain.replace("\n"," ").split(".") if s.strip()]
            for si,s in enumerate(sents[:3]): self.put(y0+15+si,4,f"› {s[:w-8]}.",self.attr(P_WHITE))
        actions=r.get("action_recommendations",[])
        self.put(y0+18,2,f"Action Plan ({len(actions)} steps):",self.attr(P_WHITE,bold=True))
        ax=2
        for ai,act in enumerate(actions[:6]):
            label=f" {ai+1}. {act} "
            if ax+len(label)>w-2: break
            self.put(y0+19,ax,label,self.attr(P_CYAN)); ax+=len(label)+1
        phys=r.get("nis_physics_validation",{}); safe=phys.get("safe",True)
        self.put(y0+20,2,f"Physics: {'✓ SAFE' if safe else '✗ BLOCKED'}  cf={phys.get('collision_free','?')}  wr={phys.get('within_range','?')}",
            self.attr(P_GREEN if safe else P_RED,bold=True))
        arm_exec=r.get("arm_execution",[])
        if arm_exec:
            ok_count=sum(1 for x in arm_exec if x.get("ok"))
            self.put(y0+21,2,f"xArm: {ok_count}/{len(arm_exec)} OK  "+"  ".join(f"{x['action']}{'✓' if x.get('ok') else '✗'}" for x in arm_exec[:4]),
                self.attr(P_GREEN if ok_count==len(arm_exec) else P_YELLOW,bold=True))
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
