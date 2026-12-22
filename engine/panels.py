import os,json,subprocess,re,shutil
from .ui import *
from .storage import get,put,item,obj,edit,child
from .service import config,options,call
from .projects import Resources,number
from .screens import monitors,wayland

class Properties(QDialog):
    def __init__(self,parent,uid,screen):
        super().__init__(parent)
        self.resize(540,680)
        r,i,path=item(uid)
        self.setWindowTitle("Eigenschaften • "+r["title"])
        self.opt=options(uid,screen)
        self.key=f"opt/{uid}/{screen}"
        self.previous=get(self.key)
        root=QVBoxLayout(self)
        root.addWidget(label(r["title"],"title"))
        root.addWidget(label("Alle Ausgänge" if screen=="*" else screen,"green"))
        pane=QWidget()
        form=QFormLayout(pane)
        form.setVerticalSpacing(14)
        root.addWidget(scroll(pane))
        self.title=QLineEdit(r["title"])
        self.tags=QLineEdit(r["tags"])
        form.addRow("Titel",self.title)
        form.addRow("Tags",self.tags)
        fit=combo(["fill","fit","stretch"],self.opt.get("fit"))
        fit.currentTextChanged.connect(lambda v:self.setlim(self.opt,"fit",v))
        form.addRow("Skalierung",fit)
        for k,name,v,lo,hi,kinds in [
            ("speed","Tempo",1,.5,2,["scene","video"]),("brightness","Helligkeit",1,0,2,["image","scene","video"]),
            ("contrast","Kontrast",1,.1,2,["video","image","scene"]),("hue","Farbton",0,-180,180,["scene"]),("bloom","Bloom",0,0,3,["scene"]),("volume","Lautstärke",0,0,1,["video"]),
            ("parallax","Parallax",25,0,160,["scene"]),("particles","Partikel",1,.1,4,["scene"]),
            ("gain","Audioempfindlichkeit",1,0,4,["scene"]),("intensity","Audioeffekt",1,0,3,["scene"])]:
            if i["type"] in kinds:
                form.addRow(name,slider(self.opt.get(k,v),lo,hi,lambda n,key=k:self.setlim(self.opt,key,n)))
        user=self.opt.setdefault("user",{})
        if i["parameters"]:
            form.addRow(label("PROJEKTPARAMETER","small"))
        for k,d in i["parameters"].items():
            if not isinstance(d,dict):
                continue
            initial=user.get(k,d.get("value"))
            name=label(k[:21])
            name.setToolTip(str(d.get("text",k)))
            kind=d.get("type")
            if kind=="color":
                w=colorbutton(initial,lambda c,key=k:self.setlim(user,key," ".join(str(x) for x in c.getRgbF()[:3])))
            elif kind in ("bool","boolean"):
                w=QCheckBox()
                w.setChecked(bool(initial))
                w.toggled.connect(lambda v,key=k:self.setlim(user,key,v))
            elif kind=="slider":
                lo=number(d.get("min",0))
                hi=number(d.get("max",1))
                if hi<=lo or hi-lo>100000:
                    continue
                w=slider(number(initial),lo,hi,lambda v,key=k:self.setlim(user,key,v),max(.001,(hi-lo)/1000))
            elif kind in ("textinput","combo","text"):
                w=QLineEdit(str(initial))
                w.textChanged.connect(lambda v,key=k:self.setlim(user,key,v))
            else:
                continue
            form.addRow(name,w)
        if i["source"]=="WE" and i["type"]=="scene" and i["ready"]:
            try:
                res=Resources(path,config()["assets"])
                for n,o in enumerate(obj(child(path,i["file"]))["objects"]):
                    if not o.get("image"):
                        continue
                    m=obj(res.find(o["image"]))
                    passes=obj(res.find(m["material"]))["passes"]
                    c=passes[0].get("constantshadervalues",{})
                    if c:
                        form.addRow(label(str(o.get("name",n)).upper()[:30],"small"))
                    material=self.opt.setdefault("material",{}).setdefault(str(n),{})
                    for key,v in c.items():
                        if isinstance(v,(int,float)):
                            bound=max(1.,abs(v)*2)
                            form.addRow(label(key[:20]),slider(material.get(key,v),-bound if key.startswith("Scroll") or v<0 else 0,bound,
                                   lambda a,k=key,d=material:self.setlim(d,k,a),max(.001,bound/1000)))
            except Exception as e:
                form.addRow(label(str(e)[:50],"sub"))
            if shutil.which("linux-wallpaperengine") and not wayland():
                ext=QCheckBox("Externer Renderer für vertraute Szenen (X11)")
                ext.setChecked(self.opt.get("external",False))
                ext.toggled.connect(lambda v:self.opt.update(external=v))
                form.addRow(ext)
        root.addLayout(row(button("Abbrechen",self.reject),None,button("Speichern",self.accept,True)))
        if self.exec_():
            put(self.key,self.opt)
            edit(uid,title=self.title.text().strip() or r["title"],tags=self.tags.text())
            try:
                if i["type"]!="scene" or self.opt.get("external") or (self.previous or {}).get("external"):
                    call("reload")
            except OSError:
                pass
        elif self.previous is not None:
            put(self.key,self.previous)
        else:
            from .storage import db
            with db() as c:
                c.execute("DELETE FROM kv WHERE k=?",(self.key,))

    def setlim(self,d,k,v):
        d[k]=v
        put(self.key,self.opt)

class Settings(QWidget):
    def __init__(self):
        super().__init__()
        cfg=config()
        root=QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.addWidget(label("Einstellungen","title"))
        pane=QWidget()
        form=QFormLayout(pane)
        form.setVerticalSpacing(13)
        root.addWidget(scroll(pane))
        self.fields={}
        form.addRow(label("WIEDERGABE","small"))
        self.fps=combo(["15","30","60","120"],str(cfg["fps"]))
        form.addRow("Bilder pro Sekunde",self.fps)
        for k,title in [("hw","Hardwaredecoder automatisch wählen"),("battery","Im Akkubetrieb auf 15 FPS begrenzen"),
                ("fullscreen","Bei aktiver Vollbildanwendung pausieren (X11)"),("pointer","Mausposition für Parallax freigeben (X11)"),
                ("audio","Audioausgabe für Frequenzanalyse erfassen (Pulse / PipeWire)")]:
            w=QCheckBox(title)
            w.setChecked(bool(cfg.get(k)))
            form.addRow("",w)
            self.fields[k]=w
        form.addRow(label("WALLPAPER ENGINE","small"))
        for k,title in [("assets","Assets-Ordner"),("workshop","Workshop / 431960")]:
            w=QLineEdit(cfg[k])
            w.setPlaceholderText("Automatisch" if k=="workshop" else "Optionaler Suchpfad")
            form.addRow(title,row(w,button("…",lambda field=w:field.setText(QFileDialog.getExistingDirectory(self) or field.text()))))
            self.fields[k]=w
        form.addRow(label("SITZUNG","small"))
        from pathlib import Path
        self.auto=Path(os.environ.get("XDG_CONFIG_HOME",Path.home()/".config"))/"autostart/auralis.desktop"
        self.autoCheck=QCheckBox("Hintergrunddienst beim Anmelden starten")
        self.autoCheck.setChecked(self.auto.is_file())
        form.addRow("",self.autoCheck)
        self.result=label("","green")
        form.addRow("",row(button("Änderungen übernehmen",self.save,True),None))
        form.addRow("",self.result)

    def save(self):
        try:
            cfg=dict(fps=int(self.fps.currentText()))
            for k,w in self.fields.items():
                cfg[k]=w.isChecked() if isinstance(w,QCheckBox) else w.text()
            put("config",cfg)
            if self.autoCheck.isChecked():
                self.auto.parent.mkdir(parents=True,exist_ok=True)
                self.auto.write_text('[Desktop Entry]\nType=Application\nName=Auralis\nExec="'+str(MAIN)+'" daemon\n')
            else:
                self.auto.unlink(missing_ok=True)
            try:
                call("reload")
            except OSError:
                pass
            self.result.setText("Gespeichert")
        except Exception as e:
            warn(self,e)

class Map(QGraphicsView):
    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setMinimumHeight(190)
        self.setRenderHint(QPainter.Antialiasing)

    def draw(self,mon):
        self.scene().clear()
        if not mon:
            self.scene().addText("Keine aktive Anzeige erkannt").setDefaultTextColor(QColor("#c1c9d4"))
            return
        saved=get("layout",{})
        for m in mon:
            w,h=m["w"]/8,m["h"]/8
            item_=self.scene().addRect(0,0,w,h,QPen(QColor("#61dec4"),1.7),QColor("#1c3e3e"))
            item_.setPos(*saved.get(m["id"],[m["x"]/8,m["y"]/8]))
            item_.setFlag(QGraphicsItem.ItemIsMovable)
            item_.setData(0,m["id"])
            title=QGraphicsSimpleTextItem(f'{m["id"]}\n{m["w"]} × {m["h"]}',item_)
            title.setBrush(QColor("white"))
            title.setPos(10,10)
        self.fitInView(self.scene().itemsBoundingRect().adjusted(-30,-30,30,30),Qt.KeepAspectRatio)

    def mouseReleaseEvent(self,e):
        super().mouseReleaseEvent(e)
        put("layout",{x.data(0):[x.x(),x.y()] for x in self.scene().items() if x.data(0)})
