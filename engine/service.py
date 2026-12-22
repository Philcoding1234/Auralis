"""One session controller, one supervised process per output."""
import os,time,sys,json,subprocess,signal,socket,fcntl,shutil,contextlib
from pathlib import Path
from .storage import HOME,RUNTIME,SOCK,setup,get,put,item,edit,check
from .screens import monitors,wayland,span,fullscreen,battery

MAIN=Path(__file__).resolve().parents[1]/"auralis"
DEFAULTS=dict(fps=30,hw=True,battery=True,fullscreen=True,audio=False,pointer=False,assets="",workshop="")
def config():
    return DEFAULTS|get("config",{})

def options(uid,screen):
    return get(f"opt/{uid}/{screen}",get(f"opt/{uid}/*",{}))

def call(action,**args):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(4)
        s.connect(str(SOCK))
        s.sendall(json.dumps(dict(action=action,**args)).encode()+b"\n")
        data=json.loads(s.makefile("rb").readline(1<<20))
        if "error" in data:
            raise ValueError(data["error"])
        return data

def ensure():
    try:
        return call("status")
    except OSError:
        with (HOME/"service.log").open("ab") as log:
            subprocess.Popen([str(MAIN),"daemon"],start_new_session=True,stdout=log,stderr=log,stdin=subprocess.DEVNULL)
        for _ in range(60):
            time.sleep(.05)
            try:
                return call("status")
            except OSError:
                continue
        raise RuntimeError(f"Dienststart fehlgeschlagen. Siehe {HOME}/service.log")

def external(uid,m,cfg,opt):
    _,info,path=item(uid)
    check(info["source"]=="WE" and info["type"]=="scene","Externer Modus nur für WE-Szenen")
    check(not wayland() and m["id"]!="Span","Externer Modus nur für einzelne X11-Ausgänge")
    exe=shutil.which("linux-wallpaperengine")
    check(exe and shutil.which("bwrap"),"linux-wallpaperengine oder bwrap fehlt")
    check(cfg.get("assets") and Path(cfg["assets"]).is_dir(),"Assets-Verzeichnis fehlt")
    cmd=["bwrap","--unshare-all","--die-with-parent","--new-session","--ro-bind","/usr","/usr",
         "--ro-bind-try","/lib","/lib","--ro-bind-try","/lib64","/lib64","--dev","/dev",
         "--dev-bind-try","/dev/dri","/dev/dri","--proc","/proc","--tmpfs","/tmp",
         "--ro-bind","/tmp/.X11-unix","/tmp/.X11-unix","--ro-bind",str(path),"/project",
         "--ro-bind",cfg["assets"],"/assets","--clearenv","--setenv","HOME","/tmp","--setenv","DISPLAY",os.environ["DISPLAY"]]
    auth=Path(os.environ.get("XAUTHORITY",Path.home()/".Xauthority"))
    if auth.is_file():
        cmd+=["--ro-bind",str(auth),"/auth","--setenv","XAUTHORITY","/auth"]
    cmd+=["--ro-bind",exe,"/engine","/engine","--assets-dir","/assets","--fps",str(cfg["fps"]),
          "--no-audio-processing","--disable-mouse","--silent","--scaling",opt.get("fit","fill")]
    for k,v in opt.get("user",{}).items():
        cmd+=["--set-property",f"{k}={v}"]
    return cmd+["--screen-root",m["id"],"--bg","/project"]

def terminate(p):
    for sig in (signal.SIGCONT,signal.SIGTERM):
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid,sig)
    try:
        p.wait(timeout=1)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid,signal.SIGKILL)
        p.wait()

class Service:
    def __init__(self):
        self.jobs={}
        self.screens=[]
        self.paused=False
        self.auto=False
        self.running=True
        self.last=0
        self.low=False

    def request(self,action,**d):
        if action=="apply":
            uid=d["uid"]
            _,info,_=item(uid)
            check(info["ready"],"Kein gültiger Einstiegspunkt")
            screen=d.get("screen","*")
            check(screen in ("*","Span") or screen in [m["id"] for m in self.screens],"Ausgang nicht gefunden")
            check(screen!="Span" or not wayland(),"Übergreifende Fläche nur unter X11")
            assignments=get("assign",{})
            if screen in ("*","Span") or "Span" in assignments:
                assignments={}
            assignments[screen]=uid
            put("assign",assignments)
            edit(uid,used=time.time())
            self.paused=False
            self.sync(force=True)
        elif action=="stop":
            selected=d.get("screen","*")
            a=get("assign",{})
            if selected=="*" or "Span" in a:
                a={}
            else:
                a[selected]=None
            put("assign",a)
            self.sync()
        elif action=="pause":
            self.paused=not self.paused
            self.sync()
        elif action=="reload":
            self.sync(force=True)
        elif action=="quit":
            self.running=False
        elif action!="status":
            raise ValueError("Unbekannter Befehl")
        return dict(service=os.getpid(),paused=self.paused,auto=self.auto,screens=self.screens,assign=get("assign",{}),
                    jobs={k:dict(uid=j["uid"],pid=j["p"].pid if j.get("p") and j["p"].poll() is None else None,
                            error=j.get("error",""),retries=j["retries"]) for k,j in self.jobs.items()})

    def sync(self,force=False):
        cfg=config()
        a=get("assign",{})
        if force or time.monotonic()-self.last>3:
            self.screens=monitors()
            self.last=time.monotonic()
            self.auto=bool(a and cfg["fullscreen"] and fullscreen())
            self.low=bool(cfg["battery"] and battery())
        if self.low:
            cfg["fps"]=min(15,cfg["fps"])
        screens=[span(self.screens)] if self.screens and a.get("Span") else self.screens
        desired={}
        for m in screens:
            k=m["id"]
            uid=a.get(k,a.get("*"))
            if uid:
                opt=options(uid,k)
                restart=opt if item(uid)[1]["type"]!="scene" or opt.get("external") else {}
                desired[k]=(uid,m,cfg,restart)
        for k,j in list(self.jobs.items()):
            if force or j["spec"]!=desired.get(k):
                if j.get("p"):
                    terminate(j["p"])
                del self.jobs[k]
        for k,spec in desired.items():
            uid,m,_,opt=spec
            job=self.jobs.setdefault(k,dict(uid=uid,spec=spec,retries=0,after=0,paused=False))
            p=job.get("p")
            if p and p.poll() is not None:
                terminate(p)
                job.update(p=None,after=time.monotonic()+2**job["retries"],retries=job["retries"]+1,
                           error=job["log"].read_bytes()[-900:].decode(errors="replace") or f"Renderer beendet ({p.returncode})")
            if not job.get("p") and time.monotonic()>job["after"] and job["retries"]<3:
                try:
                    log=HOME/f'render-{m["index"]}.log'
                    cmd=external(uid,m,cfg,opt) if opt.get("external") else [str(MAIN),"worker",uid,json.dumps(m),json.dumps(cfg)]
                    with log.open("wb") as fd:
                        p=subprocess.Popen(cmd,stdout=fd,stderr=fd,start_new_session=True,stdin=subprocess.DEVNULL)
                    job.update(p=p,log=log,error="",paused=False)
                except Exception as e:
                    job.update(error=str(e),retries=3)
            paused=self.auto or self.paused
            if job.get("p") and job["paused"]!=paused:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(job["p"].pid,signal.SIGSTOP if paused else signal.SIGCONT)
                job["paused"]=paused

    def run(self):
        lock=(RUNTIME/"lock").open("a")
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        signal.signal(signal.SIGTERM,lambda *_:setattr(self,"running",False))
        SOCK.unlink(missing_ok=True)
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(SOCK))
            os.chmod(SOCK,0o600)
            server.listen(10)
            server.settimeout(.6)
            try:
                while self.running:
                    try:
                        self.sync()
                    except Exception as exc:
                        print("Monitorabgleich:",exc,flush=True)
                    try:
                        c,_=server.accept()
                    except TimeoutError:
                        continue
                    self.handle(c)
            finally:
                for j in self.jobs.values():
                    if j.get("p"):
                        terminate(j["p"])
                SOCK.unlink(missing_ok=True)
                lock.close()

    def handle(self,c):
        with c:
            c.settimeout(2)
            try:
                result=self.request(**json.loads(c.makefile("rb").readline(32768)))
            except Exception as exc:
                result=dict(error=str(exc))
            with contextlib.suppress(OSError):
                c.sendall(json.dumps(result).encode()+b"\n")
