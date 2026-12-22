"""Responsive Qt grid. Only the hovered wallpaper runs a preview process."""
import json
from .ui import *
from .storage import ROOT

NAMES={"scene":"Szene","video":"Video","image":"Bild","web":"Web"}
class Cards(QStyledItemDelegate):
    def paint(self,p,option,index):
        data=index.data(Qt.UserRole)
        if not data:
            return
        r=option.rect.adjusted(0,0,-15,-16)
        p.save()
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        hover=option.state&QStyle.State_MouseOver
        selected=option.state&QStyle.State_Selected
        p.setBrush(QColor("#272d38" if hover else "#1e212a"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(r,12,12)
        top=r.adjusted(0,0,0,-60)
        path=QPainterPath()
        path.addRoundedRect(QRectF(r),12,12)
        p.setClipPath(path)
        pix=index.data(Qt.DecorationRole)
        if index.row()==self.parent().hover and self.parent().movie:
            pix=self.parent().movie
        if pix and not pix.isNull():
            size=pix.size().scaled(top.size(),Qt.KeepAspectRatioByExpanding)
            dest=QRect(QPoint(),size)
            dest.moveCenter(top.center())
            p.save()
            p.setClipRect(top,Qt.IntersectClip)
            p.drawPixmap(dest,pix)
            p.restore()
        else:
            p.fillRect(top,QColor("#303544"))
            p.setPen(QColor("#9fa7bc"))
            p.drawText(top,Qt.AlignCenter,NAMES.get(data["kind"],"Unbekannt"))
        def text(box,s,color,px=12,bold=False,align=Qt.AlignLeft):
            f=QFont("DejaVu Sans")
            f.setPixelSize(px)
            f.setBold(bold)
            p.setFont(f)
            p.setPen(QColor(color))
            p.drawText(box,align|Qt.AlignVCenter,p.fontMetrics().elidedText(s,Qt.ElideRight,box.width()))
        x,y=r.left(),top.bottom()
        kind=NAMES.get(data["kind"],"?")
        p.setBrush(QColor(13,16,24,185))
        p.setPen(Qt.NoPen)
        badge=QRect(x+12,top.top()+11,58,23)
        p.drawRoundedRect(badge,6,6)
        text(badge,kind,"#f4f6fb",11,True,Qt.AlignCenter)
        fav=QRect(r.right()-41,top.top()+9,31,29)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(fav,14,14)
        text(fav,"★" if data["fav"] else "☆","#ffda83" if data["fav"] else "#ffffff",19,False,Qt.AlignCenter)
        text(QRect(x+14,y+7,r.width()-53,23),data["title"],"#f4f6fb",14,True)
        meta=json.loads(data["info"])
        tag=data["tags"] or ("Wallpaper Engine" if meta["source"]=="WE" else "Lokal")
        text(QRect(x+14,y+29,r.width()-45,21),tag,"#9ca5b8",12)
        text(QRect(r.right()-39,y+6,30,44),"⋯","#b9c0cd",20,False,Qt.AlignCenter)
        if selected:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#77e4c4"),2))
            p.drawRoundedRect(r.adjusted(1,1,-1,-1),11,11)
        p.restore()


class Gallery(QListWidget):
    star=pyqtSignal(str)
    more=pyqtSignal(str)
    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.hover=-1
        self.movie=None
        self.setItemDelegate(Cards(self))
        self.proc=QProcess(self)
        self.proc.readyReadStandardOutput.connect(self.receive)
        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.animate)
        self.entered.connect(self.moved)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.context)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        w=max(200,self.viewport().width()-4)
        width=w//max(1,w//268)
        self.setGridSize(QSize(width,round((width-15)*9/16)+76))

    def load(self,rows,uid):
        self.end()
        self.clear()
        for d in rows:
            i=QListWidgetItem()
            i.setData(Qt.UserRole,d)
            i.setData(Qt.DecorationRole,QPixmap(str(ROOT/d["id"]/".aur-preview.jpg")))
            i.setToolTip("Doppelklick zum Aktivieren")
            self.addItem(i)
            if uid==d["id"]:
                self.setCurrentItem(i)
        if self.currentRow()<0 and self.count():
            self.setCurrentRow(0)

    def context(self,pos):
        i=self.itemAt(pos)
        if i:
            self.setCurrentItem(i)
            self.more.emit(i.data(Qt.UserRole)["id"])

    def mousePressEvent(self,e):
        super().mousePressEvent(e)
        if e.button()==Qt.LeftButton and self.itemAt(e.pos()):
            i=self.itemAt(e.pos())
            r=self.visualItemRect(i)
            if e.x()>r.right()-61:
                if e.y()<r.top()+46:
                    self.star.emit(i.data(Qt.UserRole)["id"])
                elif e.y()>r.bottom()-73:
                    self.more.emit(i.data(Qt.UserRole)["id"])

    def moved(self,index):
        self.end()
        self.hover=index.row()
        self.timer.start(350)

    def animate(self):
        if self.hover>=0 and self.isVisible():
            d=self.item(self.hover).data(Qt.UserRole)
            if d["kind"] in ("scene","video"):
                self.buf=bytearray()
                self.proc.start(str(MAIN),["thumb",d["id"]])

    def receive(self):
        if self.hover<0:
            return
        self.buf.extend(bytes(self.proc.readAllStandardOutput()))
        n=384*216*4
        if len(self.buf)>=n:
            end=(len(self.buf)//n)*n
            data=bytes(self.buf[end-n:end])
            del self.buf[:end]
            self.movie=QPixmap.fromImage(QImage(data,384,216,1536,QImage.Format_RGBA8888))
            self.viewport().update()

    def end(self):
        self.timer.stop()
        self.hover=-1
        if self.proc.state():
            self.proc.terminate()
            if not self.proc.waitForFinished(120):
                self.proc.kill()
                self.proc.waitForFinished(300)
        if self.proc.isOpen():
            self.proc.readAllStandardOutput()
        self.movie=None
        self.viewport().update()

    def leaveEvent(self,event):
        self.end()
        super().leaveEvent(event)
