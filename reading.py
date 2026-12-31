"""Window-local typography and device-pixel rendering for question artwork."""

import os
import re
import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QImage, QPixmap, QTextOption
from PySide6.QtWidgets import QApplication, QLabel, QSizePolicy, QTextEdit


class FormulaText(QTextEdit):
    """Wrap unbroken expressions without inserting characters into copied text."""

    def __init__(self, text, size, color, bold):
        super().__init__()
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(
            f"background:transparent;border:none;padding:0;color:{color};"
            f"font-size:{size}px;font-weight:{700 if bold else 500}"
        )
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.document().setDocumentMargin(0)
        self.setPlainText(text)
        self.document().documentLayout().documentSizeChanged.connect(self.fit)

    def fit(self, size):
        self.setFixedHeight(int(size.height() + 1.99))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit(self.document().size())

    def wheelEvent(self, event):
        event.ignore()


def long_expression(text):
    return re.search(r"[!-~]{30,}", text)


def reveal_range(area, first, last, fallback=None):
    """Scroll only the hidden part into view. Keep the start of tall answers."""

    def adjust():
        if not first.isVisible() or not last.isVisible():
            return
        viewport = area.viewport()
        top = first.mapTo(viewport, first.rect().topLeft()).y()
        end = last.mapTo(viewport, last.rect().bottomLeft()).y() + 1
        if fallback is not None and end - top > viewport.height():
            top = fallback.mapTo(viewport, fallback.rect().topLeft()).y()
            end = top + fallback.height()
        bar = area.verticalScrollBar()
        if top < 0:
            bar.setValue(bar.value() + top - 10)
        elif end > viewport.height():
            distance = min(max(0, top - 10), end - viewport.height() + 10)
            bar.setValue(bar.value() + distance)

    QTimer.singleShot(0, area, lambda: QTimer.singleShot(0, area, adjust))


def configure_renderer():
    # Select the Windows plugin before constructing QApplication. Keep explicit overrides.
    if sys.platform == "win32" and not QApplication.instance():
        os.environ.setdefault("QT_QPA_PLATFORM", "windows:fontengine=freetype")


@lru_cache
def font_family():
    families = []
    for path in sorted((Path(__file__).parent / "assets/fonts").glob("SUITE-*.ttf")):
        families.extend(
            QFontDatabase.applicationFontFamilies(
                QFontDatabase.addApplicationFont(str(path))
            )
        )
    return next((f for f in families if f == "SUITE"), "Malgun Gothic")


def reading_font(size=16, bold=False):
    font = QFont(font_family())
    font.setPixelSize(size)
    font.setWeight(QFont.Weight.Bold if bold else QFont.Weight.Medium)
    font.setHintingPreference(QFont.HintingPreference.PreferVerticalHinting)
    font.setStyleStrategy(
        QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.NoSubpixelAntialias
    )
    return font


def use_font():
    font = reading_font()
    QApplication.setFont(font)
    return font.family()


def pdf_image(path, clip, pixels):
    import pymupdf as pdf

    page, *bounds = clip
    rect = pdf.Rect(bounds)
    scale = pixels / rect.width
    # Align the crop origin to the device grid so rounding never adds a second resize.
    matrix = pdf.Matrix(scale, 0, 0, scale, -rect.x0 * scale, -rect.y0 * scale)
    with pdf.open(path) as doc:
        raster = doc[page].get_pixmap(
            matrix=matrix, clip=rect, alpha=False, colorspace=pdf.csRGB
        )
        return QImage(
            raster.samples,
            raster.width,
            raster.height,
            raster.stride,
            QImage.Format_RGB888,
        ).copy()


class PageImage(QLabel):
    """Keep the original source across monitor and window changes."""

    def __init__(self, source, limit, clip=None):
        super().__init__()
        self.source = source
        self.limit = limit
        self.clip = clip
        self.rendered = None
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setMinimumHeight(1)
        self.setAccessibleName("문제 자료" if clip is None else "원문 자료")

    def showEvent(self, event):
        super().showEvent(event)
        self.render_source()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.render_source()

    def event(self, event):
        result = super().event(event)
        if event.type() == QEvent.DevicePixelRatioChange and self.isVisible():
            self.render_source()
        return result

    def render_source(self):
        dpr = self.devicePixelRatioF()
        target = round(min(self.limit, self.contentsRect().width()) * dpr)
        if target < 1 or self.rendered == (target, dpr):
            return
        if self.clip is not None:
            pix = QPixmap.fromImage(pdf_image(self.source, self.clip, target))
        else:
            pix = self.source.scaledToWidth(target, Qt.SmoothTransformation)
        pix.setDevicePixelRatio(dpr)
        self.rendered = target, dpr
        self.setPixmap(pix)
        self.setFixedHeight(max(1, int(pix.height() / dpr + 0.999)))
