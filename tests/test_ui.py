import os,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from PyQt5.QtTest import QTest

class NativeUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"]="offscreen"
        from engine.gui import QApplication,STYLE
        cls.app=QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLE)

    def test_library_and_editor(self):
        from engine.gui import Window,seed
        from engine.storage import setup,items,item
        from engine.service import MAIN
        from engine.ui import Qt,QTimer,QApplication,QDialog
        setup()
        seed()
        w=Window()
        w.show()
        try:
            QTest.qWait(120)
            w.search.setText("Fjord")
            self.assertEqual(w.gallery.count(),1)
            w.star(w.uid())
            w.fav.click()
            self.assertEqual(w.gallery.count(),1)
            w.fav.click()
            w.gallery.moved(w.gallery.model().index(0,0))
            for _ in range(40):
                QTest.qWait(80)
                if w.gallery.movie:
                    break
            self.assertIsNotNone(w.gallery.movie)
            w.gallery.end()
            QTimer.singleShot(100,lambda:QApplication.activeModalWidget().reject())
            w.properties()
            w.go(3)
            for _ in range(36):
                QTest.qWait(80)
                if w.editor.latest:
                    break
            self.assertIsNotNone(w.editor.latest)
            w.editor.add.setCurrentText("Kreis")
            w.editor.addlayer()
            w.editor.drag(220,180)
            w.editor.addkey()
            self.assertEqual(w.editor.layers[-1]["keys"][0]["x"],220)
            w.editor.history(w.editor.undo,w.editor.redo)
            self.assertFalse(w.editor.layers[-1]["keys"])
            w.editor.history(w.editor.redo,w.editor.undo)
            w.editor.title.setText("Studio-Test")
            w.editor.save()
            self.assertEqual(item(w.uid())[0]["title"],"Studio-Test")
            for n in (1,2,4,5):
                w.go(n)
                QTest.qWait(40)
                self.assertFalse(w.grab().isNull())
        finally:
            w.close()
