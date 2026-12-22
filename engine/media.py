"""Frame sources. FFmpeg never receives a shell command."""
import os,subprocess,threading,shutil,signal,time,io
import numpy as np
from PIL import Image,ImageOps,ImageEnhance
from .projects import media_args
from .formats import picture
from .storage import check

def stop(p):
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=1)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
    if p and p.stdout:
        p.stdout.close()

class ImageSource:
    def __init__(self,path,size,opt):
        try:
            im=picture(path)
        except Exception:
            buf=subprocess.run(media_args(path)+["-frames:v","1","-c:v","png","-threads","1","-f","image2pipe","-"],
                    capture_output=True,timeout=12,check=True)
            im=picture(io.BytesIO(buf.stdout))
        fit=opt.get("fit")
        im=(ImageOps.pad(im,size,color="black") if fit=="fit" else im.resize(size) if fit=="stretch" else ImageOps.fit(im,size))
        im=ImageEnhance.Brightness(im).enhance(opt.get("brightness",1))
        self.raw=ImageEnhance.Contrast(im).enhance(opt.get("contrast",1)).tobytes()

    def frame(self,*args):
        return self.raw

    def close(self):
        self.raw=None

class Video:
    def __init__(self,path,size,opt,fps,hw=False):
        self.size=size
        self.n=size[0]*size[1]*4
        self.sound=None
        speed=min(2,max(.5,opt.get("speed",1)))
        w,h=size
        scale=f"scale={w}:{h}"
        if opt.get("fit")=="fit":
            scale+=f":force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
        elif opt.get("fit")!="stretch":
            scale+=f":force_original_aspect_ratio=increase,crop={w}:{h}"
        cmd=media_args(path)
        cmd[1:1]=["-stream_loop","-1","-filter_threads","2"]+(["-hwaccel","auto"] if hw else [])
        filt=f"setpts=(PTS-STARTPTS)/{speed},fps={fps},{scale},eq=brightness={opt.get('brightness',1)-1}:contrast={opt.get('contrast',1)}"
        self.p=subprocess.Popen(cmd+["-an","-vf",filt,"-pix_fmt","rgba","-c:v","rawvideo","-threads","1","-f","rawvideo","-"],
                                stdout=subprocess.PIPE)
        if opt.get("volume",0)>0:
            audio=media_args(path)
            audio[1:1]=["-stream_loop","-1"]
            self.sound=subprocess.Popen(audio+["-vn","-af",f"atempo={speed},volume={opt['volume']}","-f","pulse","Auralis"])

    def pause(self,paused):
        for p in (self.p,self.sound):
            if p and p.poll() is None:
                p.send_signal(signal.SIGSTOP if paused else signal.SIGCONT)

    def frame(self,*args):
        data=self.p.stdout.read(self.n)
        check(len(data)==self.n,"FFmpeg liefert keine vollständigen Frames. Codec und Videodatei prüfen.")
        return data

    def close(self):
        self.pause(False)
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait()
        stop(self.p)
        stop(self.sound)

class Spectrum:
    def __init__(self):
        self.window=np.hanning(2048)
        self.edges=np.unique(np.geomspace(1,800,33).round().astype(int))
        self.values=np.zeros(32)
        self.mean=.02
        self.rms=self.beat=0.

    def analyze(self,raw):
        x=np.frombuffer(raw,dtype="<i2").astype(float)/32768.
        self.rms=float(np.sqrt((x*x).mean()))
        fft=np.abs(np.fft.rfft(x*self.window))/512
        bins=np.array([fft[a:b].max() for a,b in zip(self.edges,self.edges[1:])])
        data=np.interp(np.linspace(0,len(bins)-1,32),np.arange(len(bins)),bins)
        self.values=.65*self.values+.35*np.clip(np.sqrt(data),0,1)
        bass=float(np.max(fft[1:8]))
        self.beat=1. if bass>max(.04,1.65*self.mean) else self.beat*.82
        self.mean=.92*self.mean+.08*bass
        return min(1.,float(self.values[:6].max())+.25*self.beat),self.values.tolist()

class Capture:
    def __init__(self):
        check(shutil.which("parec"),"parec fehlt • pulseaudio-utils installieren")
        sink=subprocess.check_output(["pactl","get-default-sink"],timeout=3,text=True).strip()
        check(sink,"Keine Audioausgabe gefunden")
        self.p=subprocess.Popen(["parec","--raw","--format=s16le","--channels=1","--rate=44100",
                  "--latency-msec=45","--device="+sink+".monitor"],stdout=subprocess.PIPE)
        self.data=None
        self.fft=Spectrum()
        self.thread=threading.Thread(target=self.loop,daemon=True)
        self.thread.start()

    def loop(self):
        while self.p.poll() is None:
            data=self.p.stdout.read(4096)
            if len(data)!=4096:
                return
            self.data=self.fft.analyze(data)

    def close(self):
        stop(self.p)
        self.thread.join(timeout=1)

def source(path,info,size,opt,cfg):
    if info["type"]=="scene":
        from .scene import Scene
        return Scene(path,info,size,cfg.get("assets",""))
    if info["type"]=="image":
        return ImageSource(path/info["file"],size,opt)
    if info["type"]=="video":
        return Video(path/info["file"],size,opt,cfg.get("fps",30),cfg.get("hw",True))
    raise ValueError("Keine interne Frame-Quelle für "+info["type"])
