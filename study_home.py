"""Study shell. All counts are read from the active Window snapshot."""

import json

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QMenu,
    QProgressBar,
    QSizePolicy,
)

from design import FOREST as P
from design import VERSION, action, box, icon, text
from engine import SUB, UNITS
from labs import LABS
from planner import countdown
from revision import drill

MENU = (
    ("학습 홈", "home"),
    ("개념 교재", "book"),
    ("문제은행", "bank"),
    ("기출 회차", "calendar"),
    ("CBT 모의시험", "exam"),
    ("오답노트", "review"),
    ("학습 분석", "analysis"),
    ("설정 및 백업", "settings"),
)


class ShellSizing(QObject):
    """Change spacing, not text size or user state, on resize."""

    def __init__(self, root, side):
        super().__init__(root)
        self.side = side
        self.home = None
        self.state = None
        root.installEventFilter(self)

    def eventFilter(self, root, event):
        if event.type() == QEvent.Resize:
            self.fit(event.size())
        return False

    def fit(self, size):
        narrow, short = size.width() <= 1010, size.height() < 745
        if self.state == (narrow, short):
            return
        self.state = narrow, short
        self.side.setFixedWidth(196 if narrow else 212)
        if not self.home:
            return
        header, body, content, aside, stats, rows = self.home
        header.setFixedHeight(52 if short else 62)
        x = 20 if narrow else 32
        header.layout().setContentsMargins(x, 0, x, 0)
        body.setSpacing(8 if short else 14)
        body.setContentsMargins(x, 12 if short else 24, x, 12 if short else 32)
        content.setContentsMargins(
            20 if narrow else 24, 13 if short else 24, 16, 13 if short else 24
        )
        content.setSpacing(5 if short else 10)
        aside.setFixedWidth(134 if narrow else 175)
        stats.setContentsMargins(0, 9 if short else 17, 0, 9 if short else 17)
        for i, line in enumerate(rows):
            y = (6 if short else 10) if i == 0 else (8 if short else 16)
            line.setContentsMargins(14 if narrow else 20, y, 12 if narrow else 16, y)


def sidebar(window, layout, section):
    nav = box(layout, name="side", pad=(14, 24, 14, 18), gap=3)
    side = nav.parentWidget()
    sizing = ShellSizing(layout.parentWidget(), side)
    sizing.fit(window.size())
    brand = box(nav, True, pad=(9, 0, 0, 0), gap=10)
    brand.addWidget(icon("brand", 34, P.accent))
    title = box(brand, gap=2, stretch=1)
    text(title, "컴활 튜터", "brand")
    text(title, "COMWHAL · 2급 필기", "tag", P.muted)
    nav.addSpacing(6)
    routes = (
        window.home,
        window.lessons,
        window.bankpage,
        window.papers,
        window.mocks,
        window.notes,
        window.analysis,
        window.settings,
    )
    groups = {0: "학습", 3: "시험", 5: "복습 및 분석"}
    for i, ((name, glyph), route) in enumerate(zip(MENU, routes, strict=True)):
        if i in groups:
            nav.addSpacing(13)
            label = text(nav, groups[i], "meta", P.muted)
            label.setIndent(12)
            nav.addSpacing(2)
        if i == 7:
            nav.addStretch()
        btn = action(nav, name, route, "current" if i == section else "nav", glyph)
        btn.setAccessibleDescription("현재 화면" if section == i else name + " 열기")
        btn.setFixedHeight(39)
    nav.addSpacing(8)
    foot = box(nav, True, "rowLine", pad=(10, 14, 10, 0), gap=6)
    text(foot, "v" + VERSION, "meta", P.muted)
    foot.addStretch()
    dot = QFrame()
    dot.setObjectName("online")
    dot.setFixedSize(6, 6)
    foot.addWidget(dot)
    text(foot, "오프라인", "meta", P.muted)
    return sizing


def topbar(window, main):
    bar = box(main, True, "homeBar", pad=(32, 0, 32, 0), gap=9)
    bar.parentWidget().setFixedHeight(62)
    text(bar, "컴퓨터활용능력 2급", "small", P.muted)
    bar.addWidget(icon("chevron", 14, P.muted))
    text(bar, "학습 홈", "caption")
    bar.addStretch()
    action(bar, "시험 직전 요약", window.cram, "link")
    record_menu(window, bar)
    return bar


def record_menu(window, bar):
    switch = action(
        bar,
        "데모 기록  ▾" if window.demo else "개인 학습  ▾",
        None,
        "mode",
        "user",
    )
    switch.setProperty("demo", window.demo)
    modes = QMenu(switch)
    modes.setObjectName("recordMenu")
    for demo, name in [(False, "개인 학습"), (True, "데모 기록")]:
        choice = modes.addAction(name)
        choice.setCheckable(True)
        choice.setChecked(demo == window.demo)
        choice.setEnabled(demo != window.demo)
        choice.triggered.connect(window.toggle)
    switch.setMenu(modes)
    switch.setToolTip("학습 기록 선택")


def section(layout, title):
    layout.addSpacing(7)
    text(layout, title, "section")


def resume(window, body, unit):
    info = UNITS[unit]
    subject = info["subject_id"]
    units = [k for k, v in UNITS.items() if v["subject_id"] == subject]
    done = all(k in window.read for k in UNITS)
    panel = box(body, True, "sheet", pad=1)
    stripe = QFrame()
    stripe.setObjectName("stripe")
    stripe.setFixedSize(3, 29)
    rail = box(panel, pad=(0, 20, 0, 0))
    rail.addWidget(stripe)
    rail.addStretch()
    content = box(panel, pad=(23, 23, 20, 23), gap=9, stretch=1)
    text(
        content,
        ("전체 단원 읽기 완료" if done else "현재 학습 단원")
        + "   ·   "
        + SUB[subject],
        "caption",
        P.accent,
    )
    text(content, unit[1:] + ". " + info["title"], "heading", wrap=True)
    text(content, info["objectives"], "body", P.muted, wrap=True)
    content.addSpacing(8)
    buttons = box(content, True, gap=8)
    start = action(
        buttons,
        "교재 펼치기" if not done else "교재 다시 보기",
        lambda: window.lesson(unit),
        "lead",
        "arrow",
    )
    start.setLayoutDirection(Qt.RightToLeft)
    lab = next((k for k, v in LABS.items() if v[0] == unit), None)
    if lab:
        action(buttons, "교재 실습", lambda: window.experiment(lab))
    else:
        action(buttons, "단원 OX", lambda: window.check_play(drill(unit=unit)))
    action(buttons, "모의시험", window.mocks)
    buttons.addStretch()
    aside = box(panel, name="aside", pad=(10, 10, 10, 10), gap=4)
    aside.parentWidget().setFixedWidth(164)
    aside.addStretch()
    aside.addWidget(icon("folder", 84, P.accent), 0, Qt.AlignHCenter)
    text(
        aside, f"전체 {len(units)}단원 중 {units.index(unit) + 1}단원", "meta", P.muted
    ).setAlignment(Qt.AlignCenter)
    aside.addStretch()
    return content, aside.parentWidget()


def metrics(window, body):
    body.addSpacing(7)
    title = box(body, True, gap=10)
    text(title, "학습 현황", "section")
    title.addStretch()
    if window.due:
        text(
            title,
            f"오늘 복습할 문제   {len(window.due):,}개",
            "caption",
            P.muted,
        )
        review = action(
            title, "집중 복습", lambda: window.notes("오늘 복습"), "link", "arrow"
        )
        review.setLayoutDirection(Qt.RightToLeft)
        review.setProperty("inline", True)
    stats = box(body, True, "sheet", pad=(0, 17, 0, 17))
    latest = window.exams[0] if window.exams else None
    result = json.loads(latest["result"]) if latest else None
    average = result["average"] if result else None
    items = [
        ("읽은 단원", str(len(window.read)), f"/ {len(UNITS)}단원"),
        (
            "풀어 본 문항",
            f"{sum(bool(e['choice']) for e in window.latest.values()):,}",
            "개",
        ),
        (
            "최근 시험 평균",
            f"{average:g}" if average is not None else "미응시",
            "점" if average is not None else "",
        ),
    ]
    for i, (name, amount, suffix) in enumerate(items):
        if i:
            sep = QFrame()
            sep.setObjectName("divider")
            sep.setFixedWidth(1)
            stats.addWidget(sep)
        col = box(stats, pad=(22, 0, 16, 0), gap=5, stretch=1)
        text(col, name, "caption", P.muted)
        val = box(col, True, gap=6)
        val.setAlignment(Qt.AlignVCenter)
        text(val, amount, "metric" if suffix else "empty", P.ink if suffix else P.muted)
        if suffix:
            text(val, suffix, "body", P.muted)
        val.addStretch()
        if i == 2 and result:
            open_result = action(
                val,
                "결과 보기",
                lambda: window.result(window.store.get(latest["id"])),
                "link",
                "arrow",
            )
            open_result.setLayoutDirection(Qt.RightToLeft)
            open_result.setProperty("inline", True)
            a, b = result["scores"]
            scores = f"컴퓨터 일반 {a}점 · 스프레드시트 일반 {b}점"
            open_result.setToolTip(scores)
            open_result.setAccessibleName("최근 시험 결과 보기")
            open_result.setAccessibleDescription(scores)
    return stats


def table_line(table, heading):
    row = box(
        table,
        True,
        "tableHead" if heading else "rowLine",
        pad=(20, 10 if heading else 15, 16, 10 if heading else 15),
        gap=14,
    )
    columns = []
    for ratio in [12, 7, 10, 0]:
        col = box(row, stretch=ratio)
        if not ratio:
            col.parentWidget().setFixedWidth(97)
        columns.append(col)
    return row, columns


def progress_table(window, body):
    section(body, "과목별 진도")
    table = box(body, name="sheet", pad=1)
    header, columns = table_line(table, True)
    rows = [header]
    for col, name in zip(columns, ("과목", "핵심 문항", "진도")):
        text(col, name, "meta", P.muted)
    for sid, name in SUB.items():
        units = {k for k, v in UNITS.items() if v["subject_id"] == sid}
        read = len(units & window.read)
        count = sum(q["subject"] == sid for q in window.core)
        line, (subject, questions, status, link) = table_line(table, False)
        rows.append(line)
        title = box(subject, True, gap=10)
        badge = box(title, name="subjectIcon", pad=7)
        badge.parentWidget().setFixedSize(34, 34)
        badge.addWidget(icon(sid, 18, P.accent))
        titles = box(title, gap=3, stretch=1)
        text(titles, name, "subject")
        text(titles, f"총 {len(units)}단원", "meta", P.muted)
        text(questions, f"{count:,}문항", "small", P.muted)
        status.setSpacing(7)
        numbers = box(status, True)
        text(numbers, f"{read} / {len(units)}단원", "caption", P.muted)
        numbers.addStretch()
        text(numbers, f"{100 * read / len(units):.0f}%", "caption")
        bar = QProgressBar()
        bar.setObjectName("progress")
        bar.setAccessibleName(name + " 읽은 단원")
        bar.setTextVisible(False)
        bar.setFixedHeight(6)
        bar.setRange(0, len(units))
        bar.setValue(read)
        status.addWidget(bar)
        btn = action(
            link, "단원 목록", lambda sid=sid: window.lessons(sid), "link", "arrow"
        )
        btn.setLayoutDirection(Qt.RightToLeft)
        btn.setAccessibleName(name + " 단원 목록")
    return rows


def dashboard(window, parent):
    outer = QHBoxLayout()
    outer.setContentsMargins(0, 0, 0, 0)
    parent.addLayout(outer)
    outer.setSpacing(0)
    body = box(outer)
    parent.setSpacing(0)
    parent.addStretch()
    content = body.parentWidget()
    content.setMaximumWidth(1110)
    content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    head = box(body, True, gap=10)
    text(head, "학습 홈", "page")
    head.addStretch()
    if window.demo:
        text(head, "데모 기록은 개인 성적과 분리됩니다", "caption", P.warning)
    else:
        action(
            head,
            f"{countdown(window.days)}   ·   {len(window.today_done)}/{window.goal}문제",
            window.daily,
        )
        action(
            head, "핵심 10문제 풀기", lambda: window.quick_practice(), "lead", "arrow"
        )
    body.addSpacing(1)
    unit = next((k for k in UNITS if k not in window.read), next(iter(UNITS)))
    if not window.demo and window.to_read:
        unit = window.to_read[0]
    lesson, aside = resume(window, body, unit)
    stats = metrics(window, body)
    rows = progress_table(window, body)
    window.sizing.home = (window.top.parentWidget(), body, lesson, aside, stats, rows)
    window.sizing.state = None
    window.sizing.fit(window.size())
