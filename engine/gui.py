import os,json,subprocess,sys,time,traceback
from pathlib import Path
from .ui import *
from .storage import HOME,ROOT,item,items,edit,remove,put,get,export,obj
from .gallery import Gallery,NAMES
from .panels import Properties,Settings,Map
from .editor import Editor
from .service import call,ensure,config
from .projects import workshop
from .screens import monitors,wayland
from .examples import seed

ICON=MAIN.parent/"packaging/auralis.svg"

def guarded(f):
    def invoke(self,*args,**kwargs):
        try:
            return f(self,*args,**kwargs)
        except Exception as e:
            warn(self,e)
    return invoke

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Auralis")
        self.setWindowIcon(QIcon(str(ICON)))
        self.resize(1250,825)
        self.setMinimumSize(920,630)
        self.setAcceptDrops(True)
        self.tasks=[]
        self.previews=[]
        self.data=items()
        self.screens=[]
        self.last_usage=(time.monotonic(),0)
        self.setCentralWidget(QWidget())
        outer=QHBoxLayout(self.centralWidget())
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(0)
        rail=QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(205)
        outer.addWidget(rail)
        left=QVBoxLayout(rail)
        left.setContentsMargins(16,25,16,22)
        left.setSpacing(5)
        logo=label("")
        logo.setPixmap(QIcon(str(ICON)).pixmap(38,38))
        left.addLayout(row(logo,label("Auralis","brand"),None))
        left.addSpacing(31)
        self.nav=[]
        self.pages=QStackedWidget()
        self.editor=Editor()
        self.editor.saved.connect(self.added)
        for n,(title,icon,page) in enumerate([
              ("Bibliothek","▦",self.library()),("Entdecken","◎",self.discover()),("Importieren","⇩",self.importer()),
              ("Editor","✧",self.editor),("Monitore","▣",self.outputs()),("Einstellungen","⚙",Settings())]):
            if n in (0,3):
                left.addWidget(label("   SAMMLUNG" if not n else "   WERKZEUGE","small"))
                left.addSpacing(5)
            b=button(icon+"    "+title,lambda j=n:self.go(j))
            b.setCheckable(True)
            self.nav.append(b)
            left.addWidget(b)
            self.pages.addWidget(page)
            if n==2:
                left.addSpacing(23)
        left.addStretch()
        left.addWidget(label("   SYSTEM","small"))
        left.addSpacing(8)
        self.system=label("   Keine Messung","sub")
        left.addWidget(self.system)
        left.addWidget(label("   Auralis  0.1.0","sub"))
        content=QVBoxLayout()
        content.setContentsMargins(28,26,22,22)
        content.setSpacing(15)
        outer.addLayout(content,1)
        content.addWidget(self.pages,1)
        bar=QFrame()
        bar.setObjectName("bar")
        self.state=label("Bereit","green")
        self.state.setMinimumWidth(105)
        self.state.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.target=combo(["Alle Monitore"])
        self.target.setMaximumWidth(185)
        self.pause=button("Ⅱ  Pause",lambda:self.send("pause"))
        self.stop=button("■",lambda:self.send("stop",screen=self.screen()))
        self.stop.setToolTip("Hintergrund beenden")
        bar.setLayout(row(self.state,self.pause,self.stop,self.target,button("Vorschau",self.preview),button("Aktivieren",self.apply,True)))
        content.addWidget(bar)
        self.refresh()
        self.go(0)
        self.poll()
        self.watch=QTimer(self)
        self.watch.timeout.connect(self.poll)
        self.watch.start(2500)

    def library(self):
        w=QWidget()
        v=QVBoxLayout(w)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(18)
        self.count=label("","sub")
        v.addLayout(row(label("Bibliothek","title"),self.count,None,button("＋   Importieren",lambda:self.go(2),True)))
        self.search=QLineEdit()
        self.search.setPlaceholderText("Nach Titel oder Tag suchen …")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        self.fav=button("☆  Favoriten",self.refresh)
        self.fav.setCheckable(True)
        self.fav.toggled.connect(lambda x:self.fav.setText("★  Favoriten" if x else "☆  Favoriten"))
        self.kind=combo(["Alle Typen",*NAMES.values()])
        self.order=combo(["Neueste zuerst","Name","Zuletzt verwendet"])
        for c in (self.kind,self.order):
            c.currentIndexChanged.connect(self.refresh)
        v.addLayout(row(self.search,self.fav,self.kind,self.order))
        self.gallery=Gallery()
        self.gallery.star.connect(self.star)
        self.gallery.more.connect(self.menu)
        self.gallery.itemDoubleClicked.connect(lambda _:self.apply())
        self.gallery.currentItemChanged.connect(self.select)
        v.addWidget(self.gallery,1)
        self.empty=label("Keine Treffer. Suche oder Filter zurücksetzen.","sub")
        v.addWidget(self.empty)
        self.current=label("","sub")
        v.addLayout(row(self.current,None,button("Kompatibilität",self.diagnostics),button("Eigenschaften",self.properties)))
        return w

    def page(self,title,desc):
        w=QWidget()
        v=QVBoxLayout(w)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(18)
        v.addWidget(label(title,"title"))
        subtitle=label(desc,"sub")
        subtitle.setWordWrap(True)
        v.addWidget(subtitle)
        return w,v

    def importer(self):
        w,v=self.page("Importieren","Ziehe Projekte, Archive oder einzelne Medien hierher. Auralis arbeitet auf einer privaten Kopie.")
        box=QFrame()
        box.setObjectName("bar")
        h=QVBoxLayout(box)
        h.setContentsMargins(36,42,36,42)
        h.setSpacing(18)
        h.addWidget(label("Projekt oder Medium hinzufügen","brand"))
        h.addWidget(label("Wallpaper Engine  •  project.json, scene.pkg im Ordner, ZIP\nAuralis  •  .aur, Projektordner\nMedien  •  MP4, MKV, WebM, JPEG, PNG, WebP, AVIF","sub"))
        h.addLayout(row(button("Ordner auswählen",self.folder,True),button("Dateien auswählen",self.files),None))
        v.addWidget(box)
        self.importlog=QPlainTextEdit()
        self.importlog.setReadOnly(True)
        self.importlog.setPlaceholderText("Hier erscheint der Importbericht.")
        v.addWidget(self.importlog,1)
        return w

    def discover(self):
        w,v=self.page("Entdecken","Lokal installierte Steam-Workshop-Projekte aus 431960. Weitere Pfade lassen sich unter Einstellungen ergänzen.")
        self.found=QListWidget()
        v.addWidget(self.found)
        v.addLayout(row(button("Erneut suchen",self.scan),None,button("Auswahl importieren",self.discover_import,True)))
        return w

    def outputs(self):
        w,v=self.page("Monitore","Wähle unten den Zielbildschirm und aktiviere die markierte Szene. Ziehen verändert die gespeicherte Übersicht. Der Desktop bestimmt die tatsächlichen Koordinaten.")
        self.map=Map()
        v.addWidget(self.map,1)
        self.assignments=QListWidget()
        self.assignments.setMaximumHeight(160)
        v.addWidget(self.assignments)
        v.addLayout(row(button("Anordnung zurücksetzen",self.resetmap),None,button("Dienst beenden",lambda:self.send("quit"))))
        return w

    def resetmap(self):
        put("layout",{})
        self.map.draw(self.screens)

    def go(self,n):
        if n!=0:
            self.gallery.end()
        self.pages.setCurrentIndex(n)
        for i,b in enumerate(self.nav):
            b.setChecked(n==i)
        if n==1:
            self.scan()
        if n==4:
            self.map.draw(self.screens)

    def scan(self):
        self.found.clear()
        for p in workshop(config().get("workshop")):
            try:
                meta=obj(p/"project.json")
                entry=QListWidgetItem(f'{meta.get("title",p.name)}   ·   {meta.get("type","?")}   ·   {p.name}')
                entry.setData(Qt.UserRole,str(p))
                self.found.addItem(entry)
            except Exception:
                continue
        if not self.found.count():
            self.found.addItem("Keine lokalen Workshop-Projekte gefunden.")

    def discover_import(self):
        i=self.found.currentItem()
        if i and i.data(Qt.UserRole):
            self.enqueue([i.data(Qt.UserRole)])

    def refresh(self,*_,uid=None):
        uid=uid or self.uid()
        self.data=items()
        rows=[d for d in self.data if (not self.fav.isChecked() or d["fav"])
              and (not self.kind.currentIndex() or self.kind.currentText()==NAMES.get(d["kind"]))
              and self.search.text().lower() in (d["title"]+" "+d["tags"]).lower()]
        if self.order.currentIndex()==1:
            rows.sort(key=lambda d:d["title"].casefold())
        if self.order.currentIndex()==2:
            rows.sort(key=lambda d:-d["used"])
        self.count.setText(f"{len(rows)} Wallpaper")
        self.empty.setVisible(not rows)
        self.gallery.load(rows,uid)

    def select(self,i,_):
        self.current.setText("Auswahl   ·   "+i.data(Qt.UserRole)["title"][:28] if i else "Keine Auswahl")

    def uid(self):
        i=self.gallery.currentItem()
        return i.data(Qt.UserRole)["id"] if i else None

    def star(self,uid):
        edit(uid,fav=1-item(uid)[0]["fav"])
        self.refresh(uid=uid)

    def menu(self,uid):
        menu=QMenu(self)
        for text,fn in [("Aktivieren",self.apply),("Eigenschaften",self.properties),("Im Editor öffnen",self.open_editor),
                        ("Kompatibilität prüfen",self.diagnostics),("Paket exportieren",self.export),("Entfernen",self.remove)]:
            menu.addAction(text,fn)
        menu.exec_(QCursor.pos())

    @guarded
    def open_editor(self):
        if self.uid() and self.editor.open(self.uid()):
            self.go(3)

    @guarded
    def remove(self):
        uid=self.uid()
        if not uid or QMessageBox.question(self,"Entfernen","Bibliothekskopie und Einstellungen löschen?")!=QMessageBox.Yes:
            return
        a=get("assign",{})
        if uid in a.values():
            put("assign",{k:v for k,v in a.items() if v!=uid})
            try:
                call("reload")
            except OSError:
                pass
        remove(uid)
        self.refresh()

    @guarded
    def export(self):
        name=QFileDialog.getSaveFileName(self,"Neues Paket","Wallpaper.aur","Auralis (*.aur)",options=QFileDialog.DontConfirmOverwrite)[0]
        if name:
            export(self.uid(),name if name.endswith(".aur") else name+".aur")
            self.state.setText("Export abgeschlossen")

    @guarded
    def properties(self):
        if self.uid():
            Properties(self,self.uid(),self.screen())
            self.refresh()

    @guarded
    def diagnostics(self):
        uid=self.uid()
        if not uid:
            return
        r,i,_=item(uid)
        dlg=QDialog(self)
        dlg.setWindowTitle("Kompatibilität")
        dlg.resize(660,500)
        v=QVBoxLayout(dlg)
        v.addWidget(label(r["title"],"title"))
        v.addWidget(label(f'{i["source"]}  •  {i["type"]}  •  Autor {i["author"][:40]}  •  Lizenz {i["license"][:40]}',"sub"))
        txt=QPlainTextEdit("Bildprobe wird im separaten Prozess ausgeführt …")
        txt.setReadOnly(True)
        v.addWidget(txt)
        proc=QProcess(dlg)
        def done(*_):
            try:
                d=json.loads(bytes(proc.readAllStandardOutput()))
                lines=[d["status"]," · ".join(d["versions"]),d.get("device",""),"","Geprüft",*d["features"]]
                if "motion" in d:
                    lines.append("Unterschiedliche Frames: "+("Ja" if d["motion"] else "Nein"))
                if d["issues"]:
                    lines+=["","Hinweise und Einschränkungen",*d["issues"]]
                lines+=["","Laufzeit",self.state.text(),self.state.toolTip()]
                txt.setPlainText("\n".join(lines))
            except Exception:
                txt.setPlainText("Bildprobe fehlgeschlagen. "+bytes(proc.readAllStandardError()).decode(errors="replace")[-2000:])
        proc.finished.connect(done)
        proc.start(str(MAIN),["check",uid,"--size","640x360","--screen",self.screen()])
        QTimer.singleShot(20000,proc.kill)
        dlg.exec_()
        if proc.state():
            proc.kill()
            proc.waitForFinished(600)

    def folder(self):
        d=QFileDialog.getExistingDirectory(self,"Projektordner")
        if d:
            self.enqueue([d])

    def files(self):
        paths=QFileDialog.getOpenFileNames(self,"Wallpaper importieren",filter="Wallpaper (*.zip *.aur project.json *.png *.jpg *.jpeg *.webp *.avif *.mp4 *.mkv *.webm *.mov *.m4v);;Alle Dateien (*)")[0]
        if paths:
            self.enqueue(paths)

    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self,e):
        self.enqueue([url.toLocalFile() for url in e.mimeData().urls() if url.isLocalFile()])
        e.acceptProposedAction()

    def enqueue(self,paths):
        self.go(2)
        idle=not self.tasks
        self.tasks+=paths
        if idle and self.tasks:
            self.process()

    def process(self):
        self.importlog.appendPlainText("Importiere "+self.tasks[0])
        self.proc=QProcess(self)
        self.proc.finished.connect(self.finished)
        self.proc.start(str(MAIN),["import",self.tasks[0]])

    def finished(self,code,*_):
        self.tasks.pop(0)
        uid=bytes(self.proc.readAllStandardOutput()).decode().strip()
        if code or not uid:
            self.importlog.appendPlainText("Fehler • "+bytes(self.proc.readAllStandardError()).decode(errors="replace")[-1000:])
        else:
            self.importlog.appendPlainText("Hinzugefügt • "+item(uid)[0]["title"])
            self.refresh(uid=uid)
        self.proc.deleteLater()
        if self.tasks:
            self.process()
        elif uid and not code:
            self.added(uid)

    def added(self,uid):
        self.search.clear()
        self.kind.setCurrentIndex(0)
        self.fav.setChecked(False)
        self.refresh(uid=uid)
        self.go(0)

    def screen(self):
        return self.target.currentData() or "*"

    @guarded
    def preview(self):
        if self.uid():
            with (HOME/"preview.log").open("wb") as fd:
                self.previews.append(subprocess.Popen([str(MAIN),"preview",self.uid(),"--screen",self.screen()],stderr=fd,stdout=fd,start_new_session=True))
            self.state.setText("Vorschau gestartet")

    @guarded
    def apply(self):
        if not self.uid():
            return
        if not self.screens:
            warn(self,"Keine Desktop-Ausgabe erkannt. Für eine Fensteransicht die Vorschau verwenden.")
            return
        ensure()
        self.send("apply",uid=self.uid(),screen=self.screen())

    @guarded
    def send(self,cmd,**args):
        call(cmd,**args)
        self.poll()

    def usage(self,pids):
        now=time.monotonic()
        rss=ticks=0
        for pid in [os.getpid()]+pids:
            try:
                stats=Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()
                ticks+=int(stats[11])+int(stats[12])
                rss+=int(stats[21])*os.sysconf("SC_PAGE_SIZE")
            except (OSError,ValueError,IndexError):
                continue
        last,old=self.last_usage
        cpu=max(0,(ticks-old)/max(.01,now-last)/os.sysconf("SC_CLK_TCK")*100)
        self.last_usage=(now,ticks)
        self.system.setText(f"   {rss/1048576:.0f} MB RAM"+(f"  ·  {cpu:.0f} % CPU" if old else ""))

    def poll(self):
        for p in list(self.previews):
            if p.poll() is not None:
                self.previews.remove(p)
                if p.returncode:
                    warn(self,"Vorschau fehlgeschlagen. "+(HOME/"preview.log").read_bytes()[-900:].decode(errors="replace"))
        try:
            state=call("status")
            screens=state["screens"]
        except (OSError,ValueError):
            state=dict(jobs={},paused=False,auto=False,assign={})
            try:
                screens=monitors()
            except Exception:
                screens=[]
        if self.screens!=screens or self.target.itemData(0) is None:
            current=self.screen()
            self.screens=screens
            self.target.clear()
            self.target.addItem("Alle Monitore","*")
            for m in screens:
                self.target.addItem(m["id"],m["id"])
            if len(screens)>1 and not wayland():
                self.target.addItem("Übergreifend","Span")
            self.target.setCurrentIndex(max(0,self.target.findData(current)))
            if self.pages.currentIndex()==4:
                self.map.draw(screens)
        self.assignments.clear()
        titles={r["id"]:r["title"] for r in self.data}
        jobs=state["jobs"]
        for m in screens:
            job=jobs.get(m["id"],jobs.get("Span",{}))
            self.assignments.addItem(m["id"]+"    ·    "+titles.get(job.get("uid"),"Inaktiv"))
        errors=[j["error"] for j in jobs.values() if j["error"]]
        self.pause.setEnabled(bool(jobs))
        self.stop.setEnabled(bool(jobs))
        self.pause.setText("Weiter" if state["paused"] else "Ⅱ  Pause")
        self.usage([j["pid"] for j in jobs.values() if j["pid"]]+([state["service"]] if "service" in state else []))
        self.state.setToolTip("\n".join(errors))
        self.state.setText("Fehler • Details per Maus" if errors else "Pausiert" if state["paused"] or state["auto"] else
            f"●  Aktiv auf {len(jobs)}" if jobs else "●  Bereit" if screens else "Keine Anzeige")

    def closeEvent(self,e):
        if self.tasks:
            warn(self,"Import läuft noch.")
            e.ignore()
            return
        self.editor.flush()
        self.editor.stop()
        self.gallery.end()
        e.accept()

def gui():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    app=QApplication([sys.argv[0]])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    seed()
    window=Window()
    window.show()
    return app.exec_()
