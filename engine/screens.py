"""Monitor IDs and session capabilities. No global pointer polling by default."""
import os, subprocess,re
from pathlib import Path

def wayland():
    return bool(os.getenv("WAYLAND_DISPLAY")) and os.getenv("XDG_SESSION_TYPE")!="x11"

def monitors():
    if os.getenv("AURALIS_TEST_SCREEN"):
        return [dict(id="Test",x=0,y=0,w=640,h=360,index=0)]
    if not wayland() and os.getenv("DISPLAY"):
        text=subprocess.run(["xrandr","--query"],capture_output=True,timeout=4,text=True).stdout
        found=[]
        for line in text.splitlines():
            match=re.match(r"^(\S+) connected (?:primary )?(\d+)x(\d+)([+-]\d+)([+-]\d+)",line)
            if match:
                name,w,h,x,y=match.groups()
                found.append(dict(id=name,x=int(x),y=int(y),w=int(w),h=int(h),index=len(found)))
        return found
    if wayland():
        import gi
        gi.require_version("Gdk","3.0")
        from gi.repository import Gdk,GLib
        ctx=GLib.MainContext.default()
        while ctx.pending():
            ctx.iteration(False)
        display=Gdk.Display.get_default()
        found=[]
        if display:
            for i in range(display.get_n_monitors()):
                mon=display.get_monitor(i)
                g=mon.get_geometry()
                found.append(dict(id=f"{mon.get_model() or 'Wayland'}-{i+1}",index=i,x=g.x,y=g.y,
                                   w=g.width,h=g.height,scale=mon.get_scale_factor()))
        return found
    return []

def span(screens):
    x=min(m["x"] for m in screens)
    y=min(m["y"] for m in screens)
    return dict(id="Span",index=0,x=x,y=y,w=max(m["x"]+m["w"] for m in screens)-x,
                   h=max(m["y"]+m["h"] for m in screens)-y)

def battery():
    return any(p.read_text().strip()=="Discharging" for p in Path("/sys/class/power_supply").glob("*/status"))

def fullscreen():
    if wayland() or not os.getenv("DISPLAY"):
        return False
    try:
        def prop(*args):
            return subprocess.check_output(["xprop",*args],stderr=subprocess.DEVNULL,text=True,timeout=1)
        win=re.search(r"0x[0-9a-fA-F]+",prop("-root","_NET_ACTIVE_WINDOW"))
        return bool(win and "_NET_WM_STATE_FULLSCREEN" in prop("-id",win.group(),"_NET_WM_STATE"))
    except (OSError,subprocess.SubprocessError):
        return False
