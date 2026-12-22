import os, json, re, subprocess, shutil
from pathlib import Path
from .storage import check,read,child,obj,clean,get,IMAGES,VIDEOS
from .formats import package,picture

def workshop(extra=""):
    dirs=[Path.home()/s/"steamapps/workshop/content/431960" for s in
          (".local/share/Steam",".steam/steam",".var/app/com.valvesoftware.Steam/data/Steam")]
    if extra:
        dirs.insert(0,Path(extra).expanduser())
    seen=set()
    for folder in dirs:
        if folder.is_dir():
            for p in folder.glob("*/project.json"):
                if not p.is_symlink() and p.resolve() not in seen:
                    seen.add(p.resolve())
                    yield p.parent

class Resources:
    def __init__(self,path,assets=""):
        self.roots=[path]
        if assets:
            self.roots.append(Path(assets).expanduser())

    def find(self,*names):
        for root in self.roots:
            for name in names:
                p=child(root,name)
                if p.is_file():
                    return p
        raise FileNotFoundError("Fehlt: "+names[0])

    def image(self,name):
        check(isinstance(name,str) and not name.startswith("_rt_"),f"Render-Target {name} nicht unterstützt")
        prefix=name if name.startswith("materials/") else "materials/"+name
        return self.find(*[prefix+ext for ext in (".tex",".png",".jpg",".webp",".jpeg","")],name)

def inspect(path):
    meta=obj(path/"auralis.json") if (path/"auralis.json").is_file() else {}
    if meta:
        check(meta.get("format")==1,"Auralis-Formatversion fehlt oder unbekannt")
    we=(path/"project.json").is_file()
    data=obj(path/"project.json") if we else meta
    check(data,"Kein project.json oder auralis.json im Projekt")
    kind=str(data.get("type","unknown")).lower()
    versions=["WE • project.json" if we else "Auralis 1"]
    issues=[]
    if we and (path/"scene.pkg").exists() and kind=="scene":
        try:
            versions.append(package(path/"scene.pkg",path))
        except (ValueError,OSError) as exc:
            issues.append(str(exc))
    entry=data.get("file","")
    if entry:
        entry=clean(entry)
    ready=kind in ("scene","video","web","image")
    if not ready:
        issues.append("Unbekannter Projekttyp: "+kind)
    elif not entry or not child(path,entry).is_file():
        issues.append("Einstieg fehlt: "+str(entry))
        ready=False
    elif kind=="scene":
        scene=obj(path/entry)
        check(isinstance(scene.get("objects" if we else "layers"),list),"Ungültige Szenenstruktur")
        check(len(scene["objects" if we else "layers"])<=512,"Zu viele Objekte")
        if not we:
            validate_layers(scene)
        if '"script"' in json.dumps(scene):
            issues.append("SceneScript bleibt deaktiviert")
        if we:
            for k in ("bloom","hdr","camerashake"):
                if scene.get("general",{}).get(k):
                    issues.append(k+" nicht umgesetzt")
            for o in scene["objects"]:
                for k in ("effects","particle","model","sound","text","animation","perspective"):
                    if o.get(k):
                        issues.append(str(o.get("name","Ebene"))+" • "+k+" nicht umgesetzt")
    elif kind=="web":
        issues.append("Nur offline in der WebKitGTK-Sandbox")
        try:
            import gi
            gi.require_version("WebKit2","4.1")
        except (ValueError,ImportError):
            issues.append("gir1.2-webkit2-4.1 fehlt")
        if not shutil.which("bwrap"):
            issues.append("Bubblewrap fehlt")
    elif kind=="video":
        check(Path(entry).suffix.lower() in VIDEOS,"Videoformat nicht zugelassen")
    elif kind=="image":
        check(Path(entry).suffix.lower() in IMAGES,"Bildformat nicht zugelassen")
    preview=data.get("preview","")
    if preview and not child(path,preview).is_file():
        issues.append("Vorschau fehlt: "+str(preview))
        preview=""
    tags=meta.get("tags",data.get("tags",""))
    props=data.get("general",{}).get("properties",{}) if we else data.get("parameters",{})
    check(isinstance(props,dict) and len(props)<=512,"Ungültige Parameter")
    return dict(name=str(meta.get("name") or data.get("title") or path.name)[:160],file=entry,
                source="WE" if we else "Auralis",type=kind,preview=preview,
                version=str(data.get("version","–")),author=str(data.get("author",data.get("authorsteamid","–"))),
                license=str(data.get("license","Unbekannt")),versions=versions,issues=issues,
                tags=", ".join(map(str,tags)) if isinstance(tags,list) else str(tags),parameters=props,ready=ready)

def media_args(path):
    # Avoid demuxers that can reference playlists, network services or other local files.
    return ["ffmpeg","-v","error","-nostdin","-protocol_whitelist","file,pipe",
            "-format_whitelist","mov,matroska,webm,image2,png_pipe,jpeg_pipe,webp_pipe,avif",
            "-threads","2","-i",str(path)]

def thumbnail(info,path):
    preview=info.get("preview")
    out=path/".aur-preview.jpg"
    if out.exists():
        out.unlink()
    try:
        if preview or info["type"]=="image":
            try:
                im=picture(child(path,preview or info["file"]))
            except Exception:
                if preview:
                    raise
                from .media import ImageSource
                from PIL import Image
                im=Image.frombytes("RGBA",(640,360),ImageSource(path/info["file"],(640,360),{}).raw)
            im.thumbnail((720,480))
            im.convert("RGB").save(out,quality=90)
        elif info["type"]=="video" and info["ready"]:
            subprocess.run(media_args(path/info["file"])+["-vf","scale=640:-2","-frames:v","1","-threads","1",str(out)],
                        check=True,timeout=12,capture_output=True)
    except Exception as e:
        info["issues"].append("Miniatur: "+str(e)[:250])

def number(x,default=0):
    try:
        n=float(x)
        if -1e8<n<1e8:
            return n
    except (ValueError,TypeError):
        pass
    return default

def vec(v):
    if isinstance(v,str) and re.fullmatch("#[0-9a-fA-F]{6}",v):
        return [int(v[i:i+2],16)/255 for i in (1,3,5)]
    if isinstance(v,str):
        v=v.replace(","," ").split()
    if not isinstance(v,(list,tuple)):
        v=[v]
    return [number(x) for x in v]

def value(v,params):
    if isinstance(v,dict):
        user=v.get("user")
        if isinstance(user,str) and user in params:
            return params[user]
        return v.get("value",0)
    return v

def validate_layers(scene):
    layers=scene["layers"]
    check(0<len(layers)<=128,"Erwartet 1–128 Ebenen")
    for d in layers:
        check(isinstance(d,dict) and isinstance(d.get("name"),str),"Ungültige Ebene")
        for key in ("x","y","w","h","angle","alpha","spin","depth","camera","count"):
            if key in d or key in ("x","y","w","h","angle","alpha"):
                check(isinstance(d.get(key),(int,float)) and abs(d[key])<=100000,"Ungültiges Feld "+key)
        for k in ("image","obj"):
            if k in d:
                clean(d[k])
        check(isinstance(d.get("frag",""),str) and len(d.get("frag",""))<=64000,"Ungültiger Fragmentshader")
        keys=d.get("keys",[])
        check(isinstance(keys,list) and len(keys)<=2000,"Keyframe-Limit")
        for key in keys:
            check(isinstance(key,dict) and "t" in key and all(isinstance(v,(float,int)) for v in key.values()),"Keyframe ungültig")
