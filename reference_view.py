"""Independent, resizable source for PDF questions and image-based choices."""

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import QFrame, QScrollArea, QSplitter, QVBoxLayout, QWidget

import design
from reading import PageImage, reveal_range


class ReferenceView(QWidget):
    def __init__(self, host, area, *, solo, opened, state=None):
        super().__init__()
        self.area = area
        self.solo = solo
        self.zoom = state["zoom"] if state else 100
        self.spans = dict(state["spans"]) if state else {}
        self.axis = None
        self.inline = []
        self.pictures = {}
        index = host.indexOf(area)
        host.removeWidget(area)
        host.insertWidget(index, self, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.bar = design.box(layout, True, "homeBar", pad=(12, 6, 12, 6), gap=6)
        if not solo:
            self.toggle = design.action(self.bar, "원본", self.flip)
        self.minus = design.action(self.bar, "축소", lambda: self.scale(self.zoom - 25))
        self.fit = design.action(self.bar, "폭 맞춤", lambda: self.scale(100))
        self.plus = design.action(self.bar, "확대", lambda: self.scale(self.zoom + 25))
        for btn, title in [
            (self.minus, "원본 축소"),
            (self.fit, "너비에 맞추기"),
            (self.plus, "원본 확대"),
        ]:
            btn.setAccessibleName(title)
            btn.setToolTip(title)
        self.bar.addStretch()
        self.split = QSplitter(Qt.Vertical)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(8)
        self.split.setStyleSheet("QSplitter::handle {background:#D9E4DE;}")
        self.split.setOpaqueResize(False)
        self.split.splitterMoved.connect(self.remember)
        layout.addWidget(self.split, 1)
        self.source = QScrollArea()
        self.source.setObjectName("referenceSource")
        self.source.setWidgetResizable(True)
        self.source.setMinimumSize(150, 110)
        self.source.setStyleSheet(
            "QScrollArea#referenceSource {background:white;border:0;}"
        )
        sheet = QFrame()
        sheet.setStyleSheet("QFrame#sourcePaper {background:white;}")
        sheet.setObjectName("sourcePaper")
        self.paper = QVBoxLayout(sheet)
        self.paper.setContentsMargins(12, 8, 12, 10)
        self.paper.setSpacing(6)
        self.paper.setAlignment(Qt.AlignTop)
        self.source.setWidget(sheet)
        self.split.addWidget(self.source)
        self.split.addWidget(area)
        area.setMinimumSize(350, 165)
        area.setVisible(not solo)
        self.configure(solo or (state["opened"] if state else opened))
        if state:
            self.restore(state["position"])

    def remember(self, *_):
        if self.axis is not None and all(self.split.sizes()):
            self.spans[self.axis] = self.split.sizes()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        axis = Qt.Horizontal if self.width() >= 940 else Qt.Vertical
        if axis != self.axis:
            self.axis = axis
            self.split.setOrientation(axis)
            self.balance()

    def balance(self):
        if not self.solo and not self.source.isHidden():
            default = [520, 480] if self.axis == Qt.Horizontal else [460, 540]
            self.split.setSizes(self.spans.get(self.axis, default))

    def configure(self, opened):
        self.source.setVisible(opened)
        if not self.solo:
            self.toggle.setText("원본 접기" if opened else "원본 보기")
        for w in self.inline:
            w.setVisible(not opened)
        for btn in (self.minus, self.fit, self.plus):
            btn.setVisible(opened)
        self.minus.setEnabled(self.zoom > 75)
        self.plus.setEnabled(self.zoom < 200)
        self.fit.setText("폭 맞춤" if self.zoom == 100 else f"{self.zoom}%")
        if opened:
            self.balance()

    def flip(self):
        self.configure(self.source.isHidden())

    def snapshot(self):
        return {
            "zoom": self.zoom,
            "opened": not self.source.isHidden(),
            "spans": self.spans,
            "position": self.position(),
        }

    def bars(self):
        return self.source.horizontalScrollBar(), self.source.verticalScrollBar()

    def position(self):
        return [
            (bar.value() + bar.pageStep() / 2) / max(1, bar.maximum() + bar.pageStep())
            if bar.value() or (i == 0 and not bar.maximum())
            else 0
            for i, bar in enumerate(self.bars())
        ]

    def restore(self, position):
        def apply():
            for bar, ratio in zip(self.bars(), position, strict=True):
                bar.setValue(
                    round(ratio * (bar.maximum() + bar.pageStep()) - bar.pageStep() / 2)
                )

        QTimer.singleShot(0, self, lambda: QTimer.singleShot(0, self, apply))

    def scale(self, value):
        anchor = self.position()
        self.zoom = max(75, min(value, 200))
        self.configure(True)
        self.reflow()
        self.restore(anchor)

    def reflow(self):
        width = max(1, self.source.viewport().width() - 24)
        for image in self.source.findChildren(PageImage):
            image.setFixedWidth(round(min(width, image.base_width) * self.zoom / 100))

    def watch(self):
        self.source.viewport().installEventFilter(self)
        self.reflow()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self.reflow()
        return super().eventFilter(obj, event)

    def image(self, source, width, clip=None):
        image = PageImage(source, width * 2, clip)
        image.base_width = width
        self.paper.addWidget(image, 0, Qt.AlignHCenter)
        return image

    def jump(self, oid):
        if oid in self.pictures and not self.source.isHidden():
            item = self.pictures[oid]
            reveal_range(self.source, item, item)
        for frame in self.area.findChildren(QFrame, "answerRow"):
            if frame.property("optionId") == oid:
                reveal_range(self.area, frame, frame)
                break
