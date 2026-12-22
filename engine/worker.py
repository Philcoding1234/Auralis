import os,sys,time,signal,ctypes as C,traceback,resource
from .storage import item,check
from .service import options
from .screens import wayland
from .media import source,Capture

class Frames:
    def __init__(self,uid,m,cfg,preview=False):
        self.uid,self.m,self.cfg=uid,m,cfg
        _,self.info,path=item(uid)
        self.preview=preview
        self.opt=options(uid,m["id"])
        if preview and cfg.get("muted"):
            self.opt["volume"]=0
        self.kind=self.info["type"]
        self.size=(m["w"],m["h"])
        self.fps=cfg["fps"]
        self.src=source(path,self.info,self.size,self.opt,cfg)
        self.capture=None
        if self.kind=="scene":
            print(self.src.gpu.device,self.src.loaded,self.src.issues,file=sys.stderr,flush=True)
            if cfg["audio"]:
                try:
                    self.capture=Capture()
                except Exception as e:
                    print("Audio:",e,flush=True)
        self.start=time.monotonic()
        self.refresh=0

    def next(self,mouse=(.5,.5)):
        t=time.monotonic()-self.start
        if t>=self.refresh and self.kind=="scene":
            self.opt=options(self.uid,self.m["id"])
            self.refresh=t+.35
        return self.src.frame(t,self.opt,mouse,self.capture.data if self.capture else None)

    def close(self):
        self.src.close()
        if self.capture:
            self.capture.close()

def protect():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    for key,cap in ((resource.RLIMIT_NOFILE,1024),(resource.RLIMIT_FSIZE,16<<20)):
        old,hard=resource.getrlimit(key)
        limit=min(cap,old) if old!=resource.RLIM_INFINITY else cap
        resource.setrlimit(key,(limit,limit))
    # Mesa reserves large virtual arenas. Limit committed memory through systemd where available.
    if not os.getenv("WAYLAND_DISPLAY"):
        os.environ.setdefault("LP_NUM_THREADS","4")

def qt(uid,m,cfg,preview):
    from PyQt5.QtWidgets import QApplication,QLabel
    from PyQt5.QtCore import Qt,QTimer
    from PyQt5.QtGui import QImage,QPixmap,QCursor,QPainter,QPen,QColor
    app=QApplication([sys.argv[0]])
    screen=QLabel()
    screen.setWindowTitle("Auralis • "+item(uid)[0]["title"])
    screen.setStyleSheet("background:black")
    if not preview:
        check(app.platformName()=="xcb" or os.getenv("AURALIS_TEST_SCREEN"),"X11-Sitzung erforderlich")
        screen.setAttribute(Qt.WA_X11NetWmWindowTypeDesktop)
        screen.setAttribute(Qt.WA_ShowWithoutActivating)
        screen.setWindowFlags(Qt.Window|Qt.FramelessWindowHint|Qt.WindowStaysOnBottomHint|
                            Qt.WindowDoesNotAcceptFocus|Qt.WindowTransparentForInput)
        screen.setGeometry(m["x"],m["y"],m["w"],m["h"])
    else:
        screen.resize(m["w"],m["h"])
        screen.setScaledContents(True)
    # Receive clicks only in the preview. Desktop windows pass all pointer events through.
    click=[]
    def clicked(event):
        click[:]=[time.monotonic(),event.pos()]
    if preview:
        screen.mousePressEvent=clicked
    screen.show()
    if not preview:
        screen.lower()
    frames=Frames(uid,m,cfg,preview)
    def update():
        try:
            mouse=(.5,.5)
            if (preview and screen.underMouse()) or cfg["pointer"]:
                p=screen.mapFromGlobal(QCursor.pos())
                mouse=(p.x()/max(1,screen.width()),p.y()/max(1,screen.height()))
            buf=frames.next(mouse)
            pix=QPixmap.fromImage(QImage(buf,*frames.size,m["w"]*4,QImage.Format_RGBA8888))
            if click and time.monotonic()-click[0]<.7:
                t=(time.monotonic()-click[0])/.7
                p=click[1]
                painter=QPainter(pix)
                painter.setRenderHint(QPainter.Antialiasing)
                painter.setPen(QPen(QColor(119,255,215,round(210*(1-t))),2))
                radius=round(120*t)
                painter.drawEllipse(round(p.x()*pix.width()/screen.width())-radius,
                    round(p.y()*pix.height()/screen.height())-radius,2*radius,2*radius)
                painter.end()
            screen.setPixmap(pix)
        except Exception:
            traceback.print_exc()
            app.exit(1)
    timer=QTimer()
    timer.setTimerType(Qt.PreciseTimer)
    timer.timeout.connect(update)
    if frames.kind!="image":
        timer.start(round(1000/frames.fps))
    QTimer.singleShot(0,update)
    signal.signal(signal.SIGTERM,lambda *_:app.quit())
    tick=QTimer()
    tick.timeout.connect(lambda:None)
    tick.start(300)
    code=app.exec_()
    frames.close()
    return code

def gtk(uid,m,cfg,preview):
    import gi
    gi.require_version("Gtk","3.0")
    from gi.repository import Gtk,Gdk,GdkPixbuf,GLib
    win=Gtk.Window()
    win.set_default_size(m["w"],m["h"])
    win.set_title("Auralis")
    if not preview:
        win.set_accept_focus(False)
        win.set_decorated(False)
        win.set_skip_taskbar_hint(True)
        win.set_skip_pager_hint(True)
        if wayland():
            lib=C.CDLL("libgtk-layer-shell.so.0")
            check(lib.gtk_layer_is_supported(),"Compositor bietet kein wlr-layer-shell")
            ref=C.c_void_p(hash(win))
            lib.gtk_layer_init_for_window(ref)
            mon=Gdk.Display.get_default().get_monitor(m["index"])
            check(mon,"Ausgang verschwunden")
            lib.gtk_layer_set_monitor(ref,C.c_void_p(hash(mon)))
            lib.gtk_layer_set_layer(ref,0)
            lib.gtk_layer_set_keyboard_mode(ref,0)
            lib.gtk_layer_set_exclusive_zone(ref,-1)
            for edge in range(4):
                lib.gtk_layer_set_anchor(ref,edge,1)
        else:
            win.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
            win.set_keep_below(True)
            win.stick()
            win.move(m["x"],m["y"])
        win.connect("realize",lambda w:w.get_window().set_pass_through(True))
    _,info,path=item(uid)
    frames=None
    error=[]
    if info["type"]=="web":
        from .web import view
        win.add(view(path,info["file"]))
    else:
        frames=Frames(uid,m,cfg)
        panel=Gtk.Image()
        win.add(panel)
        def draw():
            try:
                buf=GLib.Bytes.new(frames.next())
                panel.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_bytes(buf,GdkPixbuf.Colorspace.RGB,True,8,
                                                                   m["w"],m["h"],m["w"]*4))
                return frames.kind!="image"
            except Exception:
                traceback.print_exc()
                error.append(True)
                Gtk.main_quit()
                return False
        GLib.timeout_add(round(1000/frames.fps),draw)
    win.connect("destroy",lambda *_:Gtk.main_quit())
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,signal.SIGTERM,Gtk.main_quit)
    win.show_all()
    Gtk.main()
    if frames:
        frames.close()
    return int(bool(error))

def run(uid,m,cfg,preview=False):
    protect()
    if (wayland() and not preview) or item(uid)[1]["type"]=="web":
        return gtk(uid,m,cfg,preview)
    return qt(uid,m,cfg,preview)

def studio():
    from .scene import Scene
    from .storage import HOME
    import select,json
    protect()
    src=None
    play=True
    t=0
    reload=True
    last=time.monotonic()
    os.set_blocking(0,False)
    pending=b""
    while True:
        if select.select([0],[],[],0)[0]:
            data=os.read(0,65536)
            if not data:
                return
            pending+=data
            while b"\n" in pending:
                line,pending=pending.split(b"\n",1)
                if line==b"reload":
                    reload=True
                else:
                    play,t=json.loads(line)
        if reload:
            if src:
                src.close()
                src=None
            try:
                src=Scene(HOME/"draft",dict(file="scene.json"),(640,360))
                if src.issues:
                    print(*src.issues,file=sys.stderr,flush=True)
            except Exception as e:
                print(e,file=sys.stderr,flush=True)
            reload=False
        now=time.monotonic()
        if play:
            t=(t+now-last)%10
        last=now
        if src:
            sys.stdout.buffer.write(int(t*100).to_bytes(4,"little")+src.frame(t))
            sys.stdout.buffer.flush()
        time.sleep(.06)
