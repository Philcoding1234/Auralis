"""Private catalogue, bounded copies and portable .aur archives."""
from pathlib import Path
import contextlib, json, os, shutil, sqlite3, stat, tempfile, time, uuid, zipfile

HOME = Path(os.getenv("AURALIS_HOME") or Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share")/"auralis").absolute()
ROOT = HOME/"projects"
RUNTIME = Path(os.getenv("XDG_RUNTIME_DIR") or HOME)/"auralis-run"
SOCK = RUNTIME/"control.sock"
MAX_FILES, MAX_TOTAL, MAX_FILE = 8192, 4<<30, 2<<30
IMAGES = {".png",".jpg",".jpeg",".webp",".avif"}
VIDEOS = {".mp4",".webm",".mkv",".mov",".m4v"}

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def clean(name):
    check(isinstance(name,str) and 0<len(name)<=768, "Ungültiger Dateiname")
    name=name.replace("\\","/")
    parts=name.split("/")
    check(len(parts)<=32 and all(p not in ("",".","..") and ":" not in p and
          all(ord(c)>=32 for c in p) for p in parts), f"Unsicherer Pfad {name!r}")
    return name

def child(root,name):
    path=root/clean(name)
    check(path.resolve().is_relative_to(root.resolve()), "Pfad außerhalb des Projekts")
    return path

def read(path,limit=8<<20):
    check(path.is_file() and path.stat().st_size<=limit, f"Fehlt oder zu groß: {path.name}")
    with path.open("rb") as f:
        data=f.read(limit+1)
    check(len(data)<=limit,"Größenlimit")
    return data

def obj(path):
    data=json.loads(read(path).decode("utf-8-sig"))
    check(isinstance(data,dict),f"{path.name} ist kein JSON-Objekt")
    return data

def dump(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2))

def setup():
    for path in (HOME,ROOT,RUNTIME):
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        check(not path.is_symlink() and path.stat().st_uid==os.getuid(),"Unsicheres Datenverzeichnis")
        path.chmod(0o700)
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, title TEXT, kind TEXT, tags TEXT,
         fav INTEGER, added REAL, used REAL, info TEXT);
        CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY,v TEXT);
        """)

@contextlib.contextmanager
def db():
    with contextlib.closing(sqlite3.connect(HOME/"index.db",timeout=8)) as c:
        c.row_factory=sqlite3.Row
        with c:
            yield c

def get(key,default=None):
    with db() as c:
        row=c.execute("SELECT v FROM kv WHERE k=?",(key,)).fetchone()
        return json.loads(row[0]) if row else default

def put(key,val):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO kv VALUES(?,?)",(key,json.dumps(val,allow_nan=False)))

def items():
    with db() as c:
        return [dict(row) for row in c.execute("SELECT * FROM items ORDER BY added DESC")]

def item(uid):
    with db() as c:
        r=c.execute("SELECT * FROM items WHERE id=?",(uid,)).fetchone()
        check(r,"Unbekannter Bibliothekseintrag")
        return dict(r),json.loads(r["info"]),ROOT/uid

def edit(uid,**kw):
    with db() as c:
        for k,v in kw.items():
            check(k in ("title","tags","fav","used","info"),"Ungültiges Feld")
            c.execute(f"UPDATE items SET {k}=? WHERE id=?",(v,uid))

def remove(uid):
    _,_,path=item(uid)
    with db() as c:
        c.execute("DELETE FROM items WHERE id=?",(uid,))
        c.execute("DELETE FROM kv WHERE k LIKE ?",("opt/"+uid+"/%",))
    shutil.rmtree(path)

class Budget:
    def __init__(self):
        self.seen=set()
        self.total=0

    def add(self,name,size):
        name=clean(name)
        self.total+=size
        check(0<=size<=MAX_FILE and self.total<=MAX_TOTAL and len(self.seen)<MAX_FILES,"Paketlimit überschritten")
        check(name.casefold() not in self.seen,"Doppelte Datei: "+name)
        self.seen.add(name.casefold())
        return name

def copy_bytes(stream,dst,size):
    dst.parent.mkdir(parents=True,exist_ok=True)
    with dst.open("xb") as f:
        while size:
            block=stream.read(min(1<<20,size))
            check(block,"Abgeschnittene Datei")
            f.write(block)
            size-=len(block)

def files(src):
    for base,dirs,names in os.walk(src,followlinks=False):
        for d in dirs:
            check(not (Path(base)/d).is_symlink(),"Verzeichnislink nicht erlaubt")
            clean((Path(base)/d).relative_to(src).as_posix())
        for n in names:
            p=Path(base)/n
            check(stat.S_ISREG(p.lstat().st_mode),"Nur reguläre Dateien erlaubt")
            yield p,p.relative_to(src).as_posix()

def copy_tree(src,dst):
    check(not dst.resolve().is_relative_to(src.resolve()),"Quelle enthält die Bibliothek")
    budget=Budget()
    for path,name in files(src):
        size=path.stat().st_size
        with open(path,"rb",opener=lambda p,f: os.open(p,f|os.O_NOFOLLOW)) as f:
            copy_bytes(f,dst/budget.add(name,size),size)

def unpack(src,dst):
    budget=Budget()
    check(src.stat().st_size<=MAX_TOTAL,"Archiv zu groß")
    with zipfile.ZipFile(src) as z:
        check(len(z.infolist())<=MAX_FILES,"Zu viele Einträge")
        for entry in z.infolist():
            check(not stat.S_ISLNK(entry.external_attr>>16),"Archiv enthält Link")
            if entry.is_dir():
                clean(entry.filename.rstrip("/"))
                continue
            name=budget.add(entry.filename,entry.file_size)
            with z.open(entry) as f:
                copy_bytes(f,dst/name,entry.file_size)
                check(not f.read(1),"Ungültige Dateigröße")

def export(uid,target):
    row,info,path=item(uid)
    target=Path(target).absolute()
    check(not target.resolve().is_relative_to(ROOT.resolve()),"Export außerhalb der Bibliothek wählen")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for p,n in files(path):
            if n not in ("auralis.json",".aur-preview.jpg"):
                z.write(p,n)
        z.writestr("auralis.json",json.dumps(dict(format=1,name=row["title"],tags=row["tags"],
            type=row["kind"],author=info["author"],version=info["version"],license=info["license"],
            file=info["file"],preview=info["preview"],parameters=info["parameters"],source=info["source"])))

def install(source):
    from .projects import inspect, thumbnail
    src=Path(source).expanduser().absolute()
    check(not src.is_symlink(),"Keine symbolischen Links importieren")
    if src.name=="project.json":
        src=src.parent
    uid=uuid.uuid4().hex
    with tempfile.TemporaryDirectory(dir=HOME) as t:
        path=Path(t)/"data"
        path.mkdir()
        ext=src.suffix.lower()
        if src.is_dir():
            copy_tree(src,path)
        elif ext in (".aur",".zip"):
            unpack(src,path)
            top=list(path.iterdir())
            if len(top)==1 and top[0].is_dir():
                path=top[0]
        else:
            check(src.is_file() and ext in IMAGES|VIDEOS,"Bitte einen Projektordner oder eine Mediendatei wählen")
            check(src.stat().st_size<=MAX_FILE,"Datei zu groß")
            shutil.copyfile(src,path/clean(src.name))
            dump(path/"auralis.json",dict(format=1,name=src.stem,file=src.name,
                  type="video" if ext in VIDEOS else "image"))
        check(not (path/".aur-preview.jpg").exists(),"Reservierter Vorschaudateiname")
        info=inspect(path)
        check(not (path/".aur-preview.jpg").exists(),"Reservierter Vorschaudateiname")
        thumbnail(info,path)
        path.rename(ROOT/uid)
        try:
            with db() as c:
                c.execute("INSERT INTO items VALUES(?,?,?,?,?,?,?,?)",(uid,info["name"],info["type"],
                      info["tags"],0,time.time(),0,json.dumps(info,allow_nan=False)))
        except Exception:
            shutil.rmtree(ROOT/uid)
            raise
    return uid
