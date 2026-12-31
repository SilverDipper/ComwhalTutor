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

    def test_basic_content_keeps_keys(self):
        from engine import DISTRACTORS, PROMPTS, TERM_NOTES

        basic = [q for q in self.questions if q["difficulty"] == "기초"]
        self.assertEqual(len({q["stem"] for q in basic}), 118)
        self.assertEqual(set(PROMPTS), set(TERM_NOTES))
        for q in basic:
            name = q["id"].split("-", 1)[1]
            self.assertEqual(q["stem"], PROMPTS[name])
            self.assertEqual(q["options"][q["ids"].index(q["answer"])], name)
            for k, note in zip(q["options"], q["feedback"], strict=True):
                if name == k:
                    self.assertEqual(note, TERM_NOTES[k])
                else:
                    self.assertEqual(note, DISTRACTORS[name, k])
                    self.assertNotEqual(note, TERM_NOTES[k])
        self.assertIn("2700%", DISTRACTORS["0000", "0%"])
        self.assertEqual(len(DISTRACTORS), 3 * len(basic))
        self.assertIn("영업1팀", TERM_NOTES["찾기 및 바꾸기"])
        self.assertIn("고양이", TERM_NOTES["지도 학습"])
        self.assertIn("노트북", DISTRACTORS["DHCP", "DNS"])
        self.assertIn("500만 원", DISTRACTORS["목표값 찾기", "데이터 표"])

    def test_mixed_exam(self):
        from collections import Counter

        from engine import MIX, SUB, core_question, mixed_exam

        pool = list(self.bank.values())
        with self.assertRaises(ValueError):
            mixed_exam([q for q in pool if q["kind"] != "복원"])
        if not any(q["kind"] == "복원" for q in pool):
            self.skipTest("개인 자료 없음")
        first = mixed_exam(pool)
        groups = {q["group"] for q in first}
        second = mixed_exam(pool, groups)
        self.assertFalse(groups.intersection(q["group"] for q in second))
        self.assertEqual(len({q["group"] for q in second}), 40)
        self.assertTrue(all(core_question(q) for q in second))
        for s in SUB:
            self.assertEqual(
                Counter(q["kind"] for q in second if q["subject"] == s), MIX
            )
        answers = {q["id"]: q["answer"] for q in second}
        self.assertEqual(grade(second, answers, [])["scores"], [100, 100])

    def test_personal_mock_resume_and_transfer(self):
        from engine import mixed_exam

        if not any(q["kind"] == "복원" for q in self.bank.values()):
            self.skipTest("개인 기출 자료 없음")
        sheet = mixed_exam(self.bank.values())
        sid = self.s.start(sheet, "혼합 모의", "모의")
        quotas = {"computer": 8, "spreadsheet": 16}
        for i, q in enumerate(sheet):
            if i == 19:
                self.s.db.close()
                self.t += 30
                self.s = self.connection()
                saved = self.s.get(sid)
                self.assertEqual(self.s.active, sid)
                self.assertEqual(saved["sheet"], sheet)
                self.assertEqual(saved["pos"], 18)
                self.assertEqual(len(saved["answers"]), 19)
            self.s.change(sid, "move", i)
            right = quotas[q["subject"]] > 0
            if right:
                quotas[q["subject"]] -= 1
            choice = next(k for k in q["ids"] if (k == q["answer"]) == right)
            self.s.change(sid, "choose", choice)
        result = self.s.change(sid, "submit")
        self.assertEqual(result["result"]["scores"], [40, 80])
        self.assertTrue(result["result"]["passed"])
        backup = self.path.with_suffix(".bak")
        self.s.backup(backup)
        target = Store(self.path.with_name("restored.db"))
        self.addCleanup(target.db.close)
        target.restore(backup)
        self.assertEqual(target.get(sid), result)
        self.assertEqual(len(target.events(False)), 40)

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

    def test_backup_refuses_inconsistent_sessions(self):
        q = self.questions[0]
        sid = self.s.start([q], "첫 풀이")
        self.s.change(sid, "choose", q["answer"])
        original = self.s.change(sid, "submit")
        path = self.path.with_suffix(".bak")
        with self.assertRaises(ValueError):
            self.s.backup(self.path)
        for sql in [
            "update session set pos=1",
            "update session set flags='[123]'",
            "update session set answers='{}'",
            "update session set result='{}'",
            "update attempt set flag=1",
            "delete from attempt",
            "drop index active",
        ]:
            with self.subTest(sql=sql):
                self.s.backup(path)
                db = sqlite3.connect(path)
                with db:
                    db.execute(sql)
                db.close()
                with self.assertRaises(ValueError):
                    self.s.restore(path)
                self.assertEqual(self.s.get(sid), original)

    def test_restore_timed_and_undo(self):
        sheet = assemble(self.questions)
        sid = self.s.start(sheet, "시험", "모의")
        self.s.change(sid, "choose", sheet[0]["answer"])
        path = self.path.with_suffix(".bak")
        self.s.backup(path)
        original = self.s.change(sid, "submit")
        self.t += 300
        previous = self.s.restore(path)
        self.assertEqual(self.s.active, sid)
        self.assertEqual(self.s.left(self.s.get(sid)), 2100)
        self.s.change(sid, "mark")
        self.s.change(sid, "submit")
        self.s.restore(previous)
        self.assertIsNone(self.s.active)
        self.assertEqual(self.s.get(sid), original)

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
