import json
import math
import os
import random
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path

from PySide6.QtCore import QDate, QLockFile, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QDesktopServices,
    QKeySequence,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

import design
import planner
import revision
import study_home
from depth import DEPTH
from engine import (
    BOOK,
    CAT,
    EXTERNAL,
    GOALS,
    MIX,
    ROOT,
    SUB,
    UNITS,
    P,
    Store,
    archived,
    assemble,
    content,
    core_question,
    current_note,
    grade,
    mixed_exam,
    pass_gap,
    quick_quota,
    quick_set,
    read_plan,
    review_calendar,
    summary,
    validate,
)
from lab_view import Lab
from labs import LABS
from reading import (
    FormulaText,
    PageImage,
    configure_renderer,
    long_expression,
    reveal_range,
    use_font,
)
from reference_view import ReferenceView
from workshop import LESSONS, Diagram

STYLE = """
* { font-family: "Malgun Gothic"; font-size:15px; font-weight:500; color:#192e39; }
QWidget#base,QScrollArea {background:#f6f6f3;border:none}
QFrame#card {background:white;border:1px solid #dfe7ec;border-radius:7px}
QFrame#hero {background:#e1eee8;border-radius:8px}
QLabel {background:transparent;border:0}
QPushButton,QComboBox,QLineEdit {padding:9px 14px;background:white;border:1px solid #cddbe2;border-radius:6px;font-weight:600}
QComboBox {padding-right:30px}
QComboBox::drop-down {border:none;width:30px}
QComboBox::down-arrow,QDateEdit::down-arrow {image:url("ARROWICON");width:13px;height:10px}
QDateEdit::drop-down {border:none;width:26px;}
QPushButton:hover {background:#e5f6f1;border-color:#27a68b}
QPushButton:focus,QComboBox:focus,QLineEdit:focus {border:2px solid #d49b38}
QPushButton#primary {background:#087665;color:white;border-color:#087665}
QPushButton#primary:hover {background:#055948}
QPushButton#picked {background:#dcf6ef;color:#006654;border-color:#15947c}
QPushButton#flag {background:#fff1d2;color:#865900;border-color:#daa543}
QPushButton:disabled {color:#889aa5;background:#eef2f5}
QProgressBar {height:7px;border:none;border-radius:3px;background:#e7eef3}
QProgressBar::chunk {background:#149781;border-radius:3px}
QScrollBar:vertical {background:#edf2f6;width:12px}
QScrollBar::handle:vertical {background:#b7c7d0;min-height:28px;border-radius:6px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
"""
theme = design.FOREST
green, gray, navy, orange = theme.accent, theme.muted, theme.ink, theme.warning


# Keep archived notes intact. Only condense known stock messages for display.
CAUTION_TEXT = {
    "단원과 연결되는 원리를 연습해 보세요. 2027년 출제 여부나 정답을 보증하는 표시는 아닙니다.": "",
    "예전 프로그램이나 장치에 관한 문제입니다. 당시 메뉴 경로까지 암기할 필요는 없습니다.": "당시 프로그램이나 장치를 기준으로 낸 문제입니다.",
    "Windows 11을 기준으로 공부하세요. 설정 위치나 지원 기능이 달라졌을 수 있습니다.": "Windows 11에서는 설정 위치나 지원 기능이 다를 수 있습니다.",
    "Excel 2021에서 같은 작업을 어떻게 하는지 확인하세요. 예전 화면과 메뉴가 다를 수 있습니다.": "Excel 2021에서는 메뉴 이름이나 위치가 다를 수 있습니다.",
    "제공처 정답으로 채점하되 취약점 분석과 혼합 모의시험에서는 뺐습니다. 보기별 설명을 함께 읽어 보세요.": "자료에 실린 정답으로 채점합니다. 취약점 분석과 혼합 모의시험에서는 제외합니다.",
    "디지털 기술은 용어의 뜻을 중심으로 복습하세요. 과거의 세부 규격과 기능은 출제 범위를 다시 확인하세요.": "당시의 세부 규격과 기능이 2027년 출제 범위에 포함되는지는 아직 확인되지 않았습니다.",
}


def label(layout, text, size=15, color=navy, bold=False):
    w = QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setText(str(text))
    w.setWordWrap(True)
    w.setStyleSheet(
        f"font-size:{size}px;color:{color};font-weight:{700 if bold else 500}"
    )
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(w)
    return w


def study_text(layout, text, size=16, color=navy, bold=False):
    if long_expression(text):
        w = FormulaText(text, size, color, bold)
        layout.addWidget(w)
        return w
    return label(layout, text, size, color, bold)


def row(parent):
    h = QHBoxLayout()
    h.setSpacing(10)
    parent.addLayout(h)
    return h


def card(parent, style="card", pad=21):
    w = QFrame()
    w.setObjectName(style)
    box = QVBoxLayout(w)
    box.setContentsMargins(pad, pad, pad, pad)
    box.setSpacing(11)
    parent.addWidget(w)
    return box


def button(parent, title, fn, style=""):
    w = QPushButton(title.replace("&", "&&"))
    w.setObjectName(style or "secondary")
    w.setCursor(Qt.PointingHandCursor)
    w.clicked.connect(lambda checked=False: fn())
    parent.addWidget(w)
    return w


def combo(parent, items):
    c = QComboBox()
    c.addItems(items)
    c.setMinimumContentsLength(6)
    c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    parent.addWidget(c, 1)
    return c


def bar(parent, value):
    b = QProgressBar()
    b.setObjectName("progress")
    b.setTextVisible(False)
    b.setFixedHeight(7)
    b.setValue(int(value))
    parent.addWidget(b)
    return b


def subject(q):
    return SUB[q["subject"]]


def result_text(r):
    return (
        "합격 기준 충족"
        if r["passed"]
        else ("과락" if min(r["scores"]) < 40 else "평균 미달")
    )


def firstline(q):
    stem = q["stem"].split("①")[0].strip()
    if q["kind"] == "자체 제작":
        stem = stem.removeprefix("다음 설명에 해당하는 용어는?").strip()
    return " ".join(stem.split())


def today(ts):
    return datetime.fromtimestamp(ts).strftime("%Y.%m.%d   %H:%M")


@dataclass(frozen=True)
class SearchPosition:
    query: str
    filters: tuple[str, ...]
    order: tuple[str, ...]
    row: int
    scroll: int
    page_scroll: int


class Window(QMainWindow):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.list_return = None
        self.bank = validate(content())
        self.note_rows, self.note_counts, self.round_count = planner.index_notes(
            self.bank.values()
        )
        try:
            self.excel_evidence = json.loads(
                (P / "excel_evidence.json").read_text("utf8")
            )
            if not isinstance(self.excel_evidence, dict):
                self.excel_evidence = {}
        except (OSError, ValueError):
            self.excel_evidence = {}
        depth_path = P / "depth_links.json"
        self.depth_links = (
            json.loads(depth_path.read_text("utf8")) if depth_path.exists() else {}
        )
        links = P / "lesson_links.json"
        self.lesson_links = (
            json.loads(links.read_text("utf8")) if links.exists() else {}
        )
        self.archive = [q for q in self.bank.values() if archived(q)]
        self.archive_ids = {q["id"] for q in self.archive}
        recent_links = P / "recent_links.json"
        if recent_links.exists():
            recent = json.loads(recent_links.read_text("utf8"))
            self.depth_links.update(recent["depth"])
            self.lesson_links.update(recent["lessons"])

        def usable(k):
            return (
                k in self.bank
                and k not in self.archive_ids
                and not self.bank[k].get("disputed")
            )

        self.depth_links = {
            title: k for title, k in self.depth_links.items() if usable(k)
        }
        self.lesson_links = {
            u: [k for k in ids if usable(k)] for u, ids in self.lesson_links.items()
        }
        self.setWindowTitle(f"컴활 튜터 {design.VERSION}")
        self.resize(1240, 800)
        self.setMinimumSize(960, 620)
        self.setStyleSheet(
            (STYLE + design.styles())
            .replace("Malgun Gothic", use_font())
            .replace("ARROWICON", (ROOT / "assets/arrow.svg").as_posix())
        )
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.demo = False
        self.session = None
        self.review_back = None
        self.shortcuts = []
        for k in ["1", "2", "3", "4", "Left", "Right", "F", "Ctrl+Right", "Ctrl+Left"]:
            key = QShortcut(QKeySequence(k), self)
            key.activated.connect(lambda k=k: self.hotkey(k))
            self.shortcuts.append(key)
        if store.active:
            self.play(store.get(store.active))
        else:
            self.home()

    def page(self, title, section=0, exam=False, *, linked=False):
        if not linked:
            self.review_back = None
        self.source_view = None
        self.analysis_return = 0
        self.timer.stop()
        self.session = None
        for key in self.shortcuts:
            key.setEnabled(False)
        base = QWidget()
        base.setObjectName("base")
        self.setCentralWidget(base)
        layout = QHBoxLayout(base)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        if not exam:
            self.sizing = study_home.sidebar(self, layout, section)
            self.refresh()
        main = QVBoxLayout()
        main.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(main)
        home = not exam and section == 0 and title == "학습 홈"
        if home:
            self.top = study_home.topbar(self, main)
        else:
            self.top = design.box(main, True, "homeBar", pad=(26, 0, 26, 0), gap=10)
            self.top.parentWidget().setFixedHeight(64)
            self.top.addWidget(
                design.icon("exam" if exam else study_home.MENU[section][1], 20, green)
            )
            design.text(self.top, title, "section")
            self.top.addStretch()
            if self.review_back:
                resume = button(self.top, "해설로 돌아가기", self.review_back, "lead")
                resume.setShortcut(QKeySequence("Alt+Left"))
                resume.setToolTip("보던 문제로 돌아갑니다 (Alt+←)")
            elif not exam:
                study_home.record_menu(self, self.top)
        area = QScrollArea()
        area.setWidgetResizable(True)
        self.area = area
        inner = QWidget()
        inner.setObjectName("base")
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(30, 9, 30, 30)
        self.body.setSpacing(16)
        self.body.setAlignment(Qt.AlignTop)
        if home:
            area.setObjectName("homeScroll")
            inner.setObjectName("studyHome")
            self.body.setAlignment(Qt.Alignment())
            self.body.setContentsMargins(0, 0, 0, 0)
        area.setWidget(inner)
        if exam:
            self.workspace = QHBoxLayout()
            self.workspace.setSpacing(0)
            main.addLayout(self.workspace, 1)
            self.workspace.addWidget(area, 1)
            self.body.setContentsMargins(28, 24, 28, 28)
        else:
            main.addWidget(area, 1)
            if not home:
                self.body.setContentsMargins(26, 22, 26, 28)
        self.page_host = self.workspace if exam else main
        return self.body

    def refresh(self):
        attempts = [
            {**dict(e), "unit": self.bank[e["qid"]]["unit"]}
            for e in self.store.events(self.demo)
            if e["qid"] in self.bank
        ]
        old = [e for e in attempts if e["qid"] in self.archive_ids]
        self.archive_latest, _, self.archive_seen, _ = summary(old)
        attempts = [e for e in attempts if e["qid"] not in self.archive_ids]
        self.events = [e for e in attempts if core_question(self.bank[e["qid"]])]
        self.latest, self.wrong, self.seen, self.first = summary(attempts)
        history = self.store.history(self.demo)
        old_ids = self.store.archive_sessions(history) if not self.demo else set()
        self.archive_hist = [x for x in history if x["id"] in old_ids]
        self.hist = [x for x in history if x["id"] not in old_ids]
        self.exams = [x for x in self.hist if x["mode"] != "연습"]
        self.read_stamps = dict(self.store.db.execute("select unit,stamp from reading"))
        self.read = set(self.read_stamps)
        self.pool = [
            q
            for q in self.bank.values()
            if q["id"] not in self.archive_ids and (q["kind"] == "데모") == self.demo
        ]
        self.core = [q for q in self.pool if core_question(q)]
        self.calendar = review_calendar(self.events)
        self.study_day = datetime.fromtimestamp(self.store.now()).date()
        self.exam_date, self.goal = read_plan(self.store.db)
        self.days = (self.exam_date - self.study_day).days if self.exam_date else None
        self.today_done = planner.daily_progress(self.events, self.study_day)
        self.to_read, self.read_goal = planner.reading_tasks(
            self.read_stamps, self.study_day, self.days, self.note_counts
        )
        self.due = [k for k, (day, _) in self.calendar.items() if day <= self.study_day]
        self.review = [
            key
            for key, e in self.latest.items()
            if core_question(self.bank[key]) and (not e["ok"] or e["flag"])
        ]

    def toggle(self):
        self.demo = not self.demo
        self.home()

    def home(self):
        b = self.page("학습 홈")
        study_home.dashboard(self, b)

    def daily(self):
        if self.demo:
            return self.home()
        b = self.page("오늘의 학습 계획", 0)
        b.setSpacing(10)
        button(self.top, "학습 홈", self.home)
        c = design.box(b, name="sheet", pad=15, gap=9)
        h = row(c)
        enabled = QCheckBox("시험일")
        enabled.setChecked(bool(self.exam_date))
        h.addWidget(enabled)
        date_edit = QDateEdit()
        date_edit.setAccessibleName("시험 날짜")
        date_edit.setMinimumWidth(148)
        date_edit.setStyleSheet(
            f"QDateEdit {{background:white;color:{navy};padding:8px 12px;border:1px solid {theme.control};border-radius:6px;}} QDateEdit:disabled {{color:{gray};background:{theme.subtle};}}"
        )
        date_edit.setDisplayFormat("yyyy.MM.dd")
        date_edit.setCalendarPopup(True)
        date_edit.setMinimumDate(QDate(2000, 1, 1))
        day = self.exam_date or self.study_day + timedelta(days=14)
        date_edit.setDate(QDate(day.year, day.month, day.day))
        date_edit.setEnabled(enabled.isChecked())
        enabled.toggled.connect(date_edit.setEnabled)
        h.addWidget(date_edit)
        h.addStretch()
        design.text(h, "하루 목표", "caption")
        goal = combo(h, [f"{n}문제" for n in GOALS])
        goal.setFixedWidth(108)
        goal.setAccessibleName("하루 목표")
        goal.setCurrentIndex(GOALS.index(self.goal))

        def save():
            planned = date_edit.date().toPython() if enabled.isChecked() else None
            if planned and planned < self.study_day:
                return QMessageBox.information(
                    self,
                    "시험일",
                    "오늘이나 앞으로 다가올 날짜를 선택하세요. 시험일을 정하지 않으려면 체크를 해제하세요.",
                )
            self.store.save_plan(planned, GOALS[goal.currentIndex()])
            self.daily()

        button(h, "계획 저장", save, "lead")
        days = self.days
        if days is None:
            guide = "시험일을 정하기 전에는 하루 한 단원씩 추천합니다. 시험일을 저장하면 마지막 하루는 복습에 남겨 둡니다."
        elif days < 0:
            guide = "등록한 시험일이 지났습니다. 새 날짜를 정하거나 시험일 체크를 해제하세요."
        elif days == 0:
            guide = (
                "오늘이 시험일입니다. 시험 직전 요약에서 자주 틀린 개념부터 확인하세요."
            )
        elif days == 1:
            guide = "내일이 시험일입니다. 새 단원은 쉬고 오답과 빈출 개념을 정리하세요."
        else:
            left = len(UNITS) - len(self.read)
            if left > 3 * (days - 1):
                guide = f"D-{days}   ·   남은 {left}개 단원 중 자주 나온 주제부터 하루 3개씩 읽고, 전날에는 복습하세요."
            elif left:
                guide = f"D-{days}   ·   남은 {left}개 단원을 시험 이틀 전까지 나눠 읽고, 전날에는 복습하세요."
            else:
                guide = f"D-{days}   ·   교재를 한 번 다 읽었습니다. 오답과 헷갈린 문제를 다시 풀어 보세요."
        label(c, guide, 15, gray)
        c = design.box(b, name="sheet", pad=15, gap=9)
        count = len(self.today_done)
        remain = max(0, self.goal - count)
        h = row(c)
        design.text(
            h,
            f"{self.study_day.month}월 {self.study_day.day}일   ·   {count} / {self.goal}문제",
            "section",
        )
        h.addStretch()
        if remain:
            button(h, f"{min(10, remain)}문제 풀기", self.daily_practice, "lead")
        else:
            design.text(h, "오늘 목표 달성", "subject", green)
        bar(c, min(100, count * 100 / self.goal))
        label(
            c,
            "같은 유형은 하루에 한 번만 셉니다. OX와 미응답은 목표에 포함되지 않습니다.",
            14,
            gray,
        )
        h = row(c)
        design.text(h, f"오늘 복습   {len(self.due)}문제", "subject")
        h.addStretch()
        if self.due:
            button(h, "복습 시작", lambda: self.notes("오늘 복습"), "link")
        else:
            design.text(h, "오늘 남은 복습이 없습니다.", "small", gray)
        c = design.box(b, name="sheet", pad=15, gap=8)
        h = row(c)
        design.text(h, "오늘 읽을 단원" if self.to_read else "교재 복습", "section")
        h.addStretch()
        button(
            h,
            "시험 직전 요약",
            lambda: self.cram("빈출 10개" if self.round_count else "전체"),
            "lead",
        )
        if self.to_read:
            for unit in self.to_read:
                line = row(c)
                label(line, f"{unit[1:]}   {UNITS[unit]['title']}", 16)
                line.addStretch()
                button(line, "교재 열기", lambda unit=unit: self.lesson(unit), "link")
            label(
                c, "단원 끝에서 ‘읽음 표시’를 누르면 오늘 진도에 반영됩니다.", 14, gray
            )
        elif self.read_goal:
            label(c, "오늘 읽을 단원을 모두 마쳤습니다.", 15, green)
        elif len(self.read) == len(UNITS):
            label(c, "22개 단원을 모두 읽었습니다.", 15, green)
        else:
            label(c, "요약 교재에서 답을 먼저 떠올린 뒤 풀이를 확인하세요.", 15, gray)

    def daily_practice(self):
        self.refresh()
        if self.demo:
            return
        weaker = None
        if self.exams:
            scores = json.loads(self.exams[0]["result"])["scores"]
            if min(scores) < 40 and scores[0] != scores[1]:
                weaker = list(SUB)[scores.index(min(scores))]
        sheet = planner.daily_sheet(
            self.core,
            self.today_done,
            self.seen,
            self.due,
            [p.ids[0] for p in self.recommendations()[:3]],
            self.goal - len(self.today_done),
            weaker,
        )
        if sheet:
            self.start(sheet, "오늘의 학습")
        else:
            self.daily()

    def cram(self, mode="전체", index=0):
        b = self.page("시험 직전 요약", 1)
        button(self.top, "교재 목차", self.lessons)
        if not self.demo:
            button(self.top, "학습 계획", self.daily)
        h = row(b)
        modes = ["전체", *SUB.values()]
        if not self.demo and self.round_count:
            modes += ["빈출 10개", "오답·헷갈림"]
        missed = {k for k in self.review if self.latest[k]["choice"]}
        if mode not in modes:
            mode = "전체"
        for name in modes:
            tab = button(h, name, lambda name=name: self.cram(name), "tab")
            tab.setCheckable(True)
            tab.setChecked(mode == name)
        h.addStretch()
        options = list(planner.notes())
        if mode in SUB.values():
            options = [n for n in options if SUB[UNITS[n.unit]["subject_id"]] == mode]
        elif mode == "빈출 10개":
            options = planner.top_notes(self.note_counts)
        elif mode == "오답·헷갈림":
            options = [
                n for n in options if any(q["id"] in missed for q in self.note_rows[n])
            ]
        if not options:
            panel = design.empty(
                b,
                "연결된 문제가 없습니다.",
                "오답이나 헷갈린 문제와 관련된 요약이 있으면 여기에 표시됩니다.",
            )
            button(panel, "전체 요약 보기", self.cram)
            return
        n = options[index]
        h = row(b)
        button(h, "‹ 이전", lambda: self.cram(mode, index - 1)).setEnabled(index > 0)
        menu = combo(
            h, [f"{i + 1:02}   {item.title}" for i, item in enumerate(options)]
        )
        menu.setAccessibleName("요약 주제")
        menu.setCurrentIndex(index)
        menu.activated.connect(lambda i: self.cram(mode, i))
        button(h, "다음 ›", lambda: self.cram(mode, index + 1)).setEnabled(
            index + 1 < len(options)
        )
        c = design.box(b, name="sheet", pad=22, gap=15)
        h = row(c)
        design.text(
            h,
            f"{index + 1} / {len(options)}    ·    {n.unit[1:]}단원   {UNITS[n.unit]['title']}",
            "caption",
            green,
            wrap=True,
            stretch=1,
        )
        count = self.note_counts[n]
        if not self.demo:
            design.text(
                h,
                f"수록 {self.round_count}회 중 {count}회" if count else "보충 개념",
                "caption",
                gray,
            )
        label(c, n.title, 21, navy, True)
        label(c, n.question, 18)

        def reveal():
            opening = answer.isHidden()
            answer.setVisible(opening)
            show.setText("풀이 접기" if opening else "정답과 풀이 보기")

        show = button(c, "정답과 풀이 보기", reveal, "lead")
        answer = label(c, n.answer, 17)
        answer.setStyleSheet(
            f"background:{theme.subtle};color:{navy};padding:14px;border-left:3px solid {green};font-size:17px"
        )
        answer.hide()
        line = row(c)
        button(line, "단원 교재", lambda: self.lesson(n.unit))
        button(line, "단원 OX", lambda: self.check_play(revision.drill(unit=n.unit)))
        line.addStretch()
        rows = self.note_rows[n] if not self.demo else []
        if mode == "오답·헷갈림":
            rows = [q for q in rows if q["id"] in missed]
        if rows:
            amount = min(5, len({q["group"] for q in rows}))
            button(
                line,
                f"관련 {amount}문제 풀기",
                lambda: self.practice(rows, amount, "시험 직전 복습"),
                "lead",
            )
        if self.round_count and not self.demo:
            label(
                b,
                "최근 10개년 정기 기출·복원 자료 기준입니다. 같은 회차에서 여러 번 나온 주제도 한 번만 셉니다.",
                14,
                gray,
            )

    def lessons(self, sub=None):
        b = self.page("개념 교재", 1)
        button(self.top, "교재 검색", lambda: self.reference(sub))
        button(self.top, "시험 직전 OX", lambda: self.check_menu(sub), "lead")
        toolbar = row(b)
        for key, name in [(None, "전체"), *SUB.items()]:
            tab = button(toolbar, name, lambda key=key: self.lessons(key), "tab")
            tab.setCheckable(True)
            tab.setChecked(sub == key)
        toolbar.addStretch()
        button(toolbar, "시험 직전 요약", self.cram)
        button(
            toolbar,
            "교재 실습",
            lambda: self.experiment("bits" if sub == "computer" else "rule"),
        )
        button(
            toolbar,
            "심화 목차",
            lambda: self.depth_index("U03" if sub == "computer" else "U15"),
            "lead",
        )
        for sid, name in SUB.items():
            if sub and sub != sid:
                continue
            units = [(u, x) for u, x in UNITS.items() if x["subject_id"] == sid]
            table = design.box(b, name="sheet")
            head = design.box(table, True, "tableHead", pad=(18, 14, 18, 14), gap=10)
            head.addWidget(design.icon(sid, 21, green))
            design.text(head, name, "section")
            head.addStretch()
            read = sum(u in self.read for u, _ in units)
            design.text(head, f"{len(units)}개 단원 중 {read}개 읽음", "caption", gray)
            for u, x in units:
                line = design.box(table, True, "rowLine", pad=(18, 14, 16, 14), gap=12)
                design.text(line, u[1:], "subject", green).setFixedWidth(24)
                info = design.box(line, gap=5, stretch=1)
                design.text(info, x["title"], "subject", wrap=True)
                hint = design.text(info, LESSONS[u].title, "small", gray, wrap=True)
                hint.setToolTip(x["objectives"] + "\n" + LESSONS[u].example)
                first = next((k for k, v in LABS.items() if v[0] == u), None)
                if first:
                    button(line, "실습", lambda k=first: self.experiment(k), "link")
                if u in DEPTH:
                    button(
                        line,
                        f"심화 {len(DEPTH[u])}절",
                        lambda u=u: self.depth_index(u),
                        "link",
                    )
                btn = button(
                    line,
                    "읽음  ✓" if u in self.read else "학습하기",
                    lambda u=u: self.lesson(u),
                    "picked" if u in self.read else "secondary",
                )
                btn.setFixedWidth(88)
                btn.setAccessibleName(x["title"] + " 열기")

    def reference(self, sub=None):
        b = self.page("교재 검색", 1)
        button(self.top, "목차", lambda: self.lessons(sub))
        h = row(b)
        search = QLineEdit()
        search.setAccessibleName("교재 검색어")
        search.setClearButtonEnabled(True)
        search.setPlaceholderText(
            "함수명이나 용어 입력   예) VLOOKUP, 서브넷, 조건부 서식"
        )
        h.addWidget(search, 1)
        scope = combo(h, ["전체 과목", *SUB.values()])
        scope.setFixedWidth(182)
        subjects = [None, *SUB]
        scope.setCurrentIndex(subjects.index(sub))
        result = QListWidget()
        result.setObjectName("reference")
        result.setAccessibleName("교재 검색 결과")
        result.setUniformItemSizes(True)
        result.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        b.addWidget(result)
        c = design.box(b, name="sheet", pad=18, gap=10)
        b.addStretch()
        caption = label(c, "", 14, green, True)
        title = label(c, "", 19, navy, True)
        body = label(c, "", 16)
        links = row(c)
        matches = []

        def current():
            return matches[result.currentRow()]

        def open_lesson():
            if result.currentRow() < 0:
                return
            item = current()
            if item.depth is None:
                self.lesson(item.unit)
            else:
                self.study_depth(item.unit, item.depth)

        read = button(links, "교재 열기", open_lesson, "lead")
        button(links, "단원 문제", lambda: self.bankpage(current().unit))
        button(
            links,
            "단원 OX",
            lambda: self.check_play(revision.drill(unit=current().unit)),
        )
        links.addStretch()

        def select(i):
            for j in range(3):
                links.itemAt(j).widget().setVisible(i >= 0)
            if i < 0:
                caption.setText("검색 결과 0건")
                title.setText("일치하는 내용이 없습니다.")
                body.setText("검색어를 줄이거나 과목을 ‘전체 과목’으로 바꿔 보세요.")
                return
            item = matches[i]
            caption.setText(
                f"검색 결과 {len(matches)}건    /    {item.unit[1:]}단원   {UNITS[item.unit]['title']}"
            )
            title.setText(item.title)
            body.setText(item.body)
            read.setText("심화 교재 열기" if item.depth is not None else "교재 열기")

        def update():
            result.clear()
            matches[:] = revision.lookup(search.text(), subjects[scope.currentIndex()])
            result.addItems(
                [
                    f"{item.unit[1:]}    {item.category}     {item.title}"
                    for item in matches
                ]
            )
            result.setVisible(bool(matches))
            if matches:
                height = result.sizeHintForRow(0)
                result.setMinimumHeight(10 + min(len(matches), 3) * height)
                result.setMaximumHeight(10 + min(len(matches), 9) * height)
                result.setCurrentRow(0)
            else:
                select(-1)

        result.currentRowChanged.connect(select)
        result.itemActivated.connect(lambda _: open_lesson())
        search.textChanged.connect(update)
        scope.currentIndexChanged.connect(update)
        search.returnPressed.connect(lambda: result.setFocus())
        update()
        search.setFocus()

    def check_menu(self, sub=None):
        b = self.page("시험 직전 OX", 1)
        button(self.top, "목차", lambda: self.lessons(sub))
        c = design.box(b, name="sheet", pad=23, gap=16)
        label(c, "기본 OX", 21, navy, True)
        label(
            c,
            "문장이 모두 맞으면 O, 한 군데라도 틀리면 X를 누르세요. 마지막에 틀린 문제만 다시 풀 수 있습니다.",
            16,
        )
        label(
            c,
            "자체 제작   ·   교재 연습용   ·   시험 성적과 오답노트에는 남지 않습니다.",
            14,
            gray,
        )
        h = row(c)
        button(
            h,
            "무작위 10문제",
            lambda: self.check_play(revision.drill(sub, limit=10)),
            "lead",
        )
        button(
            h,
            f"전체 {len(revision.CHECKS)}문제",
            lambda: self.check_play(revision.drill()),
        )
        if sub:
            label(c, f"무작위 10문제는 {SUB[sub]}에서 고릅니다.", 14, gray)
        for key, name in SUB.items():
            line = design.box(b, True, "sheet", pad=18, gap=12)
            design.text(line, name, "section")
            line.addStretch()
            button(
                line,
                f"{sum(UNITS[q.unit]['subject_id'] == key for q in revision.CHECKS)}문제 풀기",
                lambda key=key: self.check_play(revision.drill(key)),
            )

        deep = design.box(b, name="sheet", pad=18, gap=12)
        h = row(deep)
        label(h, "심화 OX", 19, navy, True)
        h.addStretch()
        button(
            h,
            "심화 40문제",
            lambda: self.check_play(
                random.sample(list(revision.DEEP.values()), len(revision.DEEP))
            ),
            "lead",
        )
        for u, sections in DEPTH.items():
            line = row(deep)
            label(line, UNITS[u]["title"], 16)
            line.addStretch()
            button(
                line,
                f"{len(sections)}문제 풀기",
                lambda u=u: self.check_play(
                    [item for item in revision.DEEP.values() if item.unit == u]
                ),
            )

    def check_play(self, items, index=0, missed=()):
        b = self.page("시험 직전 OX", 1, linked=True)
        button(self.top, "범위 선택", self.check_menu)
        c = design.box(b, name="sheet", pad=24, gap=18)
        if index == len(items):
            label(c, f"{index}문제 중 {index - len(missed)}문제 정답", 23, navy, True)
            if missed:
                button(
                    c,
                    f"틀린 {len(missed)}문제 다시 풀기",
                    lambda: self.check_play(missed),
                    "lead",
                )
                for item in missed:
                    line = design.box(b, name="sheet", pad=18, gap=10)
                    label(line, item.prompt, 17, navy, True)
                    label(line, f"정답 {item.answer}   ·   {item.note}", 16, green)
                    button(
                        line,
                        "심화 예제 보기"
                        if item.depth is not None
                        else UNITS[item.unit]["title"] + " 복습",
                        lambda item=item: (
                            self.study_depth(item.unit, item.depth)
                            if item.depth is not None
                            else self.lesson(item.unit)
                        ),
                        "link",
                    )
            else:
                label(c, "모두 맞혔습니다.", 17, green, True)
                button(c, "문제은행 열기", self.bankpage, "lead")
            return
        item = items[index]
        label(
            c,
            f"{index + 1} / {len(items)}     ·     {UNITS[item.unit]['title']}     ·     자체 제작",
            15,
            green,
            True,
        )
        progress = bar(c, 100 * index / len(items))
        study_text(c, item.prompt, 20, navy, True)
        h = row(c)

        def choose(answer):
            right = answer == item.answer
            for btn in options:
                btn.setEnabled(False)
            label(
                c,
                (
                    "정답입니다."
                    if right
                    else f"내 답 {answer}    ·    정답 {item.answer}"
                ),
                18,
                green if right else orange,
                True,
            )
            note = study_text(c, item.note, 17)
            remaining = missed if right else (*missed, item)
            nxt = button(
                c,
                "다음 문제" if index + 1 < len(items) else "결과 보기",
                lambda: self.check_play(items, index + 1, remaining),
                "lead",
            )
            progress.setValue(round(100 * (index + 1) / len(items)))
            nxt.setShortcut(QKeySequence("Return"))
            nxt.setFocus()
            reveal_range(self.area, note, nxt)

        options = [
            button(h, letter, lambda letter=letter: choose(letter))
            for letter in ("O", "X")
        ]
        for choice in options:
            choice.setShortcut(QKeySequence(choice.text()))
            choice.setMinimumHeight(56)
            choice.setStyleSheet("font-size:24px;font-weight:700")

    def study_depth(self, u, index=0):
        sections = DEPTH[u]
        sec = sections[index]
        b = self.page(f"{u[1:]}   {UNITS[u]['title']}   ·   심화", 1, linked=True)
        button(self.top, "기본 교재", lambda: self.lesson(u))
        h = row(b)
        prev = button(h, "‹ 이전", lambda: self.study_depth(u, index - 1))
        prev.setEnabled(index > 0)
        menu = combo(h, [f"{i + 1:02}   {s.title}" for i, s in enumerate(sections)])
        menu.setCurrentIndex(index)
        menu.activated.connect(lambda i: self.study_depth(u, i))
        nxt = button(h, "다음 ›", lambda: self.study_depth(u, index + 1))
        nxt.setEnabled(index + 1 < len(sections))
        c = card(b, pad=19)
        ref = design.text(
            c,
            f"심화 {index + 1} / {len(sections)}    ·    2027 필기 출제기준 {UNITS[u]['pages']}쪽",
            "caption",
            green,
        )
        ref.setToolTip("교재 대조표 " + ", ".join(map(str, sec.refs)) + "번")
        button(h, "OX 확인", lambda: self.check_play([revision.DEEP[u, index]]))
        label(c, sec.title, 22, navy, True)
        label(c, sec.concept, 17)
        method = label(c, sec.method, 16)
        method.setStyleSheet(
            f"font-size:16px;background:{theme.subtle};padding:12px;border-left:3px solid {green};"
        )
        table = QGridLayout()
        table.setSpacing(2)
        c.addLayout(table)
        for r, values in enumerate(sec.table):
            for j, value in enumerate(values):
                item = QLabel()
                item.setTextFormat(Qt.PlainText)
                item.setText(value)
                item.setWordWrap(True)
                item.setTextInteractionFlags(Qt.TextSelectableByMouse)
                item.setAlignment(Qt.AlignCenter)
                bg = (
                    navy
                    if not r
                    else (
                        theme.selected
                        if j == 0
                        else theme.subtle
                        if r % 2
                        else theme.surface
                    )
                )
                fg = "white" if not r else green if not j else navy
                item.setStyleSheet(
                    f"background:{bg};color:{fg};font-size:15px;font-weight:{600 if not r or not j else 500};padding:7px 3px"
                )
                table.addWidget(item, r, j)
                table.setColumnStretch(j, 1)
        c = card(b, "sheet", 18)
        label(c, "예제   ·   자체 제작", 14, green, True)
        study_text(c, sec.question, 18, navy, True)

        def toggle():
            on = result.isHidden()
            result.setVisible(on)
            explain.setText("풀이 접기" if on else "풀이와 오답 분석 보기")
            if on:
                reveal_range(self.area, explain, result)

        explain = button(c, "풀이와 오답 분석 보기", toggle, "primary")
        result = QWidget()
        solution = QVBoxLayout(result)
        solution.setContentsMargins(0, 4, 0, 5)
        label(solution, sec.solution, 17)
        label(solution, "오답 주의", 15, orange, True)
        label(solution, sec.trap, 16)
        c.addWidget(result)
        result.hide()
        c = card(b, pad=17)
        label(c, "변형 예제   ·   자체 제작", 14, green, True)
        study_text(c, sec.variation, 17, navy, True)

        def toggle_variant():
            on = reasoning.isHidden()
            reasoning.setVisible(on)
            variant.setText("변형 풀이 접기" if on else "변형 풀이 보기")
            if on:
                reveal_range(self.area, variant, reasoning)

        variant = button(c, "변형 풀이 보기", toggle_variant)
        reasoning = label(c, sec.reasoning, 16)
        reasoning.hide()
        q = self.bank.get(self.depth_links.get(sec.title))
        if (
            not self.demo
            and q
            and q["unit"] == u
            and q["kind"] in ("정기 기출", "복원")
            and not q.get("disputed")
        ):
            c = card(b, pad=16)
            h = row(c)
            label(
                h,
                f"관련 {q['kind']}   ·   {q['round']} {q['number']}번",
                16,
                navy,
                True,
            )
            button(h, "기출 풀기", lambda: self.start([q], q["id"]), "picked")
            label(
                c,
                "풀이 결과는 자동으로 저장됩니다.",
                14,
                gray,
            )
        h = row(b)
        button(h, "심화 목차", lambda: self.depth_index(u))
        if index + 1 < len(sections):
            button(h, "다음 절", lambda: self.study_depth(u, index + 1), "primary")

    def depth_index(self, u):
        b = self.page("필기 심화 교재", 1, linked=True)
        button(self.top, "기본 교재", lambda: self.lesson(u))
        h = row(b)
        for key, name in [
            ("U03", "자료 표현"),
            ("U04", "네트워크"),
            ("U15", "함수"),
            ("U17", "데이터 분석"),
        ]:
            tab = button(h, name, lambda key=key: self.depth_index(key), "tab")
            tab.setCheckable(True)
            tab.setChecked(key == u)
        h.addStretch()
        c = card(b, pad=18)
        label(c, UNITS[u]["title"] + f"   ·   {len(DEPTH[u])}개 절", 19, navy, True)
        search = QLineEdit()
        search.setPlaceholderText("이 단원에서 검색")
        search.setClearButtonEnabled(True)
        c.addWidget(search)
        rows = []
        listing = design.box(c)
        for i, sec in enumerate(DEPTH[u]):
            w = button(
                listing,
                f"{i + 1:02}     {sec.title}",
                lambda i=i: self.study_depth(u, i),
                "entry",
            )

            rows.append(
                (
                    w,
                    " ".join(
                        [
                            sec.title,
                            sec.concept,
                            sec.method,
                            sec.question,
                            sec.solution,
                            sec.trap,
                            sec.variation,
                            sec.reasoning,
                            *[" ".join(r) for r in sec.table],
                        ]
                    )
                    .lower()
                    .replace(" ", ""),
                )
            )
        empty = label(c, "이 분야에서 일치하는 내용이 없습니다.", 15, gray)

        def update(text):
            term = text.lower().replace(" ", "")
            for w, s in rows:
                w.setVisible(term in s)
            empty.setVisible(not any(term in s for _, s in rows))

        search.textChanged.connect(update)
        update("")

    def experiment(self, key):
        unit = LABS[key][0]
        b = self.page(f"{unit[1:]}   교재 실습", 1, linked=True)
        button(self.top, "본문으로", lambda: self.lesson(unit))
        keys = list(LABS)
        h = row(b)
        design.text(h, "실습 주제", "subject")
        menu = combo(h, [f"{v[0][1:]}    {v[1]}" for v in LABS.values()])
        menu.setAccessibleName("실습 주제")
        design.text(h, "성적에 반영되지 않습니다.", "caption", gray)
        menu.setCurrentIndex(keys.index(key))
        menu.activated.connect(lambda i: self.experiment(keys[i]))
        b.addWidget(Lab(key))
        label(
            b,
            "다른 화면으로 이동하면 실습 값이 초기화됩니다.",
            14,
            gray,
        )

    def lesson(self, u, *, focus_term=None):
        b = self.page(u[1:] + "   " + UNITS[u]["title"], 1, linked=True)
        chapter = LESSONS[u]
        body, tip, terms = BOOK[u]
        button(self.top, "목차", lambda: self.lessons(UNITS[u]["subject_id"]))
        c = design.box(b, name="sheet", pad=22, gap=13)
        design.text(
            c,
            SUB[UNITS[u]["subject_id"]] + "    /    " + u[1:] + "단원",
            "caption",
            green,
        )
        label(c, chapter.title, 23, navy, True)
        label(c, chapter.intro, 16)
        controls = row(c)
        diagram = Diagram(u)
        c.addWidget(diagram)
        note = label(c, "", 17)

        def show_scene(index):
            diagram.scene = index
            diagram.update()
            note.setText(chapter.scenes[index][1])
            diagram.setAccessibleDescription(note.text())
            for i, w in enumerate(tabs):
                w.setChecked(i == index)

        tabs = []
        for i, (title, _) in enumerate(chapter.scenes):
            w = button(controls, title, lambda i=i: show_scene(i))
            w.setCheckable(True)
            w.setObjectName("tab")
            tabs.append(w)
        controls.addStretch()
        show_scene(0)
        note.setStyleSheet(
            f"background:{theme.subtle};color:{navy};padding:12px;font-size:16px;border-left:3px solid {green};"
        )
        tools = row(b)
        if u in DEPTH:
            button(
                tools,
                f"심화 목차   ·   {len(DEPTH[u])}개 절   ›",
                lambda: self.depth_index(u),
                "picked",
            )
        for key, lab in LABS.items():
            if lab[0] == u:
                button(
                    tools, "실습   /   " + lab[1], lambda key=key: self.experiment(key)
                )
        expected = [q for q in self.pool if q["kind"] == "예상" and q["unit"] == u]
        if expected:
            button(
                tools,
                f"2027 예상 문제 풀기   ·   {len(expected)}문항",
                lambda: self.start(expected, "2027 예상 문제"),
                "lead",
            )
        tools.addStretch()
        c = card(b, pad=19)
        anchors = [("개념", diagram.parentWidget()), ("핵심 정리", c.parentWidget())]
        label(c, chapter.heading, 19, green, True)
        label(c, chapter.extension, 17)
        focus_heading = None
        for topic, description in chapter.points:
            c.addSpacing(6)
            heading = label(c, topic, 16, green, True)
            if focus_term and focus_term in topic.replace("·", " ").split() + [topic]:
                focus_heading = heading
            label(c, description, 16)

        c = card(b, pad=19)
        anchors.append(("응용 예제", c.parentWidget()))
        label(c, "응용 예제", 15, green, True)
        label(c, chapter.example, 19, navy, True)
        study_text(c, chapter.prompt, 17)

        def toggle_steps():
            expanded = steps[0].isHidden()
            for part in steps:
                part.setVisible(expanded)
            reveal.setText("풀이 접기" if expanded else "풀이 보기")
            if expanded:
                reveal_range(self.area, reveal, steps[-1])

        reveal = button(c, "풀이 보기", toggle_steps)
        steps = [label(c, part, 17) for part in chapter.steps]
        for part in steps:
            part.hide()
        c = card(b, pad=20)
        anchors.append(("확인 문제", c.parentWidget()))
        jump = combo(self.top, ["바로 가기"] + [title for title, _ in anchors])
        jump.setFixedWidth(134)
        jump.setAccessibleName("단원 바로 가기")

        def go(i):
            if i:
                self.area.verticalScrollBar().setValue(anchors[i - 1][1].y() - 18)
                jump.setCurrentIndex(0)

        jump.activated.connect(go)
        label(c, "확인 문제   ·   자체 제작   ·   기록 안 함", 14, green, True)
        label(c, chapter.question, 18, navy, True)
        options = []
        explanations = []
        quiz = c.parentWidget()
        reader = self.area

        def check(index):
            correct = chapter.answer
            for k, (btn, desc, frame) in enumerate(options):
                btn.setChecked(k == correct)
                chosen = k == index
                frame.setProperty(
                    "state", "right" if k == correct else "wrong" if chosen else "idle"
                )
                frame.style().unpolish(frame)
                frame.style().polish(frame)
                frame.update()
                color = green if k == correct else orange if chosen else navy
                desc.setStyleSheet(
                    f"color:{color};font-size:16px;font-weight:{700 if k == correct or chosen else 500}"
                )
                note = explanations[k]
                if "옳지 않은" in chapter.question:
                    prefix = "틀린 설명 · 정답" if k == correct else "맞는 설명"
                else:
                    prefix = "정답" if k == correct else "내 답" if chosen else ""
                note.setText(f"{prefix}   {chapter.reasons[k]}".strip())
                note.setStyleSheet(
                    f"color:{green if k == correct else navy};font-size:16px"
                )
                note.show()
            verdict.setText(
                f"정답은 {correct + 1}번입니다."
                if index == correct
                else f"내 답 {index + 1}번    ·    정답 {correct + 1}번"
            )
            verdict.show()

            reveal_range(reader, quiz, quiz, fallback=options[index][2])

        verdict = label(c, "", 16, navy, True)
        verdict.hide()
        for i, title in enumerate(chapter.choices):
            box = design.box(c, name="answerRow", pad=(12, 8, 12, 8), gap=4)
            frame = box.parentWidget()
            frame.setProperty("live", True)
            line = row(box)
            btn = button(line, str(i + 1), lambda i=i: check(i))
            btn.setCheckable(True)
            btn.setAccessibleName(f"{i + 1}번 {title}")
            btn.setObjectName("choice")
            btn.setFixedSize(34, 34)
            desc = label(line, title, 16)
            desc.setAttribute(Qt.WA_TransparentForMouseEvents)
            frame.setCursor(Qt.PointingHandCursor)
            frame.mousePressEvent = lambda e, btn=btn: (
                btn.click() if e.button() == Qt.LeftButton else None
            )
            line.setStretch(1, 1)
            options.append((btn, desc, frame))
            detail = row(box)
            detail.addSpacing(44)
            note_row = label(detail, "", 16, navy)
            note_row.setAttribute(Qt.WA_TransparentForMouseEvents)
            note_row.hide()
            explanations.append(note_row)
        links = [
            self.bank[k]
            for k in self.lesson_links.get(u, [])
            if not self.demo
            and k in self.bank
            and self.bank[k]["unit"] == u
            and not self.bank[k].get("disputed")
            and self.bank[k]["kind"] in ("정기 기출", "복원")
        ]
        if links:
            c = card(b, pad=18)
            label(c, "관련 회차 연습", 18, navy, True)
            label(
                c,
                "회차 문제는 풀이 결과가 자동으로 저장됩니다.",
                14,
                gray,
            )
            for q in links:
                line = row(c)
                label(
                    line,
                    f"{q['kind']}    {q['round']}    {q['number']}번    ·    {q['detail']}",
                    15,
                )
                button(
                    line, "문제 풀기", lambda q=q: self.start([q], q["id"]), "picked"
                )
        elif u == "U06" and not self.demo:
            label(
                b,
                "AI 기초는 예상 문제와 단원 확인 문제로 복습하세요.",
                15,
                gray,
            )
        glossary = QWidget()
        summary_box = QVBoxLayout(glossary)
        summary_box.setContentsMargins(0, 0, 0, 0)

        def toggle_terms():
            expanded = glossary.isHidden()
            glossary.setVisible(expanded)
            more.setText("핵심 용어와 예제 접기   −" if expanded else closed)

        closed = f"핵심 용어 {len(terms)}개와 복습 자료 펼치기   ＋"
        more = button(b, closed, toggle_terms)
        b.addWidget(glossary)
        glossary.hide()
        c = card(summary_box)
        label(c, body, 16, navy, True)
        label(c, tip, 15, gray)
        for key, value in terms.items():
            heading = label(c, key, 16, green, True)
            if focus_heading is None and key == focus_term:
                toggle_terms()
                focus_heading = heading
            label(c, value, 16)
        if focus_heading is not None:
            area = self.area

            def locate():
                if self.area is area:
                    y = focus_heading.mapTo(
                        area.widget(), focus_heading.rect().topLeft()
                    ).y()
                    area.verticalScrollBar().setValue(y - 18)

            QTimer.singleShot(0, area, lambda: QTimer.singleShot(0, area, locate))
        for x in CAT.values():
            if u in x["scope_ids"]:
                c = card(summary_box)
                label(c, x["title"] + "   ·   보충 예제", 17, navy, True)
                for t in (
                    x["definition"],
                    x["example"],
                    *x["common_mistakes"],
                    x["summary"],
                ):
                    label(c, t)

        h = row(b)

        def done():
            with self.store.db:
                self.store.db.execute(
                    "insert or replace into reading values(?,?)", (u, self.store.now())
                )
            self.read.add(u)
            finish.setText("읽음  ✓")
            finish.setEnabled(False)

        finish = button(h, "읽음  ✓" if u in self.read else "읽음 표시", done)
        finish.setEnabled(u not in self.read)
        button(h, "단원 OX", lambda: self.check_play(revision.drill(unit=u)))
        if u != "U22":
            button(h, "다음 단원", lambda: self.lesson(f"U{int(u[1:]) + 1:02}"))
        qs = [
            q
            for q in self.pool
            if q["unit"] == u
            and q["kind"] in ("자체 제작", "데모")
            and q.get("pool") != "transfer"
        ]
        if qs:
            button(
                h,
                "확인 문제 풀기",
                lambda: self.practice(qs, 5, "단원 확인"),
                "primary",
            )
        button(h, "단원 문제은행", lambda: self.bankpage(u))

    def scope_switch(self, b, archive, by_year):
        if self.demo:
            return
        h = row(b)
        description = (
            "2001~2016년  ·  진도와 성적에 반영되지 않습니다."
            if archive
            else "2017~2026년  ·  정기 기출과 상시 복원 문제"
            if by_year
            else "2017~2026년 기출·복원 문제와 자체 제작·예상 문제"
        )
        design.text(h, description, "small", gray, wrap=True, stretch=1)
        if self.archive or self.archive_hist:
            goto = self.papers if by_year else self.bankpage
            button(
                h,
                "기본 학습으로" if archive else "구기출 보관함",
                lambda: goto(archive=not archive),
            )
        if archive:
            button(
                h,
                "문제 검색" if by_year else "회차별 보기",
                lambda: (self.bankpage if by_year else self.papers)(archive=True),
            )
            button(h, "보관 기록", self.archive_history)

    def archive_history(self):
        b = self.page("구기출 풀이 기록", 3)
        button(b, "보관함으로", lambda: self.papers(archive=True))
        label(
            b,
            "구기출과 최근 문제를 함께 풀었던 기록도 원래 점수로 남아 있습니다."
            if self.archive_hist
            else "보관된 풀이 기록이 없습니다.",
            14,
            gray,
        )
        for e in self.archive_hist:
            button(
                b,
                today(e["start"]) + "     " + e["label"] + "    ›",
                lambda e=e: self.result(self.store.get(e["id"])),
                "entry",
            )

    def recommendations(self, sid=None):
        if self.demo:
            return []
        recent = [e for e in self.exams if sid is None or e["id"] <= sid][:3]
        if not recent or (sid is not None and recent[0]["id"] != sid):
            return []
        scores = json.loads(recent[0]["result"])["scores"]
        return revision.priorities(
            self.events,
            self.bank,
            [e["id"] for e in recent],
            scores,
            current=sid is not None,
        )

    def show_plan(self, b, plan, heading):
        if not plan:
            return
        panel = design.box(b, name="sheet")
        head = design.box(panel, True, "tableHead", pad=(16, 12, 16, 12))
        design.text(head, heading, "subject", wrap=True, stretch=1)
        checks = [
            revision.DEEP[p.unit, p.topic] for p in plan if isinstance(p.topic, int)
        ]
        if checks:
            button(
                head,
                f"추천 OX {len(checks)}문제",
                lambda: self.check_play(checks),
                "lead",
            )
        extra = []
        for i, item in enumerate(plan):
            h = design.box(panel, True, "rowLine", pad=(16, 12, 16, 12))
            if i >= 3:
                extra.append(h.parentWidget())
                extra[-1].hide()
            col = design.box(h, gap=5, stretch=1)
            design.text(col, item.title, "subject", wrap=True)
            info = [f"{item.unit[1:]}단원"]
            if item.wrong:
                info.append(f"오답 {item.wrong}개")
                if item.wrong_sessions > 1:
                    info.append(f"{item.wrong_sessions}회 반복 오답")
            if item.flagged:
                info.append(f"맞혔지만 헷갈림 {item.flagged}개")
            design.text(col, "   ·   ".join(info), "small", gray, wrap=True)
            if isinstance(item.topic, int):
                button(
                    h,
                    "심화 예제",
                    lambda item=item: self.study_depth(item.unit, item.topic),
                    "link",
                )
                button(
                    h,
                    "OX 확인",
                    lambda item=item: self.check_play(
                        [revision.DEEP[item.unit, item.topic]]
                    ),
                    "link",
                )
            else:
                button(
                    h,
                    "교재",
                    lambda item=item: self.lesson(item.unit, focus_term=item.title),
                    "link",
                )
            button(h, "관련 문제", lambda item=item: self.topic_practice(item))
        if extra:

            def expand():
                opening = extra[0].isHidden()
                for widget in extra:
                    widget.setVisible(opening)
                toggle.setText("접기" if opening else f"나머지 {len(extra)}개 보기")

            toggle = button(panel, f"나머지 {len(extra)}개 보기", expand, "link")

    def topic_practice(self, item):
        matches = [
            q
            for q in self.core
            if q["unit"] == item.unit
            and revision.topic_key(q) == (item.unit, item.topic)
        ]
        count = len({q["group"] for q in matches})
        self.practice(matches, min(count, 5), "개념 복습")

    def quick_practice(self, scores=None, sid=None):
        if self.demo:
            return
        if scores is None and self.exams:
            scores = json.loads(self.exams[0]["result"])["scores"]
        try:
            plan = self.recommendations(sid)
            sheet = quick_set(
                self.core, self.latest, scores, [item.ids[0] for item in plan[:3]]
            )
        except ValueError as err:
            QMessageBox.information(self, "핵심 연습", str(err))
            return
        self.start(sheet, "핵심 연습 10문항")

    def bankpage(self, unit=None, *, archive=False, position=None):
        b = self.page("구기출 보관함" if archive else "문제은행", 2)
        self.scope_switch(b, archive, False)
        pool = self.archive if archive else self.pool
        latest = self.archive_latest if archive else self.latest
        seen = self.archive_seen if archive else self.seen
        c = design.box(b, name="sheet", pad=14, gap=10)
        h = row(c)
        query = QLineEdit()
        query.setClearButtonEnabled(True)
        query.setPlaceholderText("개념, 지문, 보기에서 검색")
        query.setAccessibleName("문제 검색")
        h.addWidget(query, 1)
        button(h, "검색 조건 초기화", lambda: self.bankpage(archive=archive))
        h = row(c)
        sub = combo(h, ["전체 과목", *SUB.values()])
        units = combo(
            h, ["전체 단원"] + [u[1:] + " " + x["title"] for u, x in UNITS.items()]
        )
        if unit:
            units.setCurrentIndex(int(unit[1:]))
        kind = combo(h, ["전체 출처", *sorted({q["kind"] for q in pool})])
        h = row(c)
        level = combo(h, ["전체 난이도", "기초", "응용", "심화", "미평가"])
        scope = combo(
            h,
            [
                *(["핵심 연습"] if not archive and not self.demo else []),
                "2027 기준 전체",
                "개념 복습",
                "버전 주의",
                "구버전",
                "범위 재확인",
                "정답 주의",
                "자체 교재",
                "2027 예상",
            ],
        )
        state = combo(h, ["전체 상태", "미풀이", "오답", "헷갈림", "미응답"])
        filters = (sub, units, kind, level, scope, state)

        def back_to_search():
            saved = SearchPosition(
                query.text(),
                tuple(f.currentText() for f in (*filters, limit)),
                tuple(q["id"] for q in matches),
                lst.currentRow(),
                lst.verticalScrollBar().value(),
                self.area.verticalScrollBar().value(),
            )
            return (
                "검색 결과로",
                partial(self.bankpage, archive=archive, position=saved),
            )

        def open_one(index):
            if 0 <= index < len(matches):
                self.start([matches[index]], "한 문제", back=back_to_search())

        h = row(b)
        count = design.text(h, "", "section")
        h.addStretch()
        single = button(
            h,
            "이 문제 풀기",
            lambda: open_one(lst.currentRow()),
        )
        single.setEnabled(False)
        limit = combo(h, ["1", "5", "10", "20"])
        limit.setCurrentIndex(1)
        limit.setFixedWidth(88)
        limit.setAccessibleName("연습 문항 수")
        matches = []
        start = button(
            h,
            "검색 결과에서 풀기",
            lambda: self.practice(
                matches,
                available(),
                "구기출 연습" if archive else "문제은행",
                back=back_to_search(),
            ),
            "primary",
        )
        scope.setToolTip(
            "핵심 연습에서는 정답 주의, 범위 재확인, 구버전 문제를 제외합니다."
        )
        lst = QListWidget()
        lst.setObjectName("questions")
        lst.setMouseTracking(True)
        lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lst.setUniformItemSizes(True)
        lst.setItemDelegate(design.QuestionRow(lst))
        lst.setMinimumHeight(205)
        lst.currentRowChanged.connect(lambda i: single.setEnabled(i >= 0))
        b.setAlignment(Qt.Alignment())
        b.addWidget(lst, 1)
        empty = label(b, "", 15, gray)
        empty.setAlignment(Qt.AlignCenter)
        empty.hide()
        search_index = {
            q["id"]: "".join(
                (q["detail"] + q["stem"] + " ".join(q["options"])).lower().split()
            )
            for q in pool
        }

        def available():
            return min(int(limit.currentText()), len({q["group"] for q in matches}))

        def update_count():
            n = available()
            start.setText(f"검색 결과에서 {n}문제 풀기" if n else "검색 결과에서 풀기")
            start.setEnabled(bool(n))
            start.setToolTip("같은 유형은 한 번만 출제합니다." if n else "")

        def update(*_, initial=False):
            term = "".join(query.text().lower().split())
            matches.clear()
            lst.clear()
            for q in pool:
                if q.get("pool") == "transfer":
                    continue
                if scope.currentText() == "핵심 연습":
                    if not core_question(q):
                        continue
                elif (
                    scope.currentText() != "2027 기준 전체"
                    and q.get("compat", "자체 교재") != scope.currentText()
                ):
                    continue
                e = latest.get(q["id"])
                if sub.currentIndex() and subject(q) != sub.currentText():
                    continue
                if units.currentIndex() and int(q["unit"][1:]) != units.currentIndex():
                    continue
                if kind.currentIndex() and kind.currentText() != q["kind"]:
                    continue
                if level.currentIndex() and level.currentText() != q["difficulty"]:
                    continue
                if not [
                    True,
                    not e,
                    e and not e["ok"] and e["choice"],
                    e and e["flag"],
                    e and not e["choice"],
                ][state.currentIndex()]:
                    continue
                if term not in search_index[q["id"]]:
                    continue
                matches.append(q)
            matches.sort(key=lambda x: x["group"] in seen)
            if initial and position:
                order = {key: i for i, key in enumerate(position.order)}
                matches.sort(key=lambda q: order.get(q["id"], len(order)))
            count.setText(f"{len(matches):,}문항")
            if not matches:
                if initial and position and state.currentText() == "미풀이":
                    empty.setText("이 조건에 맞는 문제를 모두 풀었습니다.")
                elif initial and position and state.currentText() == "오답":
                    empty.setText("다시 풀 오답이 없습니다.")
                elif term:
                    empty.setText(
                        "검색 결과가 없습니다. 검색어를 줄이거나 조건을 바꿔 보세요."
                    )
                else:
                    empty.setText("선택한 조건에 맞는 문제가 없습니다.")
            empty.setVisible(not matches)
            lst.setVisible(bool(matches))
            update_count()
            for q in matches:
                e = latest.get(q["id"])
                status = (
                    "미풀이"
                    if not e
                    else "헷갈림"
                    if e["flag"]
                    else "미응답"
                    if not e["choice"]
                    else "정답"
                    if e["ok"]
                    else "오답"
                )
                title = firstline(q)
                meta = "    ·    ".join(
                    filter(
                        None,
                        [
                            q.get("round", q["kind"]),
                            q["unit"][1:] + "단원",
                            q.get("difficulty"),
                            q.get("compat"),
                        ],
                    )
                )
                item = QListWidgetItem(title)
                item.setData(Qt.UserRole, (meta, status))
                item.setToolTip(meta + "\n" + title)
                lst.addItem(item)

        if position:
            query.setText(position.query)
            for f, text in zip((*filters, limit), position.filters, strict=True):
                f.setCurrentText(text)
        for w in filters:
            w.currentIndexChanged.connect(update)
        query.textChanged.connect(update)
        limit.currentIndexChanged.connect(lambda _: update_count())
        lst.itemActivated.connect(lambda it: open_one(lst.row(it)))
        update(initial=True)
        if position:
            self.restore_scroll(position.page_scroll)
            if matches and position.row >= 0:
                indices = {q["id"]: i for i, q in enumerate(matches)}
                index = next(
                    (
                        indices[k]
                        for k in position.order[position.row :]
                        if k in indices
                    ),
                    len(matches) - 1,
                )
                lst.setCurrentRow(index)
                lst.setFocus()

            def restore_list():
                if (
                    query.text() != position.query
                    or tuple(f.currentText() for f in filters) != position.filters[:-1]
                ):
                    return
                lst.verticalScrollBar().setValue(position.scroll)
                if lst.currentItem():
                    lst.scrollToItem(lst.currentItem())

            QTimer.singleShot(0, lst, lambda: QTimer.singleShot(0, lst, restore_list))

    def practice(self, qs, n, labeltext, *, back=None):
        pool = list(qs)
        random.shuffle(pool)
        seen = self.archive_seen if pool and archived(pool[0]) else self.seen
        pool.sort(key=lambda x: (x["group"] in seen, x["id"] not in self.review))
        unique = {}
        for q in pool:
            unique.setdefault(q["group"], q)
        chosen = list(unique.values())[:n]
        if not chosen:
            return QMessageBox.information(self, "연습", "조건에 맞는 문제가 없습니다.")
        if (
            len(chosen) < n
            and QMessageBox.question(
                self,
                "문항 수",
                f"같은 유형을 빼면 {len(chosen)}문제가 남습니다. 이대로 풀까요?",
            )
            != QMessageBox.Yes
        ):
            return
        self.start(chosen, labeltext, back=back)

    def papers(self, year=None, *, archive=False, selected=None, scroll=0):
        b = self.page("구기출 보관함" if archive else "기출 회차", 3)
        self.scope_switch(b, archive, True)
        if self.demo:
            button(b, "개인 학습으로 전환", self.toggle)
            return
        groups = defaultdict(list)
        for q in self.archive if archive else self.pool:
            if "round" in q:
                groups[q["round"]].append(q)
        latest = self.archive_latest if archive else self.latest
        scores = {}
        for result in self.exams:
            if result["mode"] == "회차":
                scores.setdefault(
                    result["label"], json.loads(result["result"])["average"]
                )
        h = row(b)
        design.text(h, "출제 연도", "subject")
        years = sorted({s[:4] for s in groups}, reverse=True)
        if years:
            choice = combo(h, years)
            choice.setCurrentText(year or years[0])
            choice.setFixedWidth(110)
            choice.setAccessibleName("출제 연도")
            h.addStretch()
            choice.currentTextChanged.connect(
                lambda value: self.papers(value, archive=archive)
            )
        archive_page = EXTERNAL / "Comwhal-Past.html"
        if archive_page.is_file():
            button(
                h,
                "원문 자료실  ↗",
                lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(archive_page))),
            )
        if not groups:
            design.empty(
                b,
                "등록된 회차가 없습니다.",
                "개인용 기출 자료를 설치하면 이곳에 연도별로 표시됩니다.",
            )
            return
        year = choice.currentText()
        papers = [
            (name, sorted(qs, key=lambda q: q["number"]))
            for name, qs in sorted(groups.items(), reverse=True)
            if name.startswith(year)
        ]
        if any(q.get("disputed") for _, questions in papers for q in questions):
            label(
                b,
                "정답에 이견이 있는 문제는 ‘정답 주의’로 표시하고 원문에 실린 답으로 채점합니다.",
                14,
                gray,
            )
        rows = design.box(b, name="sheet")
        head = design.box(rows, True, "tableHead", pad=(18, 14, 18, 14))
        design.text(head, f"{year}년   ·   {len(papers)}회", "section")
        head.addStretch()
        design.text(
            head,
            "시나공 상시 복원"
            if papers[0][1][0]["kind"] == "복원"
            else "CBT문제은행 정기 기출 전재본",
            "caption",
            gray,
        )

        def begin(qs, name, mode):
            back = partial(
                self.papers,
                year,
                archive=archive,
                selected=name,
                scroll=self.area.verticalScrollBar().value(),
            )
            self.start(qs, name, mode, back=("회차 목록으로", back))

        area = self.area
        for name, qs in papers:
            h = design.box(rows, True, "rowLine", pad=(18, 13, 18, 13), gap=12)
            col = design.box(h, gap=7, stretch=1)
            design.text(
                col,
                name + ("    방금 푼 회차" if name == selected else ""),
                "subject",
                green if name == selected else navy,
                wrap=True,
            )
            done = sum(bool(latest.get(q["id"], {}).get("choice")) for q in qs)
            stats = (
                f"푼 문제  {done} / {len(qs)}"
                if done
                else f"미풀이   ·   {len(qs)}문제"
            )
            if not archive and name in scores:
                stats += f"    최근 시험 {scores[name]:g}점"
            disputed = sum(bool(q.get("disputed")) for q in qs)
            summary_row = row(col)
            design.text(summary_row, stats, "small", gray, wrap=True, stretch=1)
            if disputed:
                design.text(
                    summary_row,
                    f"정답 주의 {disputed}문제",
                    "meta",
                    orange,
                    wrap=True,
                )
            practice_button = button(
                h, "한 문제씩 채점", lambda qs=qs, name=name: begin(qs, name, "연습")
            )
            if name == selected:
                practice_button.setFocus()

                def restore_paper(btn=practice_button):
                    area.verticalScrollBar().setValue(scroll)
                    area.ensureWidgetVisible(btn, 0, 45)

                QTimer.singleShot(
                    0, area, lambda: QTimer.singleShot(0, area, restore_paper)
                )
            if not archive and [q["number"] for q in qs] == list(range(1, 41)):
                button(
                    h,
                    "40분 시험 후 채점",
                    lambda qs=qs, name=name: begin(qs, name, "회차"),
                    "lead",
                )
            elif not archive:
                design.text(h, "연습 전용", "caption", gray)

    def mocks(self):
        b = self.page("CBT 모의시험", 4)
        design.metrics(
            b,
            [
                ("시험 시간", "40분", navy),
                ("과목당", "20문제", navy),
                ("합격 평균", "60점 이상", green),
            ],
        )
        label(
            b,
            "두 과목에서 각각 8문제 이상, 합해서 24문제 이상 맞히면 합격입니다.",
            16,
            navy,
            True,
        )
        if self.demo:
            qs = [q for q in self.pool if q.get("pool") == "mock"]
            button(
                b,
                "데모 시험   ·   동일 40문항 반복",
                lambda: self.mixed(qs, "데모"),
                "lead",
            )
        else:
            for name, qs, desc in [
                (
                    "혼합 모의",
                    [q for q in self.core if q["kind"] in MIX],
                    "과목마다 복원 15문제, 정기 기출 4문제, 자체 예상 1문제를 냅니다. 연습용으로 정한 비율입니다.",
                ),
                (
                    "복원 모의",
                    [q for q in self.core if q["kind"] == "복원"],
                    "최근 상시 시험의 복원 문제 중 처음 보는 유형부터 뽑습니다.",
                ),
                (
                    "기초 모의",
                    [q for q in self.pool if q["kind"] == "자체 제작"],
                    "용어와 기본 계산을 익히기 위한 자체 제작 문제입니다.",
                ),
            ]:
                available = name != "혼합 모의" or all(
                    len(
                        {
                            q["group"]
                            for q in qs
                            if q["kind"] == kind and q["subject"] == sub
                        }
                    )
                    >= n
                    for sub in SUB
                    for kind, n in MIX.items()
                )
                panel = design.box(b, name="sheet", pad=18, gap=10)
                h = row(panel)
                h.addWidget(
                    design.icon("exam" if name != "기초 모의" else "book", 22, green)
                )
                design.text(h, name, "section")
                h.addStretch()
                available = available and all(
                    len({q["group"] for q in qs if q["subject"] == sub}) >= 20
                    for sub in SUB
                )
                design.text(
                    h,
                    f"{len(qs):,}문제 중 40문제" if available else "문항 부족",
                    "caption",
                    gray,
                )
                label(panel, desc)
                foot = row(panel)
                prev = next(
                    (json.loads(e["result"]) for e in self.exams if e["label"] == name),
                    None,
                )
                design.text(
                    foot,
                    "개인용 기출·복원 자료가 필요합니다."
                    if not available
                    else f"최근 평균 {prev['average']:g}점"
                    if prev
                    else "아직 응시하지 않았습니다.",
                    "small",
                    gray,
                )
                foot.addStretch()
                start_btn = button(
                    foot,
                    "시험 시작",
                    lambda qs=qs, name=name: self.mixed(qs, name),
                    "lead" if name == "혼합 모의" else "secondary",
                )
                start_btn.setEnabled(available)
                start_btn.setAccessibleName(name + " 시작")
        label(
            b,
            "창을 닫아도 시간은 계속 흐릅니다. 40분이 지나면 자동으로 제출됩니다.",
            14,
            orange,
        )

    def mixed(self, qs, name):
        try:
            questions = (
                mixed_exam(qs, self.seen)
                if name == "혼합 모의"
                else assemble(qs, self.seen)
            )
        except ValueError as exc:
            return QMessageBox.information(self, "출제 문항 부족", str(exc))
        self.start(questions, name, "모의")

    def start(self, qs, name, mode="연습", *, back=None):
        try:
            sid = self.store.start(qs, name, mode)
            self.list_return = (sid, *back) if back else None
            self.play(self.store.get(sid))
        except ValueError as e:
            QMessageBox.warning(self, "시작할 수 없습니다", str(e))

    def hotkey(self, k):
        if not self.session:
            return
        if k == "F":
            self.act("mark")
        elif k in ("Ctrl+Right", "Ctrl+Left"):
            self.jump_pending(1 if k == "Ctrl+Right" else -1)
        elif k in ("Left", "Right"):
            self.act("move", self.session["pos"] + (1 if k == "Right" else -1))
        else:
            self.act(
                "choose", self.session["sheet"][self.session["pos"]]["ids"][int(k) - 1]
            )

    def jump_pending(self, step=1, flagged=False):
        r = self.session
        targets = r["flags"] if flagged else r["answers"]
        for offset in range(1, len(r["sheet"])):
            i = (r["pos"] + step * offset) % len(r["sheet"])
            if (r["sheet"][i]["id"] in targets) == flagged:
                self.act("move", i)
                return

    def act(self, action, value=None):
        if not self.session:
            return
        r = self.store.change(self.session["id"], action, value)
        if r["result"] is not None:
            self.result(r)
        else:
            self.play(r)

    def tick(self):
        if not self.session:
            return
        left = math.ceil(self.store.left(self.session))
        self.clock.setText(
            ("마감 임박   " if left <= 300 else "남은 시간   ")
            + f"{left // 60:02}:{left % 60:02}"
        )
        if left <= 0:
            self.act("submit")
        elif self.session["remaining"] - left >= 15:
            self.session = self.store.change(self.session["id"], "save")
            if self.session["result"]:
                self.result(self.session)

    def submit(self):
        r = self.session
        missing = len(r["sheet"]) - len(r["answers"])
        lines = []
        if r["deadline"]:
            for sub, name in SUB.items():
                nums = [
                    str(i)
                    for i, q in enumerate(r["sheet"], 1)
                    if q["subject"] == sub and q["id"] not in r["answers"]
                ]
                lines.append(
                    f"{name}    "
                    + ("미응답 " + ", ".join(nums) + "번" if nums else "모두 응답")
                )
            lines.append(f"헷갈림 표시   {len(r['flags'])}문제")
        if (
            r["deadline"]
            and QMessageBox.question(
                self,
                "시험 제출",
                "\n".join(lines)
                + "\n\n"
                + (
                    f"{missing}문제를 비워 두고 제출할까요?"
                    if missing
                    else "답안을 제출하고 점수를 확인할까요?"
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        if self.session and self.session["id"] == r["id"]:
            self.act("submit")

    def closeEvent(self, event):
        if self.session:
            self.store.change(self.session["id"], "save")
        event.accept()

    def compare_source(self, q, selected, reveal, state=None, number=""):
        pdf = bool(q.get("pdf") and q.get("clips"))
        pics = q.get("pics") or []
        if not pdf and not any(pics):
            return
        view = self.source_view = ReferenceView(
            self.page_host,
            self.area,
            solo=pdf and not reveal,
            opened=pdf or bool(pics[0]),
            state=state,
        )
        self.body.setContentsMargins(12, 12, 12, 16)
        if pdf:
            path = P / q["pdf"]
            if path.is_file():
                for clip in q["clips"]:
                    view.image(path, 820, clip)
            else:
                label(
                    view.paper,
                    "원문 PDF를 찾을 수 없습니다. 개인 기출 자료 폴더를 확인하세요.",
                    15,
                    orange,
                )
        else:
            for i, group in enumerate(pics):
                if group:
                    design.text(
                        view.paper,
                        f"{i}번 보기" if i else "문제 자료",
                        "caption",
                        green,
                    )
                for name in group:
                    pix = QPixmap(str(P / "web" / name))
                    if pix.isNull():
                        label(view.paper, "그림 파일을 찾을 수 없습니다.", 15, orange)
                    else:
                        picture = view.image(pix, max(300, min(820, pix.width() * 2)))
                        if i:
                            view.pictures.setdefault(q["ids"][i - 1], picture)
        view.watch()
        choose = pdf and not reveal
        if choose:
            title = "답 선택"
            view.bar.insertWidget(0, QLabel(number))
            label(
                view.paper,
                f"{subject(q)}   ·   {q['round']}   {q['number']}번",
                14,
                gray,
            )
            if archived(q):
                label(view.paper, "구기출 보관함   ·   기본 학습 통계 제외", 14, orange)
        else:
            title = "해설로 이동" if reveal else "보기로 이동"
        if not reveal or q.get("feedback") or not pdf:
            design.text(view.bar, title, "caption", gray)
            for i, oid in enumerate(q["ids"], 1):
                action = (
                    partial(self.act, "choose", oid)
                    if choose
                    else partial(view.jump, oid)
                )
                btn = button(
                    view.bar,
                    str(i),
                    action,
                    "picked" if oid == selected else "secondary",
                )
                btn.setFixedWidth(42)
                btn.setAccessibleName(f"{i}번 " + ("선택" if choose else title))
                btn.setToolTip(btn.accessibleName())

    def artwork(self, c, q, field):
        if not (P / q["pdf"]).is_file():
            label(
                c, "원문 PDF가 없습니다. 개인 기출 자료 폴더를 확인하세요.", 15, orange
            )
            return
        for clip in q[field]:
            c.addWidget(PageImage(P / q["pdf"], 625, clip))

    def picture(self, c, pix, width):
        if pix.isNull():
            label(
                c,
                "그림을 열 수 없습니다. 개인 기출 자료 폴더를 확인하세요.",
                15,
                orange,
            )
            return
        c.addWidget(PageImage(pix, width))

    def display(self, c, q, selected, reveal, live):
        q = current_note(q, self.bank)
        if q["kind"] == "예상" and not self.session:
            label(c, "2027 예상 문제   ·   AI 작성", 14, green, True)
        if archived(q):
            label(c, "구기출 보관함   ·   기본 학습 통계 제외", 14, orange, True)
        if q.get("clips"):
            if not self.source_view:
                self.artwork(c, q, "clips")
        else:
            study_text(c, q["stem"], 19, navy, True)
        pics = q.get("pics", [[] for _ in range(5)])
        for img in pics[0]:
            self.picture(c, QPixmap(str(P / "web" / img)), 560)
            if self.source_view:
                inline = c.itemAt(c.count() - 1).widget()
                self.source_view.inline.append(inline)
                inline.setVisible(self.source_view.source.isHidden())
        if q.get("pdf"):
            opt = row(c)
        for i, (oid, text) in enumerate(zip(q["ids"], q["options"])):
            active = selected == oid
            correct = reveal and oid == q["answer"]
            if q.get("pdf"):
                if live and not self.source_view:
                    button(
                        opt,
                        str(i + 1) + ("  ✓" if active else ""),
                        lambda oid=oid: self.act("choose", oid),
                        "picked" if active else "",
                    )
                continue
            box = design.box(c, name="answerRow", pad=(14, 13, 14, 13), gap=8)
            frame = box.parentWidget()
            frame.setProperty(
                "state",
                "right"
                if correct
                else "wrong"
                if reveal and active
                else "chosen"
                if active
                else "idle",
            )
            frame.setProperty("live", live)
            frame.setProperty("optionId", oid)
            h = row(box)
            if live:
                btn = button(
                    h, str(i + 1), lambda oid=oid: self.act("choose", oid), "choice"
                )
                btn.setFixedSize(32, 32)
                btn.setProperty("lit", active)
                btn.setAccessibleName(f"{i + 1}번 {text}")
                frame.setCursor(Qt.PointingHandCursor)
                frame.mousePressEvent = lambda e, btn=btn: (
                    btn.click() if e.button() == Qt.LeftButton else None
                )
            else:
                badge = design.text(
                    h,
                    str(i + 1),
                    "subject",
                    green if correct else orange if active else gray,
                )
                badge.setFixedWidth(32)
                badge.setAlignment(Qt.AlignCenter)
            w = study_text(
                h,
                text,
                16,
                green if correct else orange if active and reveal else navy,
                active or correct,
            )
            h.setStretch(1, 1)
            if live:
                w.setAttribute(Qt.WA_TransparentForMouseEvents)
            if correct or active:
                design.text(
                    h,
                    "내 답 · 정답"
                    if correct and active
                    else "정답"
                    if correct
                    else "내 답"
                    if reveal
                    else "선택",
                    "caption",
                    green if correct or not reveal else orange,
                )
            for img in pics[i + 1]:
                self.picture(box, QPixmap(str(P / "web" / img)), 315)
                if live:
                    box.itemAt(box.count() - 1).widget().setAttribute(
                        Qt.WA_TransparentForMouseEvents
                    )
            if reveal and q.get("feedback"):
                detail = row(box)
                detail.addSpacing(42)
                study_text(detail, q["feedback"][i], 16, navy)
        if reveal:
            a = q["ids"].index(q["answer"]) + 1
            choice = f"내 답 {q['ids'].index(selected) + 1}번" if selected else "미응답"
            ok = selected == q["answer"]
            label(
                c,
                (
                    f"자료에 실린 정답 {a}번    ·    {choice}"
                    if q.get("disputed")
                    else f"정답은 {a}번입니다."
                    if ok
                    else f"{choice}    ·    정답 {a}번"
                ),
                18,
                green if ok else orange,
                True,
            )
            evidence = self.excel_evidence.get(q["id"])
            if isinstance(evidence, dict):
                from tools.review import signature

                if evidence.get("signature") == signature(q) and evidence.get("count"):
                    label(
                        c,
                        f"Excel 검산 완료   ·   계산 사례 {evidence['count']}건",
                        14,
                        gray,
                    )
            if "rate" in q:
                label(
                    c,
                    f"원문 사이트 정답률 {q['rate']}%    ·    예상 난이도 {q['difficulty']}",
                    14,
                    gray,
                )
            caution = CAUTION_TEXT.get(q.get("caution"), q.get("caution"))
            if q.get("compat") and caution and q["kind"] != "예상":
                label(
                    c,
                    f"{q['compat']}    {caution}",
                    14,
                    orange if q["compat"] != "개념 복습" else gray,
                )
            if q.get("feedback") and q.get("round") and not q.get("pdf"):
                label(c, "보기별 해설   ·   AI 작성", 14, gray)
            if q.get("pdf") and q.get("feedback"):
                label(c, "보기별 해설   ·   AI 작성", 15, green, True)
                for i, note in enumerate(q["feedback"], 1):
                    active = q["ids"][i - 1] == selected
                    box = design.box(c, name="answerRow", pad=(14, 10, 14, 10), gap=5)
                    box.parentWidget().setProperty("optionId", q["ids"][i - 1])
                    box.parentWidget().setProperty(
                        "state", "right" if i == a else "wrong" if active else "idle"
                    )
                    tag = " · 내 답" if active else ""
                    if i == a:
                        tag += " · 자료 정답" if q.get("disputed") else " · 정답"
                    label(
                        box,
                        f"{i}번{tag}",
                        15,
                        green if i == a else orange if active else gray,
                        True,
                    )
                    study_text(box, note, 16, navy)
            if q.get("solution"):
                heading = label(c, "시나공 해설", 16, green, True)
                self.artwork(c, q, "solution")
                if self.source_view:
                    area = self.area

                    def solution():
                        y = heading.mapTo(area.widget(), heading.rect().topLeft()).y()
                        area.verticalScrollBar().setValue(y - 10)

                    button(self.source_view.bar, "원문 해설", solution, "link")
            elif q.get("comment") and not q.get("feedback"):
                label(
                    c,
                    "CBT문제은행 이용자 해설   ·   보기 순서는 원문과 다를 수 있습니다.",
                    14,
                    orange,
                    True,
                )
                label(c, q["comment"].replace(" 오답 노트 ", "\n\n오답 노트\n"))
            elif not q.get("feedback"):
                label(
                    c,
                    "원문 정답으로 채점했습니다. 별도 해설은 없습니다.",
                    14,
                    gray,
                )
            u = q["unit"]
            label(
                c,
                (
                    "개념 복습    ·    "
                    if q.get("compat") == "개념 복습" and not caution
                    else ""
                )
                + f"{u}    {UNITS[u]['title']}    ›    {q['detail']}"
                + (
                    "    ·    자동 분류"
                    if "round" in q and not q.get("feedback")
                    else ""
                ),
                15,
                green,
                True,
            )
            if q.get("round"):
                label(
                    c,
                    "원자료   /   "
                    + ("시나공" if q.get("pdf") else "CBT문제은행")
                    + "   ·   "
                    + q["round"]
                    + "   ·   "
                    + str(q["number"])
                    + "번",
                    14,
                    gray,
                )

    def play(self, r):
        timed = r["deadline"] is not None
        self.demo = bool(r["demo"])
        if timed and self.store.left(r) <= 0:
            self.result(self.store.change(r["id"], "submit"))
            return
        sheet = r["sheet"]
        n = r["pos"]
        q = sheet[n]
        uid = q["id"]
        selected = r["answers"].get(uid)
        reveal = not timed and bool(selected)
        same = self.session and self.session["id"] == r["id"]
        staying = same and self.session["pos"] == n
        first_grade = staying and reveal and not self.session["answers"].get(uid)
        # Keep a visible choice on screen when earlier explanations expand.
        follow = first_grade and any(
            frame.property("optionId") == selected
            and not frame.visibleRegion().isEmpty()
            for frame in self.area.findChildren(QFrame, "answerRow")
        )
        offset = self.area.verticalScrollBar().value() if staying else 0
        reference_state = (
            self.source_view.snapshot() if staying and self.source_view else None
        )
        rail_offset = self.question_rail.verticalScrollBar().value() if same else 0
        b = self.page(r["label"], exam=True)
        self.session = r
        for key in self.shortcuts:
            key.setEnabled(True)
        if timed:
            self.clock = label(self.top, "", 19, green, True)
            self.clock.setWordWrap(False)
        button(
            self.top, "시험 제출" if timed else "연습 마치기", self.submit, "primary"
        )
        self.compare_source(
            q, selected, reveal, reference_state, f"{n + 1} / {len(sheet)}"
        )
        c = design.box(b, name="sheet", pad=15 if self.source_view else 23, gap=13)
        header = row(c)
        header.addWidget(design.icon(q["subject"], 19, green))
        design.text(header, subject(q), "caption", green)
        design.text(
            header,
            "2027 예상 문제   ·   AI 작성"
            if q["kind"] == "예상"
            else q["kind"] + "   " + q.get("round", ""),
            "caption",
            gray,
            wrap=True,
        )
        header.addStretch()
        design.text(header, f"{n + 1:02} / {len(sheet):02}", "subject", green)
        self.display(c, q, selected, reveal, not reveal)
        rail = QScrollArea()
        self.question_rail = rail
        rail.setObjectName("questionRail")
        rail.setFixedWidth(278)
        rail.setWidgetResizable(True)
        rail.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        side = QFrame()
        side.setObjectName("navigator")
        panel = QVBoxLayout(side)
        panel.setContentsMargins(18, 17, 18, 14)
        panel.setSpacing(9)
        rail.setWidget(side)
        self.workspace.addWidget(rail)
        answered = len(r["answers"])
        summary = row(panel)
        design.text(summary, "답안지", "section")
        summary.addStretch()
        design.text(summary, f"{answered} / {len(sheet)} 응답", "caption", green)
        bar(panel, 100 * answered / len(sheet))
        if reveal:
            pick = q["ids"].index(selected) + 1
            answer = q["ids"].index(q["answer"]) + 1
            key_name = "자료 정답" if q.get("disputed") else "정답"
            label(
                panel,
                f"{key_name} {answer}번"
                if pick == answer
                else f"내 답 {pick}번   ·   {key_name} {answer}번",
                16,
                green if pick == answer else orange,
                True,
            )
        buttons = row(panel)
        design.action(buttons, "이전", lambda: self.act("move", n - 1)).setEnabled(
            n > 0
        )
        if n + 1 < len(sheet):
            next_btn = design.action(
                buttons, "다음", lambda: self.act("move", n + 1), "lead", "arrow"
            )
            next_btn.setLayoutDirection(Qt.RightToLeft)
        else:
            design.action(buttons, "제출" if timed else "마치기", self.submit, "lead")
        flag = button(
            panel,
            "헷갈림 해제" if uid in r["flags"] else "헷갈림 표시",
            lambda: self.act("mark"),
            "flag" if uid in r["flags"] else "secondary",
        )
        flag.setToolTip("F 키로 표시하거나 해제합니다.")
        if len(sheet) > 1:
            jump = row(panel)
            unanswered = button(jump, "미응답 찾기", self.jump_pending, "link")
            unanswered.setEnabled(len(sheet) - answered > int(not selected))
            unanswered.setToolTip("Ctrl + ← / → 로 앞뒤 미응답 문항으로 이동합니다.")
            marked = button(
                jump, "헷갈림 찾기", lambda: self.jump_pending(flagged=True), "link"
            )
            marked.setEnabled(len(r["flags"]) > int(uid in r["flags"]))
        if len(sheet) > 1:
            grid = QGridLayout()
            grid.setSpacing(4)
            panel.addLayout(grid)
            for j, item in enumerate(sheet):
                key = item["id"]
                w = QPushButton(str(j + 1))
                w.setCursor(Qt.PointingHandCursor)
                w.setObjectName("jump")
                w.setFixedSize(40, 30)
                answered = key in r["answers"]
                flagged = key in r["flags"]
                w.setProperty("answered", answered)
                w.setProperty("flagged", flagged)
                w.setProperty("here", j == n)
                status = (
                    f"{j + 1}번  "
                    + ("응답" if answered else "미응답")
                    + (" · 헷갈림" if flagged else "")
                )
                w.setAccessibleName(status)
                w.setToolTip(status)
                w.clicked.connect(lambda checked=False, j=j: self.act("move", j))
                grid.addWidget(w, j // 5, j % 5)
                if j == n:
                    current_button = w
            keyline = row(panel)
            for name, count, color in (
                ("미응답", len(sheet) - len(r["answers"]), gray),
                ("헷갈림", len(r["flags"]), orange),
            ):
                design.text(keyline, f"{name} {count}", "caption", color)
            keyline.addStretch()
        panel.addStretch()
        design.text(panel, "1 ~ 4   답 선택     ←  →   문제 이동", "caption", gray)
        design.text(
            panel,
            "같은 번호를 다시 누르면 선택이 취소됩니다."
            if timed
            else "F 키로 헷갈림 표시를 바꿀 수 있습니다."
            if reveal
            else "답을 고르면 바로 채점합니다.",
            "small",
            gray,
            wrap=True,
        )
        area = self.area

        def restore_position():
            if self.area is not area:
                return
            area.verticalScrollBar().setValue(offset)
            rail.verticalScrollBar().setValue(rail_offset)
            if not staying and len(sheet) > 1:
                rail.ensureWidgetVisible(current_button, 0, 6)

        # A visible vertical scrollbar narrows the panel and reflows wrapped labels.
        QTimer.singleShot(0, area, lambda: QTimer.singleShot(0, area, restore_position))
        if follow:
            for frame in area.findChildren(QFrame, "answerRow"):
                if frame.property("optionId") == selected:
                    reveal_range(area, frame, frame)
                    break
        if self.source_view and first_grade and q.get("pdf"):
            view = self.source_view
            view.jump(selected)
        if timed:
            self.tick()
            if self.session:
                self.timer.start(350)

    def restore_scroll(self, y):
        if y:
            area = self.area

            def restore():
                if self.area is area:
                    area.verticalScrollBar().setValue(y)

            QTimer.singleShot(0, area, lambda: QTimer.singleShot(0, area, restore))

    def return_target(self, r):
        if self.list_return and self.list_return[0] == r["id"]:
            return self.list_return[1:]
        return None

    def result(self, r, *, filter_index=0, scroll=0, analysis_scroll=0):
        self.demo = bool(r["demo"])
        b = self.page("풀이 결과", 6)
        target = self.return_target(r)
        if target:
            caption, go_back = target
            button(self.top, caption, go_back, "primary")
        self.analysis_return = analysis_scroll
        r = {**r, "sheet": [current_note(q, self.bank) for q in r["sheet"]]}
        res = r["result"]
        c = design.box(b, name="sheet", pad=20, gap=12)
        has_archive = any(archived(q) for q in r["sheet"])
        if has_archive:
            label(
                c,
                "구기출 포함  ·  이 회차의 점수는 기본 학습 평균에서 제외됩니다.",
                14,
                orange,
            )
            button(c, "구기출 보관함", lambda: self.papers(archive=True))
        disputed = sum(bool(q.get("disputed")) for q in r["sheet"])
        if disputed:
            label(
                c,
                f"‘정답 주의’ {disputed}문제는 원문에 실린 답으로 채점했습니다. 취약 단원 분석에서는 제외했습니다.",
                14,
                orange,
            )
        label(c, r["label"] + "   /   " + today(r["start"]), 14, green, True)
        if "average" in res:
            elapsed = int(r["profile"]["seconds"] - r["remaining"])
            design.metrics(
                c,
                [
                    (
                        "평균",
                        f"{res['average']:g}점",
                        green if res["passed"] else orange,
                    ),
                    *[
                        (title, f"{score}점", orange if score < 40 else navy)
                        for title, score in zip(
                            SUB.values(), res["scores"], strict=True
                        )
                    ],
                ],
            )
            line = row(c)
            design.text(
                line, result_text(res), "section", green if res["passed"] else orange
            )
            line.addStretch()
            design.text(
                line,
                f"미응답 {res['missing']}문제    ·    {elapsed // 60}분 {elapsed % 60}초",
                "small",
                gray,
            )
            if res["minimum_extra"]:
                computer_gap, sheet_gap, free = pass_gap(res["scores"])
                parts = [
                    f"{name} {n}문제"
                    for name, n in zip(
                        SUB.values(), (computer_gap, sheet_gap), strict=True
                    )
                    if n
                ]
                if free:
                    parts.append(f"과목 상관없이 {free}문제")
                label(
                    c,
                    f"합격까지 {res['minimum_extra']}문제   ·   " + " + ".join(parts),
                    16,
                    orange,
                    True,
                )
            if not self.demo and not has_archive:
                plan = self.recommendations(r["id"])
                advice = revision.guidance(res, plan)
                if advice:
                    label(c, advice, 15, navy)
                comp, excel = quick_quota(res["scores"])
                split = (
                    "과목별 5문제"
                    if comp == excel
                    else f"컴퓨터 {comp} · 스프레드시트 {excel}"
                )
                button(
                    c,
                    f"핵심 10문제 풀기   ·   {split}",
                    lambda: self.quick_practice(res["scores"], r["id"]),
                    "primary",
                )
                skipped = [
                    self.bank[q["id"]]
                    for q in r["sheet"]
                    if q["id"] not in r["answers"]
                    and q["id"] in self.bank
                    and core_question(self.bank[q["id"]])
                ]
                if skipped:
                    button(
                        c,
                        f"미응답 {len(skipped)}문제만 풀기",
                        lambda: self.start(skipped, "미응답 연습"),
                    )
                self.show_plan(b, plan, "이번 시험에서 먼저 볼 개념")
            follow = []
            for d in grade(r["sheet"], r["answers"], r["flags"])["analysis"]:
                if not (d["wrong"] or d["uncertain_correct"]):
                    continue
                key = d["concept"]
                u = CAT[key]["scope_ids"][0] if key in CAT else key
                title = CAT[key]["title"] if key in CAT else UNITS[u]["title"]
                follow.append((title, key, d))
            if follow and not has_archive:
                rec = design.box(b, name="sheet")
                heading = design.box(rec, True, "tableHead", pad=(16, 12, 16, 12))
                design.text(heading, "복습할 단원", "subject")
                heading.addStretch()
                extra = []
                for title, key, d in follow:
                    h = design.box(rec, True, "rowLine", pad=(16, 8, 16, 8), gap=12)
                    design.text(h, title, "body", wrap=True, stretch=1)
                    design.text(
                        h,
                        "    ·    ".join(
                            t
                            for t in (
                                f"오답 {d['wrong']}개" if d["wrong"] else "",
                                f"맞혔지만 헷갈린 문제 {d['uncertain_correct']}개"
                                if d["uncertain_correct"]
                                else "",
                            )
                            if t
                        ),
                        "caption",
                        gray,
                    )
                    button(h, "보완 연습", lambda key=key: self.focus(key), "link")
                    if not self.demo or len(extra) or rec.count() > 4:
                        extra.append(h.parentWidget())
                        extra[-1].hide()
                if extra:
                    collapsed = (
                        f"{len(extra)}개 단원 보기"
                        if not self.demo
                        else f"나머지 {len(extra)}개 단원 보기"
                    )

                    def more():
                        show = extra[0].isHidden()
                        for w in extra:
                            w.setVisible(show)
                        expand.setText("접기" if show else collapsed)

                    expand = button(heading, collapsed, more, "link")
        else:
            skipped = len(r["sheet"]) - res["count"]
            label(
                c,
                f"정답 {res['correct']}개   ·   오답 {res['count'] - res['correct']}개   ·   미응답 {skipped}개",
                21,
                navy,
                True,
            )
        h = row(b)
        if has_archive:
            button(h, "보관 기록", self.archive_history)
        else:
            retry = [
                self.bank[q["id"]]
                for q in r["sheet"]
                if q["id"] in self.bank
                and core_question(self.bank[q["id"]])
                and (r["answers"].get(q["id"]) != q["answer"] or q["id"] in r["flags"])
            ]
            if retry:
                repeat = button(
                    h,
                    f"{len(retry)}문제 다시 풀기",
                    lambda: self.start(retry, "이번 풀이 복습", back=target),
                    "primary",
                )
                repeat.setToolTip(
                    "이번에 틀렸거나 건너뛴 문제와 헷갈린 문제를 다시 풉니다. 기본 학습 범위만 포함합니다."
                )
            button(h, "오답노트", self.notes, "" if retry else "primary")
        button(h, "학습 분석", self.analysis)
        button(h, "홈", self.home)
        if r["label"] == "오늘의 학습" and not self.demo:
            button(h, "학습 계획", self.daily)
        heading = row(b)
        design.text(heading, "문항별 해설", "section")
        heading.addStretch()
        view = combo(heading, ["전체 문항", "오답·미응답", "헷갈림"])
        view.setFixedWidth(145)
        view.setAccessibleName("해설 필터")
        answers = design.box(b, name="sheet")
        entries = []
        visible_indices = []

        def open_answer(i):
            self.result_detail(
                r,
                i,
                tuple(visible_indices),
                view.currentIndex(),
                self.area.verticalScrollBar().value(),
                analysis_scroll,
            )

        for i, q in enumerate(r["sheet"]):
            if not r["deadline"] and q["id"] not in r["answers"]:
                continue
            a = r["answers"].get(q["id"])
            status = "정답" if a == q["answer"] else "오답" if a else "미응답"
            if q.get("disputed") and a:
                status = "원문 정답과 일치" if a == q["answer"] else "원문 정답과 다름"
            h = design.box(answers, True, "rowLine", pad=(14, 10, 14, 10), gap=12)
            flagged = q["id"] in r["flags"]
            design.text(h, f"{i + 1:02}", "caption", gray)
            col = design.box(h, gap=5, stretch=1)
            design.text(
                col,
                status
                + ("   ·   헷갈림" if flagged else "")
                + ("   ·   정답 주의" if q.get("disputed") else ""),
                "caption",
                green if a == q["answer"] else orange,
            )
            design.text(col, firstline(q), "body", wrap=True)
            button(h, "해설 보기", lambda i=i: open_answer(i), "link")
            entries.append((i, h.parentWidget(), a != q["answer"], flagged))
        empty = label(answers, "선택한 조건에 맞는 문제가 없습니다.", 15, gray)
        empty.setMargin(15)

        def update_filter(index):
            visible_indices.clear()
            for i, widget, wrong, flagged in entries:
                visible = (True, wrong, flagged)[index]
                widget.setVisible(visible)
                if visible:
                    visible_indices.append(i)
            empty.setVisible(not visible_indices)

        view.setCurrentIndex(filter_index)
        view.currentIndexChanged.connect(update_filter)
        update_filter(filter_index)
        self.restore_scroll(scroll)

    def result_detail(self, r, i, indices, filter_index, scroll, analysis_scroll):
        position = indices.index(i)

        def advance():
            self.result_detail(
                r, indices[position + 1], indices, filter_index, scroll, analysis_scroll
            )

        self.detail(
            r,
            i,
            back=lambda: self.result(
                r,
                filter_index=filter_index,
                scroll=scroll,
                analysis_scroll=analysis_scroll,
            ),
            advance=advance if position + 1 < len(indices) else None,
        )

    def note_detail(self, keys, pos, state, offset, scroll):
        key = keys[pos]
        r = self.store.get(self.latest[key]["sid"])
        i = next(j for j, q in enumerate(r["sheet"]) if q["id"] == key)

        def advance():
            self.note_detail(keys, pos + 1, state, offset, scroll)

        self.detail(
            r,
            i,
            back=lambda: self.notes(state, offset, scroll),
            advance=advance if pos + 1 < len(keys) else None,
            note_title=f"{state}   ·   {pos + 1} / {len(keys)}",
        )

    def detail(
        self,
        r,
        i,
        *,
        back=None,
        advance=None,
        note_title=None,
        source_state=None,
        scroll=0,
    ):
        q = r["sheet"][i]
        b = self.page(note_title or f"{i + 1}번 해설", 5 if note_title else 6)
        button(
            self.top,
            "목록으로" if note_title else "결과로",
            back or (lambda: self.result(r)),
        )
        self.compare_source(q, r["answers"].get(q["id"]), True, source_state)
        c = card(b)
        self.display(c, q, r["answers"].get(q["id"]), True, False)
        self.restore_scroll(scroll)

        def study(open_page, *args):
            self.review_back = partial(
                self.detail,
                r,
                i,
                back=back,
                advance=advance,
                note_title=note_title,
                source_state=self.source_view.snapshot() if self.source_view else None,
                scroll=self.area.verticalScrollBar().value(),
            )
            open_page(*args)

        h = design.box(self.page_host, True, "homeBar", pad=(16, 8, 16, 8), gap=8)
        read = partial(self.lesson, q["unit"], focus_term=q["detail"])
        button(h, "관련 개념", partial(study, read))
        index = revision.section_index(q)
        if index is not None and core_question(q) and not self.demo:
            button(
                h,
                "심화 예제",
                partial(study, self.study_depth, q["unit"], index),
                "link",
            )
            button(
                h,
                "OX 확인",
                partial(study, self.check_play, [revision.DEEP[q["unit"], index]]),
                "link",
            )
        h.addStretch()
        button(
            h,
            "다시 풀기",
            lambda: self.start(
                [q], "재풀이", back=None if note_title else self.return_target(r)
            ),
        )
        if advance:
            button(h, "다음 해설", advance, "primary")

    def focus(self, key):
        qs = [q for q in self.core if q.get("cid", q["unit"]) == key]
        fresh = [q for q in qs if q["group"] not in self.seen]
        if key in CAT:
            follow = [q for q in fresh if q.get("pool") == "transfer"]
            if follow:
                fresh = follow
        if (
            not fresh
            and QMessageBox.question(
                self,
                "재풀이",
                "이 조건에 맞는 유형은 모두 풀었습니다. 같은 문제를 다시 풀까요?",
            )
            != QMessageBox.Yes
        ):
            return
        self.practice(
            fresh or qs, min(5, len(fresh or qs)), "새 유형 연습" if fresh else "재풀이"
        )

    def notes(self, state="복습 대상", offset=0, scroll=0):
        b = self.page("오답노트", 5)
        h = row(b)
        types = ["복습 대상", "오답", "헷갈림", "미응답", "다시 맞힌 문제", "오늘 복습"]
        for name in types:
            tab = button(h, name, lambda name=name: self.notes(name), "tab")
            tab.setCheckable(True)
            tab.setChecked(state == name)
        h.addStretch()
        scheduled = state == "오늘 복습"
        if scheduled and self.due:
            label(
                b,
                "틀렸던 문제를 맞히면 하루 뒤에 다시 풉니다. 계속 맞히면 복습 간격이 3일, 7일로 늘어납니다.",
                14,
                gray,
            )
        keys = (
            self.due
            if scheduled
            else [
                k
                for k, e in sorted(
                    self.latest.items(), key=lambda pair: pair[1]["sid"], reverse=True
                )
                if k in self.bank
                and [
                    k in self.review,
                    not e["ok"] and e["choice"],
                    e["flag"],
                    not e["choice"],
                    k in self.wrong and e["ok"],
                ][types.index(state)]
            ]
        )
        if not keys:
            next_day = min(
                (day for day, _ in self.calendar.values() if day > self.study_day),
                default=None,
            )
            title, hint = {
                "복습 대상": (
                    "복습할 문제가 없습니다.",
                    "풀이 중에 F 키를 누르면 맞힌 문제도 복습할 수 있습니다.",
                ),
                "오답": (
                    "남은 오답이 없습니다.",
                    "예전에 틀린 문제는 ‘다시 맞힌 문제’에서 확인하세요.",
                ),
                "헷갈림": (
                    "표시한 문제가 없습니다.",
                    "답이 확실하지 않을 때 F 키를 누르면 맞힌 문제도 여기에 남습니다.",
                ),
                "미응답": (
                    "건너뛴 문제가 없습니다.",
                    "시험을 제출할 때 답을 고르지 않은 문제가 여기에 남습니다.",
                ),
                "다시 맞힌 문제": (
                    "아직 기록이 없습니다.",
                    "틀렸던 문제를 다시 풀어 맞히면 이 목록에 남습니다.",
                ),
                "오늘 복습": (
                    "오늘 복습할 문제가 없습니다.",
                    f"다음 복습일은 {next_day.month}월 {next_day.day}일입니다."
                    if next_day
                    else "오답을 다시 풀어 맞히면 다음 날 복습할 수 있습니다.",
                ),
            }[state]
            panel = design.empty(b, title, hint)
            button(panel, "문제은행 열기", self.bankpage)
            return
        h = row(b)
        offset = min(offset, (len(keys) - 1) // 20 * 20)
        design.text(
            h,
            f"{len(keys):,}문제"
            if len(keys) <= 20
            else f"전체 {len(keys):,}문제 중 {offset + 1}~{min(offset + 20, len(keys))}번",
            "section",
        )
        design.text(
            h, "복습일이 빠른 순서" if scheduled else "최근에 푼 순서", "small", gray
        )
        h.addStretch()
        button(
            h,
            f"{min(10, len(keys))}문제 복습 시작" if scheduled else "모아서 다시 풀기",
            (lambda: self.start([self.bank[k] for k in keys[:10]], "오늘 복습"))
            if scheduled
            else lambda: self.practice(
                [self.bank[k] for k in keys], min(10, len(keys)), "오답 복습"
            ),
            "primary",
        )

        table = design.box(b, name="sheet")
        for pos, k in enumerate(keys[offset : offset + 20], offset):
            e = self.latest[k]
            q = self.bank[k]
            item = design.box(table, name="rowLine", pad=16, gap=9)
            h = row(item)
            status = "정답" if e["ok"] else "오답" if e["choice"] else "미응답"
            if scheduled:
                due, step = self.calendar[k]
                status = f"{due.month}/{due.day}   ·   " + (
                    f"{step}차 복습" if step else status
                )
            design.text(
                h,
                status + ("   ·   헷갈림" if e["flag"] else ""),
                "caption",
                green if e["ok"] else orange,
            )
            design.text(
                h,
                q.get("round", q["kind"])
                + ("   ·   제공처 기준" if q.get("disputed") else ""),
                "caption",
                gray,
                wrap=True,
            )
            h.addStretch()
            design.text(h, today(e["stamp"]), "small", gray)
            label(item, firstline(q), 16, navy, True)
            h = row(item)
            design.text(
                h, UNITS[q["unit"]]["title"], "small", gray, wrap=True, stretch=1
            )
            button(
                h,
                "내 답과 해설",
                lambda pos=pos: self.note_detail(
                    keys, pos, state, offset, self.area.verticalScrollBar().value()
                ),
                "link",
            )
            button(h, "비슷한 문제", lambda q=q: self.focus(q.get("cid", q["unit"])))
            button(h, "다시 풀기", lambda q=q: self.start([q], "재풀이"), "lead")
        if offset:
            button(b, "이전 목록", lambda: self.notes(state, offset - 20))
        if offset + 20 < len(keys):
            button(b, "다음 목록", lambda: self.notes(state, offset + 20))
        self.restore_scroll(scroll)

    def analysis(self):
        scroll = self.analysis_return
        b = self.page("학습 분석", 6)
        if not self.hist:
            panel = design.empty(
                b,
                "아직 풀이 기록이 없습니다.",
                "연습을 마치면 단원별 정답률을, 시험을 치르면 과목별 점수를 볼 수 있습니다.",
            )
            button(panel, "문제은행 열기", self.bankpage)
            return

        def open_result(sid):
            self.result(
                self.store.get(sid),
                analysis_scroll=self.area.verticalScrollBar().value(),
            )

        exams = [(x, json.loads(x["result"])) for x in self.exams[:6]]
        design.metrics(
            b,
            [
                (
                    "최근 시험 평균",
                    f"{exams[0][1]['average']:g}점" if exams else "미응시",
                    navy,
                ),
                ("응시 횟수", f"{len(self.exams)}회", navy),
                ("오늘 복습", f"{len(self.due)}개", green),
            ],
        )
        if exams:
            if not self.demo:
                self.show_plan(
                    b,
                    self.recommendations(),
                    f"최근 {min(len(self.exams), 3)}회 시험에서 남은 오답과 헷갈림",
                )
            c = design.box(b, name="sheet", pad=18, gap=10)
            h = row(c)
            design.text(h, "평균 점수 추이", "section")
            h.addStretch()
            design.text(h, "합격", "caption", green)
            design.text(h, "불합격", "caption", orange)
            design.text(h, f"최근 {len(exams)}회", "caption", gray)
            c.addWidget(
                design.ScorePlot(
                    [
                        (today(e["start"])[5:10], r["average"], r["passed"])
                        for e, r in reversed(exams)
                    ]
                )
            )
            for e, r in exams:
                h = design.box(c, True, "rowLine", pad=(0, 6, 0, 0), gap=10)
                design.text(
                    h,
                    today(e["start"])[5:10] + "    " + e["label"],
                    "subject",
                    wrap=True,
                    stretch=1,
                )
                design.text(
                    h,
                    f"컴퓨터 {r['scores'][0]}점    스프레드시트 {r['scores'][1]}점",
                    "small",
                    gray,
                )
                design.text(
                    h, result_text(r), "caption", green if r["passed"] else orange
                )
                button(
                    h,
                    f"평균 {r['average']:g}점  ›",
                    lambda e=e: open_result(e["id"]),
                    "link",
                )
        else:
            button(b, "첫 모의시험 보기", self.mocks)
        label(b, "단원별 정답률", 18, navy, True)
        label(
            b,
            "연습과 시험은 따로 계산합니다. 같은 유형은 첫 답만 반영합니다. 한두 유형만 푼 단원은 ‘참고용’으로 표시합니다.",
            14,
            gray,
        )
        for mode in ["연습", "시험"]:
            first = summary(
                [
                    e
                    for e in self.events
                    if (e["mode"] == "연습") == (mode == "연습") and e["choice"]
                ]
            )[3]
            groups = defaultdict(list)
            for e in first:
                groups[e["unit"]].append(e)
            if not groups:
                continue
            c = card(b)
            label(c, mode, 16, green, True)
            for u, events in sorted(
                groups.items(),
                key=lambda pair: sum(e["ok"] for e in pair[1]) / len(pair[1]),
            ):
                n = len(events)
                ok = sum(e["ok"] for e in events)
                h = row(c)
                info = design.box(h, gap=3, stretch=1)
                design.text(info, UNITS[u]["title"], "subject", wrap=True)
                flags = sum(e["flag"] for e in events)
                detail = f"유형 {n}개 중 {ok}개 정답"
                if flags:
                    detail += f"   ·   헷갈림 {flags}개"
                if n < 3:
                    detail += "   ·   참고용"
                design.text(info, detail, "small", gray, wrap=True)
                design.text(h, f"{ok / n:.0%}", "section", gray if n < 3 else navy)
                button(h, "교재", lambda u=u: self.lesson(u))
                button(
                    h,
                    "집중 연습",
                    lambda u=u: self.focus(u) if not self.demo else self.bankpage(u),
                )
                bar(c, 100 * ok / n)
        if not self.demo:
            practice_ids = [r["id"] for r in self.hist if r["mode"] == "연습"][:10]
            repeated = [
                item
                for item in revision.priorities(self.events, self.bank, practice_ids)
                if item.wrong_sessions > 1 and item.wrong
            ]
            self.show_plan(b, repeated, "최근 연습 10회 중 반복해서 틀린 개념")
        pain = Counter(
            (self.bank[k]["unit"], self.bank[k]["detail"])
            for k in self.review
            if k in self.bank and self.latest[k]["choice"]
        )
        if pain:
            label(b, "다시 볼 개념   ·   최근 오답과 헷갈림", 18, navy, True)
            c = card(b)
            for (u, topic), count in pain.most_common(6):
                h = row(c)
                label(h, f"{UNITS[u]['title']}    /    {topic}    {count}문항", 15)
                h.setStretch(0, 1)
                button(h, "교재", lambda u=u: self.lesson(u))
                button(h, "관련 문제", lambda u=u, t=topic: self.target(u, t))
        label(b, "전체 풀이 기록", 18, navy, True)
        history = design.box(b, name="sheet")
        for e in self.hist:
            button(
                history,
                today(e["start"]) + "     " + e["label"] + "    ›",
                lambda e=e: open_result(e["id"]),
                "entry",
            )
        self.restore_scroll(scroll)

    def target(self, u, topic):
        candidates = [q for q in self.core if q["unit"] == u and q["detail"] == topic]
        self.practice(candidates, min(5, len(candidates)), "집중 복습")

    def settings(self):
        b = self.page("설정 및 백업", 7)
        if not self.demo:
            button(self.top, "학습 계획", self.daily)
        c = card(b)
        label(c, "학습 기록 저장 위치", 18, navy, True)
        label(c, str(self.store.path), 14, gray)
        label(
            c,
            "풀이 기록은 이 PC에 자동으로 저장됩니다. 다른 PC로 옮길 때는 백업 파일과 함께 그림과 PDF가 담긴 폴더도 복사하세요.",
        )

        def backup():
            name, _ = QFileDialog.getSaveFileName(
                self, "백업 저장", "Comwhal-backup.sqlite3", "SQLite (*.sqlite3)"
            )
            if name:
                try:
                    self.store.backup(name)
                except (sqlite3.Error, OSError, ValueError) as e:
                    return QMessageBox.warning(self, "백업 실패", str(e))
                QMessageBox.information(self, "백업", "저장했습니다.")

        def restore(name=None):
            if not name:
                name, _ = QFileDialog.getOpenFileName(
                    self,
                    "백업 선택",
                    str(self.store.path.parent),
                    "SQLite (*.sqlite3 *.bak)",
                )
            if (
                name
                and QMessageBox.question(
                    self,
                    "복원",
                    f"{Path(name).name}\n현재 기록을 따로 저장한 뒤 이 백업으로 되돌릴까요?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                == QMessageBox.Yes
            ):
                try:
                    previous = self.store.restore(name)
                    self.list_return = None
                except (sqlite3.Error, OSError, KeyError, ValueError, TypeError) as e:
                    return QMessageBox.warning(self, "복원 실패", str(e))
                QMessageBox.information(
                    self,
                    "복원 완료",
                    f"복원 전 기록은 다음 파일에 보관했습니다.\n{previous}",
                )
                if self.store.active:
                    self.play(self.store.get(self.store.active))
                else:
                    self.home()

        h = row(c)
        button(h, "백업 저장", backup, "primary")
        button(h, "백업 복원", restore)
        snapshots = sorted(
            self.store.path.parent.glob("auto-?.bak"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        label(
            c,
            "자동 백업   ·   기록이 있으면 하루 첫 실행 때 저장합니다. 같은 요일의 백업은 다음 주에 교체됩니다.",
            14,
            gray,
        )
        if snapshots:
            h = row(c)
            choices = combo(
                h,
                [
                    datetime.fromtimestamp(p.stat().st_mtime).strftime(
                        "%Y.%m.%d   %H:%M"
                    )
                    for p in snapshots
                ],
            )
            choices.setAccessibleName("자동 백업 날짜")
            button(
                h,
                "선택한 날짜로 복원",
                lambda: restore(snapshots[choices.currentIndex()]),
            )
        button(
            c,
            "기록 폴더 열기",
            lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(self.store.path.parent))
            ),
            "link",
        )
        c = card(b)
        label(c, f"콘텐츠  {design.VERSION}   /   2027~2029 필기", 17, navy, True)
        counts = Counter(
            "구기출 보관함" if archived(q) else q["kind"] for q in self.bank.values()
        )
        for k, v in counts.items():
            line = design.box(c, True, "rowLine", pad=(0, 8, 0, 0))
            design.text(line, k)
            line.addStretch()
            design.text(line, f"{v:,}문항", "subject", green)
        label(
            c,
            "자체 제작·예상 문제는 AI로 작성했습니다. 기출·복원 문제는 제공처의 정답으로 채점합니다. 일부 문항은 아직 검토 중입니다.",
            14,
            gray,
        )
        label(c, "글꼴    SUITE   ·   SUNN   ·   SIL Open Font License 1.1", 14, gray)
        for path in sorted((EXTERNAL / "content/sources/cache").glob("*.pdf")):
            button(
                c,
                "출제기준 원문" if "syllabus" in path.name else "2급 개편 대조표",
                lambda path=path: QDesktopServices.openUrl(
                    QUrl.fromLocalFile(str(path))
                ),
            )


def create_application(args):
    if sys.platform == "win32":
        from ctypes import windll

        windll.shell32.SetCurrentProcessExplicitAppUserModelID("ComwhalTutor.Desktop")
    configure_renderer()
    app = QApplication(args)
    app.setWindowIcon(design.QIcon(str(ROOT / "assets/ComwhalTutor.ico")))
    return app


def main():
    app = create_application(sys.argv)
    path = Path(
        os.environ.get(
            "COMWHAL_DATA", Path(os.getenv("LOCALAPPDATA", ROOT)) / "ComwhalTutor"
        )
    )
    path.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(path / "study.lock"))
    if not lock.tryLock(100):
        QMessageBox.warning(
            None, "컴활 튜터", "이미 실행 중이거나 저장 폴더를 열 수 없습니다."
        )
        return 1

    def error(t, v, tb):
        import traceback

        (path / "last-error.log").write_text(
            "".join(traceback.format_exception(t, v, tb)), "utf8"
        )
        QMessageBox.critical(
            None, "오류", f"{v}\n기록을 초기화하지 않았습니다.\n{path}"
        )

    sys.excepthook = error
    try:
        store = Store(path / "study.sqlite3")
        if (
            store.db.execute("pragma user_version").fetchone()[0] == 2
            or store.db.execute(
                "select 1 from session union all select 1 from reading limit 1"
            ).fetchone()
        ):
            autosave = path / ("auto-" + str(datetime.now().weekday()) + ".bak")
            if (
                not autosave.exists()
                or datetime.fromtimestamp(autosave.stat().st_mtime).date()
                != datetime.now().date()
            ):
                try:
                    store.backup(autosave)
                except (sqlite3.Error, OSError, ValueError) as e:
                    QMessageBox.warning(
                        None,
                        "자동 백업 실패",
                        f"기존 기록은 그대로입니다. 설정에서 백업을 따로 저장하세요.\n{e}",
                    )
        window = Window(store)
        window.show()
        return app.exec()
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, RuntimeError):
        error(*sys.exc_info())
        return 1
    finally:
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
