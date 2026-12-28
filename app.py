import json
import math
import os
import random
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLockFile, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QDesktopServices,
    QKeySequence,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

import design
import study_home
from depth import DEPTH
from engine import (
    BOOK,
    CAT,
    ROOT,
    SUB,
    UNITS,
    C,
    P,
    Store,
    archived,
    assemble,
    content,
    current_note,
    grade,
    summary,
    validate,
)
from lab_view import Lab
from labs import LABS
from reading import PageImage, configure_renderer, use_font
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
QComboBox::down-arrow {image:url("ARROWICON");width:13px;height:10px}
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
green = "#087665"
gray = "#455c69"
navy = "#192e39"
orange = "#a94a2a"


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
    w.setObjectName(style)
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
    b.setTextVisible(False)
    b.setFixedHeight(7)
    b.setValue(int(value))
    parent.addWidget(b)


def subject(q):
    return SUB[q["subject"]]


def result_text(r):
    return (
        "합격 기준 충족"
        if r["passed"]
        else ("과락" if min(r["scores"]) < 40 else "평균 미달")
    )


def firstline(q):
    return q["stem"].split("①")[0][:85]


def today(ts):
    return datetime.fromtimestamp(ts).strftime("%Y.%m.%d   %H:%M")


class Window(QMainWindow):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.bank = validate(content())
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
        self.setWindowTitle("컴활 튜터   ·   Comwhal Tutor")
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
        self.shortcuts = []
        for k in ["1", "2", "3", "4", "Left", "Right"]:
            key = QShortcut(QKeySequence(k), self)
            key.activated.connect(lambda k=k: self.hotkey(k))
            self.shortcuts.append(key)
        if store.active:
            self.play(store.get(store.active))
        else:
            self.home()

    def page(self, title, section=0, exam=False):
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
        home = not exam and section == 0
        if home:
            self.top = study_home.topbar(self, main)
        else:
            self.top = QHBoxLayout()
            self.top.setContentsMargins(30, 19, 32, 13)
            main.addLayout(self.top)
            label(self.top, title, 24, navy, True).setWordWrap(section != 1)
            self.top.addStretch()
            if not exam:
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
        main.addWidget(area, 1)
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
        self.events = [e for e in attempts if not self.bank[e["qid"]].get("disputed")]
        self.latest, self.wrong, self.seen, self.first = summary(attempts)
        history = self.store.history(self.demo)
        old_ids = self.store.archive_sessions(history) if not self.demo else set()
        self.archive_hist = [x for x in history if x["id"] in old_ids]
        self.hist = [x for x in history if x["id"] not in old_ids]
        self.exams = [x for x in self.hist if x["mode"] != "연습"]
        self.read = {x[0] for x in self.store.db.execute("select unit from reading")}
        self.pool = [
            q
            for q in self.bank.values()
            if q["id"] not in self.archive_ids and (q["kind"] == "데모") == self.demo
        ]
        self.review = [
            key
            for key, e in self.latest.items()
            if not self.bank[key].get("disputed") and (not e["ok"] or e["flag"])
        ]

    def toggle(self):
        self.demo = not self.demo
        self.home()

    def home(self):
        b = self.page("학습 홈")
        study_home.dashboard(self, b)

    def lessons(self, sub=None):
        b = self.page("개념 교재", 1)
        button(self.top, "교재 실습", lambda: self.experiment("rule"))
        button(self.top, "심화 목차", lambda: self.depth_index("U15"), "primary")
        h = row(b)
        for s, name in SUB.items():
            button(h, name, lambda s=s: self.lessons(s), "picked" if s == sub else "")
        for u, x in UNITS.items():
            if sub and x["subject_id"] != sub:
                continue
            c = card(b, pad=15)
            h = row(c)
            label(h, f"{u[1:]}    {x['title']}", 17, navy, True)
            button(
                h,
                "읽음  ✓" if u in self.read else "학습하기",
                lambda u=u: self.lesson(u),
                "picked" if u in self.read else "",
            )
            first = next((k for k, v in LABS.items() if v[0] == u), None)
            if first:
                button(h, "실습", lambda k=first: self.experiment(k), "picked")
            if u in DEPTH:
                button(
                    h,
                    f"심화 {len(DEPTH[u])}절",
                    lambda u=u: self.depth_index(u),
                    "primary",
                )
            label(c, LESSONS[u].title + "   /   " + LESSONS[u].example, 16, green)
            label(c, x["objectives"], 14, gray)

    def study_depth(self, u, index=0):
        sections = DEPTH[u]
        sec = sections[index]
        b = self.page(f"{u[1:]}   {UNITS[u]['title']}   ·   심화", 1)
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
        label(
            c,
            f"{index + 1:02} / {len(sections):02}      2027 필기   ·   {UNITS[u]['pages']}쪽    ·    교재 대조표 순번 "
            + ", ".join(map(str, sec.refs)),
            14,
            green,
            True,
        )
        label(c, sec.title, 22, navy, True)
        label(c, sec.concept, 17)
        label(c, sec.method, 16)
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
                    else ("#ddf3ed" if j == 0 else "#eff5f8" if r % 2 else "#f6f9fb")
                )
                fg = "white" if not r else green if not j else navy
                item.setStyleSheet(
                    f"background:{bg};color:{fg};font-size:15px;font-weight:{600 if not r or not j else 500};padding:7px 3px"
                )
                table.addWidget(item, r, j)
                table.setColumnStretch(j, 1)
        c = card(b, "hero", 18)
        label(c, "계산과 판정   ·   자체 제작 예제", 14, green, True)
        label(c, sec.question, 18, navy, True)

        def toggle():
            on = result.isHidden()
            result.setVisible(on)
            explain.setText("풀이 접기" if on else "풀이와 오답 분석 보기")
            if on:
                QTimer.singleShot(
                    0,
                    self,
                    lambda: (
                        self.area.ensureWidgetVisible(result, 10, 30)
                        if self.area.widget() is page
                        else None
                    ),
                )

        page = self.area.widget()
        explain = button(c, "풀이와 오답 분석 보기", toggle, "primary")
        result = QWidget()
        solution = QVBoxLayout(result)
        solution.setContentsMargins(0, 4, 0, 5)
        label(solution, sec.solution, 17)
        label(solution, "오답을 가르는 조건", 15, orange, True)
        label(solution, sec.trap, 16)
        c.addWidget(result)
        result.hide()
        c = card(b, pad=17)
        label(c, "조건을 바꾼 문제   ·   자체 제작", 14, green, True)
        label(c, sec.variation, 17, navy, True)

        def toggle_variant():
            on = reasoning.isHidden()
            reasoning.setVisible(on)
            variant.setText("변형 풀이 접기" if on else "변형 풀이 보기")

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
                "자료에 실린 정답으로 채점하고 결과를 학습 기록에 남깁니다.",
                14,
                gray,
            )
        h = row(b)
        button(h, "심화 목차", lambda: self.depth_index(u))
        if index + 1 < len(sections):
            button(h, "다음 절", lambda: self.study_depth(u, index + 1), "primary")

    def depth_index(self, u):
        b = self.page("필기 심화 교재", 1)
        button(self.top, "기본 교재", lambda: self.lesson(u))
        h = row(b)
        for key, name in [
            ("U03", "자료 표현"),
            ("U04", "네트워크"),
            ("U15", "함수"),
            ("U17", "데이터 분석"),
        ]:
            button(
                h,
                name,
                lambda key=key: self.depth_index(key),
                "picked" if key == u else "",
            )
        c = card(b, pad=18)
        label(c, UNITS[u]["title"] + f"   ·   {len(DEPTH[u])}개 절", 19, navy, True)
        search = QLineEdit()
        search.setPlaceholderText("제목과 본문 검색   예  COUNTIF, 조건, 빈 셀")
        c.addWidget(search)
        rows = []
        for i, sec in enumerate(DEPTH[u]):
            w = button(
                c, f"{i + 1:02}     {sec.title}", lambda i=i: self.study_depth(u, i)
            )
            w.setStyleSheet("text-align:left;padding:12px")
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
        b = self.page(f"{unit[1:]}   교재 실습", 1)
        button(self.top, "본문으로", lambda: self.lesson(unit))
        keys = list(LABS)
        menu = combo(b, [f"{v[0][1:]}    {v[1]}" for v in LABS.values()])
        menu.setCurrentIndex(keys.index(key))
        menu.activated.connect(lambda i: self.experiment(keys[i]))
        b.addWidget(Lab(key))
        label(
            b,
            "자체 제작 실습은 성적에 포함되지 않습니다. 실습을 닫으면 입력한 값은 사라집니다.",
            14,
            gray,
        )

    def lesson(self, u):
        b = self.page(u[1:] + "   " + UNITS[u]["title"], 1)
        chapter = LESSONS[u]
        body, tip, terms = BOOK[u]
        button(self.top, "목차", lambda: self.lessons(UNITS[u]["subject_id"]))
        c = card(b, pad=20)
        if u in DEPTH:
            button(
                c,
                f"심화 목차   ·   {len(DEPTH[u])}개 절   ›",
                lambda: self.depth_index(u),
                "picked",
            )
        for key, lab in LABS.items():
            if lab[0] == u:
                button(
                    c,
                    "실습   /   " + lab[1],
                    lambda key=key: self.experiment(key),
                    "primary",
                )
        expected = [q for q in self.pool if q["kind"] == "예상" and q["unit"] == u]
        if expected:
            button(
                c,
                f"2027 예상 문제 풀기   ·   {len(expected)}문항",
                lambda: self.start(expected, "2027 예상 문제"),
                "picked",
            )
        label(c, chapter.title, 22, navy, True)
        label(c, chapter.intro, 17)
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
            w.setStyleSheet(
                "QPushButton:checked {background:#087665;color:white;border-color:#087665;}"
            )
            tabs.append(w)
        show_scene(0)
        c = card(b, pad=19)
        label(c, chapter.heading, 16, green, True)
        label(c, chapter.extension, 17)
        for topic, description in chapter.points:
            label(c, topic, 16, green, True)
            label(c, description, 16)

        c = card(b, pad=19)
        label(c, "응용 예제", 15, green, True)
        label(c, chapter.example, 19, navy, True)
        label(c, chapter.prompt, 17)

        def toggle_steps():
            expanded = steps[0].isHidden()
            for part in steps:
                part.setVisible(expanded)
            reveal.setText("풀이 접기" if expanded else "풀이 보기")

        reveal = button(c, "풀이 보기", toggle_steps)
        steps = [label(c, part, 17) for part in chapter.steps]
        for part in steps:
            part.hide()
        c = card(b, pad=20)
        label(c, "필기 연습   ·   자체 제작   ·   성적 미반영", 14, green, True)
        label(c, chapter.question, 18, navy, True)
        options = []
        explanations = []

        def check(index):
            correct = chapter.answer
            for k, (btn, desc) in enumerate(options):
                btn.setChecked(k == index)
                chosen = k == index
                color = green if k == correct else orange if chosen else navy
                desc.setStyleSheet(
                    f"color:{color};font-size:16px;font-weight:{700 if k == correct or chosen else 500}"
                )
                note = explanations[k]
                prefix = "정답" if k == correct else "오답"
                note.setText(f"{prefix}   {chapter.reasons[k]}")
                note.setStyleSheet(
                    f"color:{green if k == correct else gray};font-size:15px;padding-left:58px"
                )
                note.show()
            verdict.setText(
                f"정답은 {correct + 1}번입니다."
                if index == correct
                else f"내 답 {index + 1}번    ·    정답 {correct + 1}번"
            )
            verdict.show()

        verdict = label(c, "", 16, navy, True)
        verdict.hide()
        for i, title in enumerate(chapter.choices):
            line = row(c)
            btn = button(line, str(i + 1), lambda i=i: check(i))
            btn.setCheckable(True)
            btn.setAccessibleName(f"{i + 1}번 {title}")
            btn.setStyleSheet("QPushButton:checked {background:#18364b;color:white;}")
            desc = label(line, title, 16)
            desc.setCursor(Qt.PointingHandCursor)
            desc.mousePressEvent = lambda e, btn=btn: btn.click()
            line.setStretch(1, 1)
            options.append((btn, desc))
            note_row = label(c, "", 15, gray)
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
                "풀이 결과는 학습 기록에 반영됩니다. 구버전 메뉴와 동작은 당시 기준을 따릅니다.",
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
                "이 단원은 위의 예상 문제와 단원 확인 문제로 연습할 수 있습니다.",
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
            label(c, key, 16, green, True)
            label(c, value, 16)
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
                    "insert or replace into reading values(?,?)", (u, time.time())
                )
            self.read.add(u)
            finish.setText("읽음  ✓")
            finish.setEnabled(False)

        finish = button(h, "읽음  ✓" if u in self.read else "읽음 표시", done)
        finish.setEnabled(u not in self.read)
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
        if archive:
            label(
                h,
                "2001~2016년  ·  보관함에서 푼 문제는 기본 학습 통계와 복습에 포함되지 않습니다.",
                14,
                gray,
            )
        else:
            label(
                h,
                "2017~2026년  ·  정기 기출과 상시 복원 문제"
                + ("" if by_year else ", 자체 제작·예상 문제"),
                14,
                gray,
            )
        h.addStretch()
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
            )

    def bankpage(self, unit=None, *, archive=False):
        b = self.page("구기출 보관함" if archive else "문제은행", 2)
        self.scope_switch(b, archive, False)
        pool = self.archive if archive else self.pool
        latest = self.archive_latest if archive else self.latest
        seen = self.archive_seen if archive else self.seen
        c = card(b)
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
        query = QLineEdit()
        query.setPlaceholderText("개념 · 지문 · 보기 검색")
        h.addWidget(query, 2)
        h = row(c)
        count = label(h, "", 15, green, True)
        limit = combo(h, ["1", "5", "10", "20"])
        limit.setCurrentIndex(1)
        matches = []
        button(
            h,
            "연습 시작",
            lambda: self.practice(
                matches,
                int(limit.currentText()),
                "구기출 연습" if archive else "문제은행",
            ),
            "primary",
        )
        label(
            b,
            "미풀이 우선   ·   정기 기출은 제공처 정답률로 난이도 추정   /   기초 75% 이상, 심화 50% 미만",
            14,
            gray,
        )
        lst = QListWidget()
        lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lst.setTextElideMode(Qt.ElideRight)
        lst.setStyleSheet(
            "QListWidget{background:white;border:1px solid #dae5eb;border-radius:10px} QListWidget::item{padding:12px;border-bottom:1px solid #e6ebef} QListWidget::item:selected{background:#dcf6ef;color:#155c51}"
        )
        lst.setMinimumHeight(310)
        b.addWidget(lst, 1)

        def update():
            matches.clear()
            lst.clear()
            for q in pool:
                if q.get("pool") == "transfer":
                    continue
                if (
                    scope.currentIndex()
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
                if "".join(query.text().lower().split()) not in "".join(
                    (q["detail"] + q["stem"] + " ".join(q["options"])).lower().split()
                ):
                    continue
                matches.append(q)
            matches.sort(key=lambda x: x["group"] in seen)
            count.setText(f"{len(matches):,}문항")
            for q in matches:
                lst.addItem(
                    f"{q.get('round', q['kind'])}    ·   {q['unit']}   {q.get('compat', '')}    {firstline(q)}"
                )

        for w in (sub, units, kind, level, state, scope):
            w.currentIndexChanged.connect(update)
        query.textChanged.connect(update)
        lst.itemActivated.connect(
            lambda it: self.start([matches[lst.row(it)]], "한 문제")
        )
        button(
            b,
            "선택한 문제 풀기",
            lambda: (
                self.start([matches[lst.currentRow()]], "한 문제")
                if lst.currentRow() >= 0
                else None
            ),
        )
        update()

    def practice(self, qs, n, labeltext):
        pool = list(qs)
        random.shuffle(pool)
        seen = self.archive_seen if pool and archived(pool[0]) else self.seen
        pool.sort(key=lambda x: (x["group"] in seen, x["id"] not in self.review))
        unique = {}
        for q in pool:
            unique.setdefault(q["group"], q)
        chosen = list(unique.values())[:n]
        if not chosen:
            return QMessageBox.information(self, "연습", "해당 조건에 문항이 없습니다.")
        if (
            len(chosen) < n
            and QMessageBox.question(
                self,
                "문항 수",
                f"중복 제외 {len(chosen)}문항만 가능합니다. 시작할까요?",
            )
            != QMessageBox.Yes
        ):
            return
        self.start(chosen, labeltext)

    def papers(self, year=None, *, archive=False):
        b = self.page("구기출 보관함" if archive else "기출 회차", 3)
        self.scope_switch(b, archive, True)
        if self.demo:
            button(b, "개인 학습으로 전환", self.toggle)
            return
        groups = defaultdict(list)
        for q in self.archive if archive else self.pool:
            if "round" in q:
                groups[q["round"]].append(q)
        label(
            b,
            "시나공 상시 복원  ·  CBT문제은행 정기 기출 전재본\n예전 문제의 화면과 메뉴는 Windows 11이나 Office 2021과 다를 수 있습니다.",
            15,
            gray,
        )
        h = row(b)
        years = sorted({s[:4] for s in groups}, reverse=True)
        if years:
            choice = combo(h, years)
            choice.setCurrentText(year or years[0])
            choice.currentTextChanged.connect(
                lambda value: self.papers(value, archive=archive)
            )
        button(
            h,
            "기존 HTML 자료실  ↗",
            lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(ROOT / "Comwhal-Past.html"))
            ),
        )
        if not groups:
            label(b, "개인용 자료가 설치되지 않았습니다.")
        for name, qs in sorted(groups.items(), reverse=True):
            if name[:4] != choice.currentText():
                continue
            qs.sort(key=lambda q: q["number"])
            c = card(b)
            h = row(c)
            label(
                h, f"{name}   ·   {qs[0]['kind']}   /   {len(qs)}문항", 17, navy, True
            )
            button(h, "바로 해설", lambda qs=qs, name=name: self.start(qs, name))
            if any(q.get("disputed") for q in qs):
                label(
                    c,
                    "정답에 이견이 있는 문항은 자료에 실린 정답으로 채점합니다.",
                    13,
                    orange,
                )
            if archive:
                label(c, "보관용 연습", 14, gray)
            elif [x["number"] for x in qs] == list(range(1, 41)):
                button(
                    h,
                    "40분 시험",
                    lambda qs=qs, name=name: self.start(qs, name, "회차"),
                    "primary",
                )
            else:
                label(c, "오류·누락 문항을 제외한 연습만 가능합니다.", 14, orange)

    def mocks(self):
        b = self.page("CBT 모의시험", 4)
        c = card(b, "hero")
        label(c, "40문항    /    40분", 26, green, True)
        label(c, "컴퓨터 일반 20문항   +   스프레드시트 일반 20문항", 17, navy, True)
        label(
            c,
            "과목별 40점 이상, 평균 60점 이상이면 합격 기준을 충족합니다.\n창을 닫아도 시간은 흐릅니다. 마감 시 자동 제출됩니다.",
        )
        if self.demo:
            qs = [q for q in self.pool if q.get("pool") == "mock"]
            button(
                b,
                "데모 시험   ·   동일 40문항 반복",
                lambda: self.mixed(qs, "데모"),
                "primary",
            )
        else:
            for name, qs in [
                (
                    "복원 모의",
                    [
                        q
                        for q in self.pool
                        if q["kind"] == "복원" and not q.get("disputed")
                    ],
                ),
                ("기초 모의", [q for q in self.pool if q["kind"] == "자체 제작"]),
            ]:
                c = card(b)
                label(
                    c,
                    name + "    ·    " + str(len(qs)) + "문항에서 혼합 출제",
                    18,
                    navy,
                    True,
                )
                label(
                    c,
                    "이전 시험의 복원 문제로 구성했습니다. 2027년에 추가된 AI 내용은 개념 교재에서 다룹니다."
                    if name == "복원 모의"
                    else "용어와 개념을 익히고 간단한 계산을 연습하는 자체 제작 문제입니다.",
                    14,
                    gray,
                )
                button(
                    c,
                    "시험 시작",
                    lambda qs=qs, name=name: self.mixed(qs, name),
                    "primary",
                )

    def mixed(self, qs, name):
        try:
            questions = assemble(qs)
        except ValueError as exc:
            return QMessageBox.information(self, "출제 문항 부족", str(exc))
        self.start(questions, name, "모의")

    def start(self, qs, name, mode="연습"):
        try:
            self.play(self.store.get(self.store.start(qs, name, mode)))
        except ValueError as e:
            QMessageBox.warning(self, "시작할 수 없습니다", str(e))

    def hotkey(self, k):
        if not self.session:
            return
        if k in ("Left", "Right"):
            self.act("move", self.session["pos"] + (1 if k == "Right" else -1))
        else:
            self.act(
                "choose", self.session["sheet"][self.session["pos"]]["ids"][int(k) - 1]
            )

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
        if (
            r["deadline"]
            and QMessageBox.question(
                self,
                "시험 제출",
                f"아직 {missing}문항을 풀지 않았습니다. 이대로 제출할까요?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        if self.session is r:
            self.act("submit")

    def closeEvent(self, event):
        if self.session:
            self.store.change(self.session["id"], "save")
        event.accept()

    def artwork(self, c, q, field):
        for clip in q[field]:
            c.addWidget(PageImage(P / q["pdf"], 625, clip))

    def picture(self, c, pix, width):
        if pix.isNull():
            raise ValueError("그림을 읽지 못했습니다.")
        c.addWidget(PageImage(pix, width))

    def display(self, c, q, selected, reveal, live):
        q = current_note(q, self.bank)
        if q["kind"] == "예상":
            label(c, "2027 예상 문제   ·   AI로 만든 연습 문항", 14, green, True)
        if archived(q):
            label(c, "구기출 보관함   ·   기본 학습 통계 제외", 14, orange, True)
        if q.get("clips"):
            self.artwork(c, q, "clips")
        else:
            label(c, q["stem"], 19, navy, True)
        pics = q.get("pics", [[] for _ in range(5)])
        for img in pics[0]:
            self.picture(c, QPixmap(str(P / "web" / img)), 560)
        if q.get("pdf"):
            opt = row(c)
        for i, (oid, text) in enumerate(zip(q["ids"], q["options"])):
            active = selected == oid
            correct = reveal and oid == q["answer"]
            if q.get("pdf"):
                if live:
                    button(
                        opt,
                        str(i + 1) + ("  ✓" if active else ""),
                        lambda oid=oid: self.act("choose", oid),
                        "picked" if active else "",
                    )
                continue
            box = card(c, "hero" if correct else "card", 12)
            h = row(box)
            if live:
                btn = button(
                    h,
                    str(i + 1),
                    lambda oid=oid: self.act("choose", oid),
                    "picked" if active else "",
                )
                btn.setFixedWidth(47)
            w = label(
                h,
                ("✓  " if active else "")
                + ("" if live else str(i + 1) + "    ")
                + text,
                16,
                green if correct or active else navy,
                active or correct,
            )
            if live:
                w.setCursor(Qt.PointingHandCursor)
                w.mousePressEvent = lambda e, oid=oid: self.act("choose", oid)
            for img in pics[i + 1]:
                self.picture(box, QPixmap(str(P / "web" / img)), 315)
            if reveal and q.get("feedback"):
                label(box, q["feedback"][i], 14, gray)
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
                        f"Excel {evidence.get('version', '')}에서 계산 사례 {evidence['count']}건 확인  ·  일부 보기와 입력 조건을 검산했습니다.",
                        14,
                        gray,
                    )
            if "rate" in q:
                label(
                    c,
                    f"제공처 정답률 {q['rate']}%    ·    추정 난이도 {q['difficulty']}",
                    14,
                    gray,
                )
            caution = CAUTION_TEXT.get(q.get("caution"), q.get("caution"))
            if q.get("compat") and caution:
                label(
                    c,
                    f"{q['compat']}    {caution}",
                    14,
                    orange if q["compat"] != "개념 복습" else gray,
                )
            if q.get("feedback") and q.get("round") and not q.get("pdf"):
                label(c, "선택지별 해설은 AI가 작성했습니다.", 14, gray)
            if q.get("pdf") and q.get("feedback"):
                label(c, "선택지별 보충 설명   ·   AI 작성", 15, green, True)
                for i, note in enumerate(q["feedback"], 1):
                    label(c, f"{i}    {note}", 15, green if i == a else navy)
            if q.get("solution"):
                label(c, "시나공 해설", 16, green, True)
                self.artwork(c, q, "solution")
            elif q.get("comment") and not q.get("feedback"):
                label(
                    c,
                    "CBT문제은행 이용자 해설입니다. 원문과 보기 순서나 내용이 다를 수 있습니다.",
                    14,
                    orange,
                    True,
                )
                label(c, q["comment"].replace(" 오답 노트 ", "\n\n오답 노트\n"))
            elif not q.get("feedback"):
                label(
                    c,
                    "자료에 실린 정답으로 채점했습니다. 이 문제의 해설은 아직 없습니다.",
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
            if q.get("detail") in BOOK[u][2]:
                label(c, BOOK[u][1], 14, gray)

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
        h = row(b)
        col = QVBoxLayout()
        h.addLayout(col, 1)
        c = card(col)
        label(
            c,
            f"{n + 1:02} / {len(sheet)}     {subject(q)}    ·    {q['kind']}    {q.get('round', '')}",
            15,
            green,
            True,
        )
        self.display(c, q, selected, reveal, not reveal)
        col.addStretch()
        rail = QVBoxLayout()
        h.addLayout(rail)
        panel = card(rail, pad=14)
        panel.parentWidget().setFixedWidth(252)
        label(panel, f"응답   {len(r['answers'])} / {len(sheet)}", 16, navy, True)
        bar(panel, 100 * len(r["answers"]) / len(sheet))
        buttons = row(panel)
        button(buttons, "← 이전", lambda: self.act("move", n - 1)).setEnabled(n > 0)
        button(
            buttons, "다음 →", lambda: self.act("move", n + 1), "primary"
        ).setEnabled(n < len(sheet) - 1)
        button(
            panel,
            "✓ 헷갈림" if uid in r["flags"] else "헷갈림 표시",
            lambda: self.act("mark"),
            "flag" if uid in r["flags"] else "",
        ).setEnabled(not reveal)
        if len(sheet) > 1:
            grid = QGridLayout()
            grid.setSpacing(4)
            panel.addLayout(grid)
            for j, item in enumerate(sheet):
                key = item["id"]
                w = QPushButton(str(j + 1))
                w.setFixedSize(40, 34)
                w.setStyleSheet(
                    "padding:0;font-size:13px;"
                    + ("border:2px solid #0e6f61" if n == j else "")
                )
                w.setObjectName(
                    "flag"
                    if key in r["flags"]
                    else "picked"
                    if key in r["answers"]
                    else ""
                )
                w.clicked.connect(lambda checked=False, j=j: self.act("move", j))
                grid.addWidget(w, j // 5, j % 5)
        label(panel, "1~4 선택   ·   ← → 이동\n초록은 응답, 노랑은 헷갈림", 13, gray)
        if not timed:
            label(
                panel,
                "답을 고르면 바로 채점합니다. 헷갈린 문제는 답을 고르기 전에 표시하세요.",
                13,
                gray,
            )
        rail.addStretch()
        if timed:
            self.tick()
            if self.session:
                self.timer.start(350)

    def result(self, r):
        self.demo = bool(r["demo"])
        b = self.page("풀이 결과", 6)
        r = {**r, "sheet": [current_note(q, self.bank) for q in r["sheet"]]}
        res = r["result"]
        c = card(b, "hero")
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
                f"정답에 이견이 있는 {disputed}문항은 자료에 실린 정답으로 채점했습니다. 취약점 분석에서는 제외했습니다.",
                14,
                orange,
            )
        label(c, r["label"] + "   /   " + today(r["start"]), 14, green, True)
        if "average" in res:
            label(
                c,
                f"평균 {res['average']:g}점    ·    {result_text(res)}",
                26,
                navy,
                True,
            )
            elapsed = int(r["profile"]["seconds"] - r["remaining"])
            label(
                c,
                f"컴퓨터 일반 {res['scores'][0]}점     스프레드시트 일반 {res['scores'][1]}점     미응답 {res['missing']}개     {elapsed // 60}분 {elapsed % 60}초",
                16,
            )
            if res["minimum_extra"]:
                label(
                    c,
                    f"과락과 평균 기준을 모두 충족하려면 최소 {res['minimum_extra']}문항을 더 맞혀야 합니다.",
                    15,
                    orange,
                )
            for d in grade(r["sheet"], r["answers"], r["flags"])["analysis"]:
                if not (d["wrong"] or d["uncertain_correct"]):
                    continue
                key = d["concept"]
                u = CAT[key]["scope_ids"][0] if key in CAT else key
                title = CAT[key]["title"] if key in CAT else UNITS[u]["title"]
                h = row(b)
                label(
                    h,
                    f"{title}    ·   {d['status']}    {d['answered']}응답 중 {d['wrong']}오답   /   헷갈린 정답 {d['uncertain_correct']}",
                    14,
                )
                button(h, "보완 연습", lambda key=key: self.focus(key))
        else:
            label(c, f"정답 {res['correct']} / 응답 {res['count']}문항", 24, navy, True)
        h = row(b)
        if has_archive:
            button(h, "보관 기록", self.archive_history)
        else:
            button(h, "오답노트", self.notes, "primary")
        button(h, "학습 분석", self.analysis)
        button(h, "홈", self.home)
        label(b, "문항별 해설", 18, navy, True)
        for i, q in enumerate(r["sheet"]):
            if not r["deadline"] and q["id"] not in r["answers"]:
                continue
            a = r["answers"].get(q["id"])
            status = "정답" if a == q["answer"] else "오답" if a else "미응답"
            if q.get("disputed") and a:
                status = "제공처 답과 일치" if a == q["answer"] else "제공처 답과 다름"
            h = row(b)
            label(
                h,
                f"{i + 1:02}    {status}    "
                + ("해석 주의  " if q.get("disputed") else "")
                + ("★  " if q["id"] in r["flags"] else "")
                + firstline(q),
                14,
                green if status == "정답" else gray,
            )
            button(h, "해설 보기", lambda i=i: self.detail(r, i))

    def detail(self, r, i):
        q = r["sheet"][i]
        b = self.page(f"{i + 1}번 해설", 5)
        button(self.top, "결과로", lambda: self.result(r))
        c = card(b)
        self.display(c, q, r["answers"].get(q["id"]), True, False)
        h = row(b)
        button(h, "관련 개념", lambda: self.lesson(q["unit"]))
        button(h, "다시 풀기", lambda: self.start([q], "재풀이"))
        if i + 1 < len(r["sheet"]) and (
            r["deadline"] or r["sheet"][i + 1]["id"] in r["answers"]
        ):
            button(h, "다음 해설", lambda: self.detail(r, i + 1), "primary")

    def focus(self, key):
        qs = [
            q
            for q in self.pool
            if q.get("cid", q["unit"]) == key and not q.get("disputed")
        ]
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

    def notes(self, state="복습 대상", offset=0):
        b = self.page("오답노트", 5)
        h = row(b)
        types = ["복습 대상", "오답", "헷갈림", "미응답", "재풀이 해결"]
        select = combo(h, types)
        select.setCurrentText(state)
        select.currentTextChanged.connect(self.notes)
        keys = [
            k
            for k, e in reversed(list(self.latest.items()))
            if k in self.bank
            and [
                k in self.review,
                not e["ok"] and e["choice"],
                e["flag"],
                not e["choice"],
                k in self.wrong and e["ok"],
            ][types.index(state)]
        ]
        if not keys:
            label(b, "이 조건에 해당하는 문항이 없습니다.", 16, gray)
            return
        label(h, f"{len(keys)}문항")
        button(
            h,
            "모아서 다시 풀기",
            lambda: self.practice(
                [self.bank[k] for k in keys], min(10, len(keys)), "오답 복습"
            ),
            "primary",
        )

        def show(k):
            r = self.store.get(self.latest[k]["sid"])
            self.detail(r, next(i for i, q in enumerate(r["sheet"]) if q["id"] == k))

        for k in keys[offset : offset + 20]:
            e = self.latest[k]
            q = self.bank[k]
            c = card(b, pad=16)
            label(c, firstline(q), 16, navy, True)
            h = row(c)
            label(
                h,
                today(e["stamp"])
                + "    "
                + ("제공처 기준  ·  " if q.get("disputed") else "")
                + ("헷갈림  " if e["flag"] else "")
                + ("정답" if e["ok"] else "오답" if e["choice"] else "미응답"),
                14,
                gray,
            )
            button(h, "이전 답 · 해설", lambda k=k: show(k))
            button(h, "재풀이", lambda q=q: self.start([q], "재풀이"))
            button(h, "보완 문제", lambda q=q: self.focus(q.get("cid", q["unit"])))
        if offset:
            button(b, "이전 목록", lambda: self.notes(state, offset - 20))
        if offset + 20 < len(keys):
            button(b, "다음 목록", lambda: self.notes(state, offset + 20))

    def analysis(self):
        b = self.page("학습 분석", 6)
        if not self.hist:
            label(
                card(b),
                "시험이나 연습을 마치면 여기에 결과가 표시됩니다.",
                16,
                gray,
            )
            return
        label(b, "시험 성적   ·   최근 6회", 18, navy, True)
        c = card(b)
        if not self.exams:
            label(c, "아직 시험 기록이 없습니다.")
        for e in self.exams[:6][::-1]:
            r = json.loads(e["result"])
            h = row(c)
            label(
                h,
                f"{today(e['start'])}   {e['label']}    {r['scores'][0]} / {r['scores'][1]}점",
                14,
            )
            button(
                h,
                f"평균 {r['average']:g}점  ›",
                lambda e=e: self.result(self.store.get(e["id"])),
            )
            bar(c, r["average"])
        label(b, "단원별 복습   ·   유형별 첫 시도", 18, navy, True)
        label(
            b,
            "미응답 문항과 정답에 이견이 있는 문항은 분석에서 제외합니다. 한 단원에서 세 가지 유형 이상 풀면 자주 틀리는 부분을 파악하기 쉽습니다.",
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
                label(
                    h,
                    f"{UNITS[u]['title']}   {ok}/{n}   ·   {ok / n:.0%}    헷갈림 {sum(e['flag'] for e in events)}"
                    + ("   추가 진단" if n < 3 else ""),
                    14,
                )
                button(h, "교재", lambda u=u: self.lesson(u))
                button(
                    h,
                    "집중 연습",
                    lambda u=u: self.focus(u) if not self.demo else self.bankpage(u),
                )
                bar(c, 100 * ok / n)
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
                button(h, "교재", lambda u=u: self.lesson(u))
                button(h, "관련 문제", lambda u=u, t=topic: self.target(u, t))
        label(b, "전체 풀이 기록", 18, navy, True)
        for e in self.hist:
            button(
                b,
                today(e["start"]) + "     " + e["label"] + "    ›",
                lambda e=e: self.result(self.store.get(e["id"])),
            )

    def target(self, u, topic):
        candidates = [
            q
            for q in self.pool
            if q["unit"] == u and q["detail"] == topic and not q.get("disputed")
        ]
        self.practice(candidates, min(5, len(candidates)), "집중 복습")

    def settings(self):
        b = self.page("설정 및 백업", 7)
        c = card(b)
        label(c, "학습 기록   /   SQLite", 18, navy, True)
        label(c, str(self.store.path), 14, gray)
        label(
            c,
            "학습 기록은 이 PC에 즉시 저장됩니다. 백업에는 개인용 문항과 답안이 들어 있습니다. 그림과 PDF 원본 폴더도 함께 보관하세요.",
        )

        def backup():
            name, _ = QFileDialog.getSaveFileName(
                self, "백업 저장", "Comwhal-backup.sqlite3", "SQLite (*.sqlite3)"
            )
            if name and Path(name).resolve() != self.store.path.resolve():
                self.store.backup(name)
                QMessageBox.information(self, "백업", "저장했습니다.")

        def restore():
            name, _ = QFileDialog.getOpenFileName(
                self, "백업 선택", "", "SQLite (*.sqlite3 *.bak)"
            )
            if (
                name
                and QMessageBox.question(
                    self, "복원", "현재 기록을 별도 보관한 뒤 백업 시점으로 되돌릴까요?"
                )
                == QMessageBox.Yes
            ):
                try:
                    self.store.restore(name)
                except (sqlite3.Error, OSError, KeyError, ValueError, TypeError) as e:
                    return QMessageBox.warning(self, "복원 실패", str(e))
                if self.store.active:
                    self.play(self.store.get(self.store.active))
                else:
                    self.home()

        h = row(c)
        button(h, "백업 저장", backup, "primary")
        button(h, "백업 복원", restore)
        c = card(b)
        label(c, f"콘텐츠  {design.VERSION}   /   2027~2029 필기", 17, navy, True)
        for k, v in Counter(
            "구기출 보관함" if archived(q) else q["kind"] for q in self.bank.values()
        ).items():
            label(c, f"{k}    {v:,}문항")
        label(
            c,
            "자체 제작·예상 문제는 AI의 도움을 받아 작성했습니다. 정기 기출은 다른 사이트에 실린 자료이며, 외부 자료의 정답과 해설은 아직 검수가 끝나지 않았습니다. 데모 기록은 따로 표시합니다.",
            14,
            gray,
        )
        label(c, "글꼴    SUITE   ·   SUNN   ·   SIL Open Font License 1.1", 14, gray)
        for path in sorted((C / "sources/cache").glob("*.pdf")):
            button(
                c,
                "출제기준 원문" if "syllabus" in path.name else "2급 개편 대조표",
                lambda path=path: QDesktopServices.openUrl(
                    QUrl.fromLocalFile(str(path))
                ),
            )


def main():
    configure_renderer()
    app = QApplication(sys.argv)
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
        if store.db.execute("select 1 from session limit 1").fetchone():
            autosave = path / ("auto-" + str(datetime.now().weekday()) + ".bak")
            if (
                not autosave.exists()
                or datetime.fromtimestamp(autosave.stat().st_mtime).date()
                != datetime.now().date()
            ):
                store.backup(autosave)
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
