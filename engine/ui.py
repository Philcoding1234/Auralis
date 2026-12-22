from PyQt5.QtCore import Qt,QSize,QTimer,QPoint,QRect,QRectF,QProcess,QByteArray,pyqtSignal
from PyQt5.QtWidgets import *
from PyQt5.QtGui import QPixmap,QIcon,QPainter,QPainterPath,QColor,QFont,QImage,QPen,QCursor
from .service import MAIN
from .projects import vec

STYLE="""
QWidget {font: 10pt 'DejaVu Sans'; color:#e7eaf1; background:#14161c;}
QFrame#rail, #rail QWidget {background:#101116;}
QFrame#rail{border-right:1px solid #282b32;}
QLabel {background:transparent;}
QLabel#title{font-size:25px;font-weight:700;letter-spacing:-.7px;}
QLabel#brand{font-size:21px;font-weight:700;}
QLabel#sub {color:#989fac;font-size:12px;}
QLabel#small {color:#8992a4;font-weight:600;font-size:10px;letter-spacing:1.6px;}
QLabel#green {color:#69e8c1;font-size:12px;}
QPushButton, QToolButton, QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox, QPlainTextEdit, QTextBrowser {
 background:#20232c;border:1px solid #333744;padding:9px 12px;border-radius:8px;
 selection-background-color:#33655f;}
QPushButton:hover, QComboBox:hover,QToolButton:hover {background:#2c303a;}
QPushButton:disabled {color:#616678;}
QPushButton#primary {background:#76e6c6;color:#0b211e;font-weight:700;border:1px solid #76e6c6;}
QPushButton#primary:hover {background:#a0f4dc;}
#rail QPushButton {border:none;text-align:left;padding:13px 10px;color:#a8afbf;background:transparent;}
#rail QPushButton:hover {background:#1b1f26;color:white;}
#rail QPushButton:checked {background:#193631;color:#7ce6cb;font-weight:600;}
QComboBox::drop-down{border:none;width:15px;}
QComboBox QAbstractItemView,QMenu {background:#232630;selection-background-color:#285752;padding:6px;}
QMenu::item{padding:9px 19px;}
QMenu::item:selected {background:#285752;}
QScrollArea,QListWidget,QListView,QStackedWidget {border:0;}
QListWidget::item {padding:8px;}
QListWidget::item:selected {background:#22473f;border-radius:6px;}
QScrollBar:vertical {width:8px;background:transparent;}
QScrollBar::handle:vertical {background:#3a3f4b;border-radius:4px;min-height:32px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QSlider::groove:horizontal{height:5px;border-radius:2px;background:#313743;}
QSlider::sub-page:horizontal{background:#57c7a6;}
QSlider::handle:horizontal{background:#9dfbe0;width:14px;margin:-5px 0;border-radius:7px;}
QCheckBox {spacing:10px;padding:5px 0;}
QCheckBox::indicator {width:16px;height:16px;border:1px solid #465060;background:#222731;border-radius:4px;}
QCheckBox::indicator:checked {background:#6ce4bd;border:2px solid #387a6c;}
QFrame#bar{background:#1b1e26;border:1px solid #2d323e;border-radius:12px;}
#bar QLabel {background:transparent;}
QToolTip{background:#292c35;color:white;border:1px solid #505662;padding:4px;}
"""

def label(text,style=""):
    w=QLabel(str(text))
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(style)
    return w

def button(text,slot,primary=False):
    w=QPushButton(text)
    w.setCursor(Qt.PointingHandCursor)
    w.clicked.connect(lambda _:slot())
    w.setAutoDefault(False)
    if primary:
        w.setObjectName("primary")
    return w

def row(*widgets):
    h=QHBoxLayout()
    h.setSpacing(10)
    for w in widgets:
        if w is None:
            h.addStretch()
        elif isinstance(w,QLayout):
            h.addLayout(w)
        else:
            h.addWidget(w)
    return h

def combo(names,selected=None):
    w=QComboBox()
    w.addItems(names)
    if selected in names:
        w.setCurrentText(selected)
    return w

def scroll(widget):
    s=QScrollArea()
    s.setWidgetResizable(True)
    s.setWidget(widget)
    return s

def warn(parent,msg):
    box=QMessageBox(QMessageBox.Warning,"Auralis","",QMessageBox.Ok,parent)
    box.setTextFormat(Qt.PlainText)
    box.setText(str(msg)[:2500])
    box.exec_()

def colorbutton(value,callback):
    rgb=vec(value)[:3]
    c=QColor.fromRgbF(*[max(0,min(1,x)) for x in rgb]) if len(rgb)==3 else QColor("#ffffff")
    def update():
        btn.setText(c.name())
        btn.setStyleSheet("border-left:18px solid "+c.name()+";")
    def choose():
        nonlocal c
        new=QColorDialog.getColor(c,btn)
        if new.isValid():
            c=new
            update()
            callback(c)
    btn=button("",choose)
    update()
    return btn

def slider(v,lo,hi,changed,step=.01):
    w=QSlider(Qt.Horizontal)
    w.setRange(round(lo/step),round(hi/step))
    w.setValue(round(v/step))
    display=label(f"{v:.2f}","sub")
    display.setFixedWidth(54)
    def update(n):
        display.setText(f"{n*step:.2f}")
        changed(round(n*step,4))
    w.valueChanged.connect(update)
    return row(w,display)

def clear(layout):
    while layout.count():
        entry=layout.takeAt(0)
        if entry.widget():
            entry.widget().deleteLater()
        elif entry.layout():
            clear(entry.layout())
