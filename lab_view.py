from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from design import FOREST as theme
from labs import GAPS, LABS, OVERLAPS, chart_data, evaluate, series_layout

HINTS = {
    "bits": "246에서 128을 빼면 118이 남습니다. 나머지 일곱 자리로 118을 만들어 보세요.",
    "net": "PC 60대에 배정할 주소 외에 네트워크 주소와 브로드캐스트 주소도 필요합니다. 62개 이상인 범위 중 가장 작은 것을 고르세요.",
    "format": "44398은 다섯 자리입니다. 맨 앞 한 자리를 0으로 채우지 않고 비워 두려면 ?를 씁니다.",
    "rule": "이름 칸도 점수 칸도 B열과 C열을 더해야 합니다. 열 문자 앞에만 $를 붙여 보세요.",
    "rank": "90점 한 명이 1위, 80점 두 명이 공동 2위입니다. 큰 점수부터 순위를 매기려면 마지막 인수에 0을 넣습니다.",
    "subtotal": "3행을 직접 숨긴 뒤 9와 109를 번갈아 선택하세요. 합계에서 20이 빠지는 쪽이 정답입니다.",
    "axis": "범례에 반 이름이 보인다면 행과 열을 바꿔 보세요. 범례에는 남·여 두 항목만 남아야 합니다.",
    "gap": "반과 반 사이의 거리는 ‘간격 너비’로 조절합니다. 같은 반의 두 막대는 겹친 부분도 빈틈도 없어야 합니다.",
}


class Bars(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(222)
        self.by_rows = False
        self.gap = 150
        self.overlap = 0

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        data = chart_data(self.by_rows)
        colors = [theme.accent, "#D69343", "#4870A4", "#9363a7", theme.ink]
        cats = ["1반", "2반", "3반", "4반", "합계"]
        legend = ["남", "여"]
        if self.by_rows:
            cats, legend = legend, cats
        width = (self.width() - 55) / len(data)
        bottom = self.height() - 30
        scale = (bottom - 40) / 100
        for i, name in enumerate(legend):
            x = 36 + i * 90
            p.fillRect(x, 9, 11, 11, QColor(colors[i]))
            p.setPen(QColor(theme.ink))
            p.drawText(x + 18, 20, name)
        for value in range(0, 101, 25):
            y = int(bottom - scale * value)
            p.setPen(QColor(theme.border))
            p.drawLine(36, y, self.width() - 12, y)
            p.setPen(QColor(theme.muted))
            p.drawText(0, y + 5, str(value))
        size, step = series_layout(self.gap, self.overlap, len(legend))
        for i, group in enumerate(data):
            x = 36 + i * width
            p.drawText(QRectF(x, bottom + 3, width, 25), Qt.AlignCenter, cats[i])
            for j, v in enumerate(group):
                left = x + width * (self.gap / 200 * size + j * step)
                p.fillRect(
                    QRectF(left, bottom - scale * v, width * size, scale * v),
                    QColor(colors[j]),
                )
        p.end()


def line(text, size=16, strong=False):
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.PlainText)
    label.setStyleSheet(
        f"font-size:{size}px;font-weight:{700 if strong else 500};color:{theme.ink};"
    )
    return label


class Lab(QFrame):
    def __init__(self, key):
        super().__init__()
        self.setObjectName("card")
        self.key = key
        _unit, title, task, captions, settings, self.defaults = LABS[key]
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 20, 24, 22)
        box.setSpacing(13)
        top = QHBoxLayout()
        box.addLayout(top)
        top.addWidget(line(title, 23, True), 1)
        reset = QPushButton("초기화")
        reset.setObjectName("secondary")
        reset.clicked.connect(self.reset)
        top.addWidget(reset)
        goal = line(task, 16)
        goal.setStyleSheet(
            f"background:{theme.selected};color:{theme.ink};font-size:16px;padding:13px;border-radius:5px;"
        )
        box.addWidget(goal)
        controls = QHBoxLayout()
        box.addLayout(controls)
        self.choices = []
        for cap, opts, pos in zip(captions, settings, self.defaults, strict=True):
            group = QVBoxLayout()
            controls.addLayout(group, 2 if "수식" in cap else 1)
            group.addWidget(line(cap, 14, True))
            menu = QComboBox()
            menu.setAccessibleName(cap)
            menu.addItems(opts)
            menu.setCurrentIndex(pos)
            menu.currentIndexChanged.connect(self.refresh)
            group.addWidget(menu)
            self.choices.append(menu)
        if key == "bits":
            box.addWidget(
                line(
                    "각 자리를 누르면 0과 1이 바뀝니다. 부호가 있는 수에서는 맨 왼쪽 자리가 부호를 나타냅니다.",
                    14,
                )
            )
        self.grid = QGridLayout()
        self.grid.setSpacing(1)
        box.addLayout(self.grid)
        self.cells = {}
        self.bars = None
        if key in ("axis", "gap"):
            self.bars = Bars()
            box.addWidget(self.bars)
        self.result = line("", 18, True)
        self.reason = line("")
        box.addWidget(self.result)
        box.addWidget(self.reason)
        self.check = QPushButton("과제 확인")
        self.check.setObjectName("lead")
        self.check.clicked.connect(self.judge)
        self.message = line("", 16, True)
        footer = QHBoxLayout()
        box.addLayout(footer)
        footer.addWidget(self.check)
        footer.addWidget(self.message, 1)
        self.refresh()

    def flip(self, position):
        menu = self.choices[position // 4]
        menu.setCurrentIndex(menu.currentIndex() ^ (8 >> (position % 4)))

    def reset(self):
        for menu, pos in zip(self.choices, self.defaults, strict=True):
            menu.setCurrentIndex(pos)
        self.refresh()

    def judge(self):
        self.message.setStyleSheet(
            f"font-size:15px;color:{theme.accent if self.ok else theme.warning};padding-left:8px;"
        )
        self.message.setText("정답입니다." if self.ok else HINTS[self.key])

    def refresh(self):
        args = [menu.currentIndex() for menu in self.choices]
        rows, marks, result, reason, self.ok = evaluate(self.key, *args)
        self.message.clear()
        self.result.setText(result)
        self.reason.setText(reason)
        if self.bars:
            self.bars.by_rows = self.key == "axis" and args[0] == 1
            if self.key == "gap":
                self.bars.gap = GAPS[args[0]]
                self.bars.overlap = OVERLAPS[args[1]]
            self.bars.setAccessibleDescription(result)
            self.bars.update()
        for i, row in enumerate(rows):
            for j, text in enumerate(row):
                pos = i, j
                if pos not in self.cells:
                    if self.key == "bits" and i:
                        cell = QPushButton()
                        cell.clicked.connect(lambda checked=False, j=j: self.flip(j))
                    else:
                        cell = line("")
                        cell.setAlignment(Qt.AlignCenter)
                    self.cells[pos] = cell
                    self.grid.addWidget(cell, i, j)
                    self.grid.setColumnStretch(j, 1)
                cell = self.cells[pos]
                cell.setText(text)
                mark = pos in marks or (self.key == "bits" and i and text == "1")
                bg, fg = (
                    (theme.ink, theme.surface)
                    if not i
                    else (theme.warning_bg, theme.warning)
                    if mark
                    else (theme.subtle, theme.ink)
                )
                cell.setAccessibleName(("강조 " if mark else "") + text)
                cell.setStyleSheet(
                    f"background:{bg};color:{fg};font-size:16px;font-weight:{700 if mark or not i else 500};padding:8px 1px;"
                )
