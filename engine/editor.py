"""Visual layer editor. A separate GL process compiles edited fragments."""
import copy,json,tempfile,shutil,time,os,signal
from .ui import *
from .storage import HOME,item,obj,dump,install,child,check,copy_tree,read
from .examples import write_project,layer
from .shaders import MODES,ART,GENERIC

class Stage(QLabel):
    moved=pyqtSignal(float,float)
    pressed=pyqtSignal()
    def __init__(self):
        super().__init__()
        self.setMinimumSize(320,180)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background:#0b0d12;border-radius:10px;")
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding)

    def mousePressEvent(self,e):
        self.pressed.emit()
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self,e):
        if e.buttons()&Qt.LeftButton:
            w=min(self.width(),self.height()*16/9)
            h=w*9/16
            self.moved.emit((e.x()-(self.width()-w)/2)*1920/w,(e.y()-(self.height()-h)/2)*1080/h)

class Editor(QWidget):
    saved=pyqtSignal(str)
    def __init__(self):
        super().__init__()
        self.work=HOME/"draft"
        self.work.mkdir(exist_ok=True)
        self.undo,self.redo=[],[]
        self.play=True
        self.proc=QProcess(self)
        self.proc.readyReadStandardOutput.connect(self.receive)
        self.proc.readyReadStandardError.connect(self.error)
        self.buf=bytearray()
        self.latest=None
        root=QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        self.title=QLineEdit()
        root.addLayout(row(label("Editor","title"),self.title,button("Neu",self.new),button("↶",lambda:self.history(self.undo,self.redo)),
              button("↷",lambda:self.history(self.redo,self.undo)),button("Als Kopie sichern",self.save,True)))
        self.stage=Stage()
        self.stage.pressed.connect(self.remember)
        self.stage.moved.connect(self.drag)
        self.inspector=QWidget()
        self.form=QFormLayout(self.inspector)
        self.form.setSpacing(8)
        self.list=QListWidget()
        self.list.setMaximumHeight(150)
        self.list.currentRowChanged.connect(self.select)
        self.add=combo(MODES+["Bild","3D-Modell"])
        right=QWidget()
        right.setFixedWidth(285)
        v=QVBoxLayout(right)
        v.setContentsMargins(4,4,0,4)
        v.addWidget(label("EBENEN","small"))
        v.addLayout(row(self.add,button("+",self.addlayer),button("↑",lambda:self.shift(-1)),button("↓",lambda:self.shift(1)),button("−",self.delete)))
        v.addWidget(self.list)
        v.addWidget(scroll(self.inspector))
        left=QVBoxLayout()
        left.addWidget(self.stage,1)
        self.time=QSlider(Qt.Horizontal)
        self.time.setRange(0,999)
        self.time.sliderPressed.connect(lambda:self.toggle(False))
        self.time.valueChanged.connect(self.seek)
        self.clock=label("0.00 s")
        self.playbtn=button("Pause",lambda:self.toggle(not self.play))
        left.addLayout(row(self.playbtn,self.time,self.clock,button("◆ Setzen",self.addkey),button("Leeren",self.delkeys)))
        self.note=label("","sub")
        self.note.setWordWrap(True)
        self.note.setMaximumHeight(65)
        left.addWidget(self.note)
        body=row(left,right)
        body.setStretch(0,1)
        root.addLayout(body,1)
        self.delay=QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.flush)
        self.title.textChanged.connect(self.changed)
        if (self.work/"scene.json").exists():
            self.layers=obj(self.work/"scene.json")["layers"]
            self.title.setText(obj(self.work/"auralis.json")["name"])
            self.reload()
        else:
            self.new()

    def new(self):
        if hasattr(self,"layers") and QMessageBox.question(self,"Neue Szene","Aktuellen Entwurf ersetzen?")!=QMessageBox.Yes:
            return
        shutil.rmtree(self.work)
        self.work.mkdir()
        self.layers=[layer(),layer("Polarlicht")|dict(color="#53ffcb",second="#9784ff")]
        self.title.setText("Meine Szene")
        self.undo.clear()
        self.redo.clear()
        self.reload()

    def open(self,uid):
        r,i,p=item(uid)
        check(i["source"]=="Auralis" and i["type"]=="scene","Für WE-Projekte die Materialregler verwenden.")
        if QMessageBox.question(self,"Editor","Aktuellen Entwurf durch eine Arbeitskopie ersetzen?")!=QMessageBox.Yes:
            return False
        data=obj(child(p,i["file"]))
        shutil.rmtree(self.work)
        self.work.mkdir()
        copy_tree(p,self.work)
        (self.work/".aur-preview.jpg").unlink(missing_ok=True)
        self.layers=data["layers"]
        self.title.setText(r["title"])
        self.undo.clear()
        self.redo.clear()
        self.reload()
        return True

    def remember(self):
        self.undo.append(copy.deepcopy(self.layers))
        self.undo=self.undo[-60:]
        self.redo.clear()

    def history(self,src,dst):
        if src:
            dst.append(self.layers)
            self.layers=src.pop()
            self.reload()

    def reload(self,index=0):
        self.list.clear()
        for d in self.layers:
            self.list.addItem(d["name"]+("  ◆" if d.get("keys") else ""))
        self.list.setCurrentRow(index)
        self.changed()

    def addlayer(self):
        mode=self.add.currentText()
        d=layer(mode)
        if mode in ("Bild","3D-Modell"):
            path=QFileDialog.getOpenFileName(self,mode,filter="OBJ (*.obj)" if mode=="3D-Modell" else "Bild (*.png *.jpg *.jpeg *.webp)")[0]
            if not path:
                return
            name="asset-"+str(time.time_ns())+os.path.splitext(path)[1]
            shutil.copyfile(path,self.work/name)
            if mode=="3D-Modell":
                d.update(obj=name,w=1050,h=1050,spin=.6,camera=2,color="#54e9ce",second="#ffffff")
            else:
                d["image"]=name
        if mode in ("Kreis","Glühen"):
            d.update(w=540,h=540,color="#ffb389")
        self.remember()
        self.layers.append(d)
        self.reload(len(self.layers)-1)

    def shift(self,amount):
        i=self.list.currentRow()
        if 0<=i+amount<len(self.layers):
            self.remember()
            self.layers.insert(i+amount,self.layers.pop(i))
            self.reload(i+amount)

    def delete(self):
        if len(self.layers)>1:
            self.remember()
            self.layers.pop(self.list.currentRow())
            self.reload()

    def edit(self,k,v):
        self.remember()
        self.layers[self.list.currentRow()][k]=v
        self.changed()

    def select(self,i):
        while self.form.rowCount():
            self.form.removeRow(0)
        if i<0:
            return
        d=self.layers[i]
        self.fields={}
        for k,name,lo,hi in (("x","X",-4000,4000),("y","Y",-4000,4000),("w","Breite",1,8000),("h","Höhe",1,8000),
                         ("angle","Drehung",-360,360),("alpha","Deckkraft",0,1),("depth","Parallax",0,10),("count","Partikel",1,500)):
            field=QDoubleSpinBox()
            field.setRange(lo,hi)
            field.setValue(d.get(k,0))
            field.setSingleStep(.05 if hi<=10 else 5)
            field.valueChanged.connect(lambda v,key=k:self.edit(key,v))
            self.fields[k]=field
            self.form.addRow(name,field)
        if d.get("obj"):
            for k,title,lo,hi in [("spin","Rotation / s",-4,4),("camera","Kamera",.8,12)]:
                field=QDoubleSpinBox()
                field.setRange(lo,hi)
                field.setSingleStep(.1)
                field.setValue(d.get(k,1))
                field.valueChanged.connect(lambda v,key=k:self.edit(key,v))
                self.form.addRow(title,field)
        for k,name in [("color","Farbe"),("second","Akzent")]:
            self.form.addRow(name,colorbutton(d.get(k,"#ffffff"),lambda c,key=k:self.edit(key,c.name())))
        blend=combo(["translucent","additive","normal"],d.get("blend"))
        blend.currentTextChanged.connect(lambda v:self.edit("blend",v))
        self.form.addRow("Mischung",blend)
        if not d.get("obj"):
            self.form.addRow(button("Fragmentshader …",self.shader))

    def shader(self):
        d=self.layers[self.list.currentRow()]
        dia=QDialog(self)
        dia.setWindowTitle("GLSL 330 • Fragmentshader")
        dia.resize(680,530)
        v=QVBoxLayout(dia)
        editor=QPlainTextEdit(d.get("frag") or (GENERIC if d.get("image") else ART))
        editor.setFont(QFont("Monospace",10))
        v.addWidget(editor)
        v.addWidget(button("Übernehmen und kompilieren",dia.accept,True))
        if dia.exec_():
            self.edit("frag",editor.toPlainText())

    def drag(self,x,y):
        d=self.layers[self.list.currentRow()]
        for k,n in [("x",x),("y",y)]:
            d[k]=round(n,2)
            w=self.fields[k]
            w.blockSignals(True)
            w.setValue(n)
            w.blockSignals(False)
        self.changed()

    def addkey(self):
        self.remember()
        i=self.list.currentRow()
        d=self.layers[i]
        t=self.time.value()/100
        d["keys"]=[k for k in d.get("keys",[]) if k["t"]!=t]+[dict(t=t,**{k:d[k] for k in ["x","y","w","h","angle","alpha"]})]
        self.reload(i)

    def delkeys(self):
        self.edit("keys",[])
        self.reload(self.list.currentRow())

    def toggle(self,v):
        self.play=v
        self.playbtn.setText("Pause" if v else "Start")
        self.seek()

    def seek(self):
        self.clock.setText(f"{self.time.value()/100:.2f} s")
        if self.proc.state()==QProcess.Running:
            self.proc.write(json.dumps([self.play,self.time.value()/100]).encode()+b"\n")

    def changed(self,*_):
        self.delay.start(120)

    def flush(self):
        self.note.setText("Entwurf lokal gespeichert   •   10 s Schleife   •   Ebene im Bild verschieben")
        write_project(self.work,self.title.text(),self.layers)
        if self.proc.state()==QProcess.Running:
            self.proc.write(b"reload\n")
        elif self.isVisible():
            self.start()

    def start(self):
        if not self.proc.state() and (self.work/"scene.json").exists():
            self.buf.clear()
            self.proc.start(str(MAIN),["studio"])
            if not getattr(self,"wired",False):
                self.proc.started.connect(self.seek)
                self.wired=True

    def showEvent(self,e):
        self.flush()

    def hideEvent(self,e):
        self.stop()

    def stop(self):
        if self.proc.state():
            self.proc.kill()
            self.proc.waitForFinished(800)

    def receive(self):
        self.buf.extend(bytes(self.proc.readAllStandardOutput()))
        n=640*360*4+4
        if len(self.buf)<n:
            return
        end=len(self.buf)//n*n
        frame=bytes(self.buf[end-n:end])
        del self.buf[:end]
        t=int.from_bytes(frame[:4],"little")
        if self.play:
            self.time.blockSignals(True)
            self.time.setValue(t)
            self.time.blockSignals(False)
            self.clock.setText(f"{t/100:.2f} s")
        self.latest=QImage(frame[4:],640,360,2560,QImage.Format_RGBA8888).copy()
        self.stage.setPixmap(QPixmap.fromImage(self.latest).scaled(self.stage.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def error(self):
        self.note.setText(bytes(self.proc.readAllStandardError()).decode(errors="replace")[-350:])

    def save(self):
        try:
            if self.latest:
                self.latest.save(str(self.work/"preview.jpg"))
            self.flush()
            with tempfile.TemporaryDirectory(dir=HOME) as t:
                from pathlib import Path
                p=Path(t)
                for name in ["auralis.json","scene.json","preview.jpg"]+[l[k] for l in self.layers for k in ("image","obj") if l.get(k)]:
                    f=child(self.work,name)
                    if f.is_file():
                        child(p,name).parent.mkdir(parents=True,exist_ok=True)
                        shutil.copyfile(f,child(p,name))
                self.saved.emit(install(p))
        except Exception as exc:
            warn(self,exc)
