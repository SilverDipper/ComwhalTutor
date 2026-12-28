import sqlite3
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from PySide6.QtTest import QTest

from app import QApplication, QLabel, QPushButton, Qt, Window
from engine import BOOK, UNITS, Store, assemble, content, grade, validate


class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.bank = validate(content())
        cls.questions = [q for q in cls.bank.values() if q["kind"] == "자체 제작"]

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "activity.db"
        self.t = 10000
        self.s = self.connection()

    def connection(self):
        s = Store(self.path, lambda: self.t, lambda: self.t)
        self.addCleanup(s.db.close)
        return s

    def test_bank(self):
        self.assertEqual(set(BOOK), set(UNITS))
        self.assertTrue(
            all(sum(q["unit"] == k for q in self.questions) >= 4 for k in BOOK)
        )
        self.assertEqual(len(self.questions), 130)
        for q in self.questions:
            self.assertTrue(all(q["feedback"]))
        q = self.questions[0]
        for invalid in (
            dict(q, answer="X"),
            dict(q, unit="X"),
            dict(q, options=["a"] * 4),
        ):
            with self.assertRaises(ValueError):
                validate([invalid])
        with self.assertRaises(ValueError):
            validate([q, q])
        with self.assertRaises(ValueError):
            assemble(self.questions[:19])

    def test_sessions(self):
        sheet = assemble(self.questions)
        sid = self.s.start(sheet, "기초", "모의")
        self.s.change(sid, "choose", "1")
        self.s.change(sid, "choose", "2")
        self.s.change(sid, "mark")
        self.s.change(sid, "move", 13)
        self.t += 180
        other = self.connection()
        r = other.get(other.active)
        self.assertEqual(other.left(r), 2220)
        self.assertEqual(r["pos"], 13)
        self.assertEqual(r["flags"], [sheet[0]["id"]])
        sheet[0] = dict(sheet[0], stem="changed")
        self.assertNotEqual(r["sheet"][0]["stem"], "changed")
        self.t += 2220
        r = other.change(sid, "choose", "1")
        self.assertEqual(r["result"]["missing"], 39)
        self.assertEqual(list(r["answers"].values()), ["2"])
        self.assertEqual(self.s.change(sid, "submit")["result"], r["result"])
        self.assertEqual(len(other.events(False)), 40)

    def test_recovery(self):
        q = self.questions[0]
        sid = self.s.start([q], "문제")
        self.s.change(sid, "mark")
        self.s.change(sid, "choose", q["answer"])
        self.s.change(sid, "choose", "1")
        self.s.change(sid, "submit")
        self.assertEqual(len(self.s.events(False)), 1)
        self.assertEqual(self.s.events(False)[0]["ok"], 1)
        self.assertFalse(self.s.events(True))
        backup = self.path.with_suffix(".bak")
        self.s.backup(backup)
        self.s.change(self.s.start([q], "다시"), "submit")
        self.s.restore(backup)
        self.assertEqual(len(self.s.history(False)), 1)
        bad = self.path.with_suffix(".bad")
        bad.write_bytes(b"not a database")
        with self.assertRaises(sqlite3.Error):
            self.s.restore(bad)
        self.assertEqual(len(self.s.history(False)), 1)

    def test_windows(self):
        w = Window(self.s)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        self.addCleanup(w.close)
        w.show()
        for size in [(1024, 640), (1280, 800)]:
            w.resize(*size)
            for page in (
                w.home,
                w.lessons,
                lambda: w.lesson("U15"),
                w.bankpage,
                w.papers,
                w.mocks,
                w.notes,
                w.analysis,
                w.settings,
            ):
                page()
                self.app.processEvents()
                self.assertEqual(w.area.horizontalScrollBar().maximum(), 0, page)
        q = self.questions[0]
        w.start([q], "학습")
        w.act("mark")
        w.act("choose", q["answer"])
        self.assertTrue(
            any(
                f"정답은 {q['ids'].index(q['answer']) + 1}번입니다." in l.text()
                for l in w.centralWidget().findChildren(QLabel)
            )
        )
        w.submit()
        w.notes()
        self.assertIn(q["id"], w.review)
        sheet = assemble(self.questions)
        w.start(sheet, "시험", "모의")
        self.app.processEvents()
        self.assertFalse(
            any(
                sheet[0]["feedback"][0] in l.text()
                for l in w.centralWidget().findChildren(QLabel)
            )
        )
        self.app.processEvents()
        QTest.mouseClick(
            next(
                btn
                for btn in w.centralWidget().findChildren(QPushButton)
                if btn.text() == "1"
            ),
            Qt.LeftButton,
        )
        self.app.processEvents()
        self.assertEqual(w.session["answers"][sheet[0]["id"]], sheet[0]["ids"][0])
        self.t += 2401
        w.tick()
        self.assertIsNone(w.session)
        w.analysis()
        w.toggle()
        self.assertFalse(w.hist)
        w.mocks()
        next(
            btn
            for btn in w.centralWidget().findChildren(QPushButton)
            if btn.text().startswith("데모 시험")
        ).click()
        demo = w.session["sheet"]
        self.assertEqual(len(demo), 40)
        w.act("choose", next(k for k in demo[0]["ids"] if k != demo[0]["answer"]))
        w.act("submit")
        w.focus(demo[0]["cid"])
        self.assertTrue(all(q["pool"] == "transfer" for q in w.session["sheet"]))
        w.act("submit")

    def test_private(self):
        papers = defaultdict(list)
        for q in self.bank.values():
            if "round" in q:
                papers[q["round"]].append(q)
        if not papers:
            self.skipTest("private bank not installed")
        for name, sheet in papers.items():
            if len(sheet) == 40:
                result = grade(sheet, {q["id"]: q["answer"] for q in sheet}, [])
                self.assertEqual(result["average"], 100)
        w = Window(self.s)
        self.addCleanup(w.close)
        for name in ("2026 상시 03", next(k for k in papers if "정기" in k)):
            sheet = papers[name]
            w.start(sheet, name)
            w.act("choose", "1")
            w.act("submit")
            w.detail(self.s.get(self.s.history(False)[0]["id"]), 0)
            self.app.processEvents()

    def test_permutation(self):
        for _ in range(25):
            sheet = assemble(self.questions)
            for q in sheet:
                canonical = self.bank[q["id"]]
                answer = q["options"][q["ids"].index(q["answer"])]
                self.assertEqual(
                    answer,
                    canonical["options"][canonical["ids"].index(canonical["answer"])],
                )
            self.assertEqual(
                grade(sheet, {q["id"]: q["answer"] for q in sheet}, [])["average"], 100
            )

    def test_expired_on_reopen(self):
        sid = self.s.start(assemble(self.questions), "시험", "모의")
        self.s.change(sid, "choose", "1")
        self.t += 2401
        restored = self.connection()
        w = Window(restored)
        self.addCleanup(w.close)
        self.assertIsNone(restored.active)
        self.assertIsNone(w.session)
        self.assertEqual(restored.get(sid)["result"]["missing"], 39)
