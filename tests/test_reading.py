import tempfile
import unittest
from pathlib import Path

import pymupdf
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from reading import PageImage, configure_renderer, reading_font


class Reading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure_renderer()
        cls.app = QApplication.instance() or QApplication([])

    def test_type(self):
        font = reading_font()
        self.assertEqual(font.family(), "SUITE")
        self.assertEqual(
            font.hintingPreference(), QFont.HintingPreference.PreferVerticalHinting
        )
        self.assertTrue(font.styleStrategy() & QFont.StyleStrategy.NoSubpixelAntialias)

    def test_source_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "page.pdf"
            with pymupdf.open() as doc:
                page = doc.new_page()
                page.insert_text((50, 65), "123456", fontsize=14)
                doc.save(path)
            win = QWidget()
            win.setAttribute(Qt.WA_DontShowOnScreen)
            layout = QVBoxLayout(win)
            raster = QPixmap(180, 40)
            raster.fill(Qt.white)
            items = [
                PageImage(path, 625, [0, 36.2, 40.1, 297.2, 81.8]),
                PageImage(raster, 560),
            ]
            for w in items:
                layout.addWidget(w)
            win.show()
            try:
                for width in [930, 420, 850]:
                    win.resize(width, 500)
                    for _ in range(3):
                        self.app.processEvents()
                    for w in items:
                        dpr = w.devicePixelRatioF()
                        pix = w.pixmap()
                        self.assertFalse(pix.isNull())
                        self.assertEqual(pix.devicePixelRatio(), dpr)
                        self.assertLessEqual(
                            abs(pix.width() - round(min(w.width(), w.limit) * dpr)), 1
                        )
                        self.assertGreaterEqual(w.height() * dpr, pix.height())
                        self.assertLessEqual(w.width(), width)
                    image = items[0].pixmap().toImage()
                    self.assertLess(min(image.constBits().tobytes()), 100)
            finally:
                win.close()
