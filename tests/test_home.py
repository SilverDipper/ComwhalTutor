import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtGui import QFontInfo
from PySide6.QtWidgets import QFrame, QLabel, QProgressBar, QPushButton

from app import QApplication, Qt, Store, Window, assemble
from engine import SUB, UNITS, archived
from reading import configure_renderer
from study_home import MENU


class StudyHome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure_renderer()
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        warning = patch(
            "app.QMessageBox.warning",
            side_effect=AssertionError("예상하지 못한 경고창"),
        )
        warning.start()
        self.addCleanup(warning.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / "study.db")
        self.addCleanup(self.store.db.close)
        self.w = Window(self.store)
        self.w.setAttribute(Qt.WA_DontShowOnScreen)
        self.w.show()
        self.addCleanup(self.w.close)
        self.flush()

    def test_scroll_and_grading(self):
        w = self.w
        w.resize(960, 620)
        sheet = assemble([q for q in w.pool if q["kind"] == "자체 제작"])
        sheet[0] = dict(sheet[0], stem=sheet[0]["stem"] + "\n자료" * 42)
        w.start(sheet, "화면 확인", "모의")
        self.flush()
        w.area.verticalScrollBar().setValue(340)
        rail = w.question_rail.verticalScrollBar()
        rail.setValue(rail.maximum())
        y = rail.value()
        for action in ("1", "F"):
            w.hotkey(action)
            self.flush()
            self.assertEqual(w.area.verticalScrollBar().value(), 340)
            self.assertEqual(w.question_rail.verticalScrollBar().value(), y)
            self.assertFalse(
                any("정답" in t.text() for t in w.question_rail.findChildren(QLabel))
            )
        w.hotkey("Right")
        self.flush()
        self.assertEqual(w.area.verticalScrollBar().value(), 0)
        w.act("submit")
        w.start(sheet[:2], "연습")
        self.flush()
        w.area.verticalScrollBar().setValue(340)
        w.hotkey("1")
        self.flush()
        self.assertEqual(w.area.verticalScrollBar().value(), 340)
        self.assertTrue(
            any("정답" in t.text() for t in w.question_rail.findChildren(QLabel))
        )

    def test_pdf_compare_and_zoom(self):
        from reading import PageImage

        w = self.w
        keys = ["2023 상시 02-31", "2024 상시 02-28", "2026 상시 03-01"]
        if not all(k in w.bank for k in keys):
            self.skipTest("개인 PDF 자료 없음")
        qs = [w.bank[k] for k in keys]
        w.resize(960, 620)
        w.start(qs, "원본 비교")
        self.flush()
        v = w.source_view
        self.assertTrue(w.area.isHidden())
        self.assertEqual(v.bars()[0].maximum(), 0)
        v.plus.click()
        self.flush()
        self.assertGreater(v.bars()[0].maximum(), 0)
        v.bars()[1].setValue(330)
        answer = next(b for b in self.buttons() if b.accessibleName() == "4번 선택")
        self.assertTrue(answer.isVisible())
        answer.click()
        self.flush()
        self.flush()
        v = w.source_view
        self.assertEqual(v.zoom, 125)
        self.assertEqual(v.axis, Qt.Vertical)
        self.assertTrue(w.area.isVisible())
        self.assertGreater(v.bars()[1].value(), 0)
        before = [b.value() for b in v.bars()]
        next(
            b for b in self.buttons() if b.accessibleName() == "1번 해설로 이동"
        ).click()
        self.flush()
        self.assertEqual([b.value() for b in v.bars()], before)
        self.assertEqual(w.session["answers"][keys[0]], qs[0]["ids"][3])
        self.assertTrue(
            w.area.findChildren(QFrame, "answerRow")[0].visibleRegion().rectCount()
        )
        w.resize(1390, 800)
        self.flush()
        self.assertEqual(v.axis, Qt.Horizontal)
        v.fit.click()
        self.flush()
        self.assertEqual(v.bars()[0].maximum(), 0)
        v.toggle.click()
        self.flush()
        self.assertFalse(v.source.isVisible())
        v.toggle.click()
        self.flush()
        self.assertTrue(v.source.isVisible())
        w.hotkey("Right")
        self.flush()
        self.assertEqual(len(w.source_view.source.findChildren(PageImage)), 2)
        w.hotkey("Right")
        self.flush()
        self.assertNotIn("원문 해설", [b.text() for b in self.buttons()])
        w.hotkey("1")
        self.flush()
        self.click("원문 해설")
        self.assertGreater(w.area.verticalScrollBar().value(), 0)
        w.detail(w.session, 2, advance=lambda: None)
        self.flush()
        self.assertTrue(w.source_view.source.isVisible())
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)

    def test_image_reference_and_timed_answers(self):
        w = self.w
        pdf = w.bank.get("2023 상시 02-31")
        photo = next((q for q in w.pool if q.get("pics") and q["pics"][0]), None)
        if not pdf or not photo:
            self.skipTest("개인 기출 자료 없음")
        sheet = assemble([q for q in w.pool if q["kind"] == "자체 제작"])
        for item in (pdf, photo):
            sheet.remove(next(q for q in sheet if q["subject"] == item["subject"]))
        sheet[:0] = [pdf, photo]
        w.resize(960, 620)
        w.start(sheet, "시험", "모의")
        self.flush()
        w.source_view.plus.click()
        self.flush()
        w.source_view.bars()[1].setValue(200)
        for key in ("2", "F"):
            w.hotkey(key)
            self.flush()
            self.flush()
            self.assertTrue(w.area.isHidden())
            self.assertNotIn(pdf["feedback"][0], self.labels())
            self.assertEqual(w.source_view.zoom, 125)
            self.assertAlmostEqual(w.source_view.bars()[1].value(), 200, delta=2)
        w.hotkey("Right")
        self.flush()
        v = w.source_view
        self.assertEqual(v.zoom, 100)
        self.assertFalse(v.inline[0].isVisible())
        v.toggle.click()
        self.flush()
        self.assertTrue(v.inline[0].isVisible())
        w.hotkey("2")
        self.flush()
        self.assertTrue(w.source_view.source.isHidden())
        self.assertNotIn(photo["feedback"][0], self.labels())

    def test_wrong_subject_count(self):
        sheet = assemble([q for q in self.w.pool if q["kind"] == "자체 제작"])
        sheet[0] = dict(sheet[0], subject="spreadsheet")
        from engine import grade

        with self.assertRaisesRegex(ValueError, "컴퓨터 일반 문항이 19개"):
            grade(sheet, {}, [])

    def test_long_formula_and_visible_choice(self):
        from reading import FormulaText

        w = self.w
        w.resize(960, 620)
        formula = (
            "=SUMPRODUCT(($A$2:$A$300>=$G$1)*($B$2:$B$300<=$G$2)"
            "*($C$2:$C$300=$G$3)*$D$2:$D$300)"
        )
        q = next(q for q in w.pool if q["kind"] == "자체 제작")
        item = dict(
            q,
            id="wrap-test",
            stem=formula,
            options=[formula, "B", "C", "D"],
            feedback=["행마다 조건을 확인하고 해당 금액을 더합니다. " * 6] * 4,
        )
        w.start([item, q], "연습")
        self.flush()
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        w.hotkey("4")
        self.flush()
        frames = w.area.findChildren(QFrame, "answerRow")
        chosen = next(f for f in frames if f.property("optionId") == q["ids"][3])
        bottom = chosen.mapTo(w.area.viewport(), chosen.rect().bottomLeft()).y()
        self.assertLess(bottom, w.area.viewport().height())
        self.assertGreater(w.area.verticalScrollBar().value(), 0)
        for width in (960, 1320, 980, 960):
            w.resize(width, 620)
            self.flush()
            self.flush()
            self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
            fields = w.area.findChildren(FormulaText)
            self.assertEqual(len(fields), 2)
            for field in fields:
                self.assertEqual(field.toPlainText(), formula)
                self.assertEqual(field.verticalScrollBar().maximum(), 0)
                self.assertEqual(field.horizontalScrollBar().maximum(), 0)
            for frame in frames:
                for text in frame.findChildren(QLabel):
                    if text.wordWrap():
                        self.assertGreaterEqual(
                            text.height(), text.heightForWidth(text.width())
                        )
        w.act("move", 1)
        self.flush()
        self.assertEqual(w.area.verticalScrollBar().value(), 0)

    def test_reveal_at_bottom(self):
        from depth import DEPTH
        from workshop import LESSONS

        w = self.w
        w.resize(960, 620)
        for title, expected in [
            ("풀이 보기", LESSONS["U15"].steps[-1]),
            ("풀이와 오답 분석 보기", DEPTH["U15"][3].trap),
            ("변형 풀이 보기", DEPTH["U15"][3].reasoning),
        ]:
            if title == "풀이 보기":
                w.lesson("U15")
            else:
                w.study_depth("U15", 3)
            self.flush()
            button = next(b for b in self.buttons() if b.text() == title)
            area = w.area
            area.ensureWidgetVisible(button, 0, 1)
            button.click()
            self.flush()
            self.flush()
            last = next(t for t in area.findChildren(QLabel) if t.text() == expected)
            end = last.mapTo(area.viewport(), last.rect().bottomLeft()).y()
            self.assertLess(end, area.viewport().height(), title)
            self.assertGreaterEqual(
                button.mapTo(area.viewport(), button.rect().topLeft()).y(), 0
            )
            area.verticalScrollBar().setValue(
                button.mapTo(area.widget(), button.rect().topLeft()).y() - 10
            )
            button.click()
            self.flush()
            before = area.verticalScrollBar().value()
            button.click()
            self.flush()
            self.assertEqual(area.verticalScrollBar().value(), before)

    def test_quiz_rows(self):
        from PySide6.QtTest import QTest

        from workshop import LESSONS

        self.assertEqual(LESSONS["U13"].choices, ("*", "~*", "?", "~?"))
        self.assertIn("150", LESSONS["U15"].question)
        self.assertIn("준호", LESSONS["U16"].question)
        w = self.w
        w.lesson("U02")
        self.flush()
        rows = w.area.widget().findChildren(QFrame, "answerRow")
        QTest.mouseClick(rows[0], Qt.LeftButton)
        self.flush()
        self.assertEqual(rows[0].property("state"), "wrong")
        self.assertEqual(rows[1].property("state"), "right")
        self.assertTrue(any("틀린 설명 · 정답" in s for s in self.labels()))
        self.assertTrue(any("맞는 설명" in s for s in self.labels()))

    def test_reading_and_answer_navigation(self):
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QComboBox, QScrollArea

        w = self.w
        w.resize(960, 620)
        w.lesson("U15")
        self.flush()
        jump = next(
            x
            for x in w.centralWidget().findChildren(QComboBox)
            if x.accessibleName() == "단원 바로 가기"
        )
        jump.activated.emit(4)
        self.assertGreater(w.area.verticalScrollBar().value(), 0)
        jump.activated.emit(1)
        self.assertLess(w.area.verticalScrollBar().value(), 10)
        items = [q for q in w.pool if q["kind"] == "예상"]
        w.start(items, "연습")
        self.flush()
        rows = w.area.widget().findChildren(QFrame, "answerRow")
        self.assertEqual(len(rows), 4)
        QTest.mouseClick(rows[0], Qt.LeftButton)
        self.flush()
        self.assertEqual(w.session["answers"][items[0]["id"]], items[0]["ids"][0])
        self.assertIn(items[0]["feedback"][0], self.labels())
        rail = w.centralWidget().findChild(QScrollArea, "questionRail")
        pos = rail.pos()
        w.area.verticalScrollBar().setValue(w.area.verticalScrollBar().maximum())
        self.flush()
        self.assertEqual(rail.pos(), pos)
        self.click("다음")
        self.assertEqual(w.session["pos"], 1)
        self.click("헷갈림 표시")
        self.assertIn(items[1]["id"], w.session["flags"])
        self.click("헷갈림 해제")
        self.assertNotIn(items[1]["id"], w.session["flags"])

    def test_submit_after_timer_save(self):
        from unittest.mock import patch

        from PySide6.QtWidgets import QMessageBox

        w = self.w
        w.mocks()
        self.flush()
        button = next(
            x for x in self.buttons() if x.accessibleName() == "혼합 모의 시작"
        )
        if not button.isEnabled():
            self.skipTest("개인 자료 없음")
        button.click()
        self.flush()
        self.assertEqual(w.session["label"], "혼합 모의")
        self.assertEqual(len(w.session["sheet"]), 40)
        sid = w.session["id"]
        w.act("choose", w.session["sheet"][0]["answer"])
        w.hotkey("F")

        def wait(*args):
            self.assertIn("39문제", args[2])
            self.assertIn("헷갈림 표시   1문제", args[2])
            w.session = self.store.change(sid, "save")
            return QMessageBox.Yes

        with patch.object(QMessageBox, "question", side_effect=wait):
            w.submit()
        self.assertIsNone(self.store.active)
        self.assertEqual(self.store.get(sid)["result"]["scores"], [5, 0])

    def test_personal_study_two_days(self):
        from datetime import datetime

        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QMessageBox

        w = self.w
        if not any(q.get("pdf") for q in w.core):
            self.skipTest("개인 자료 없음")
        stamp = datetime(2026, 12, 30, 15).timestamp()
        self.store.now = lambda: stamp
        self.store.mono = lambda: stamp
        w.resize(1024, 640)
        w.home()
        self.flush()

        def answer(item, right=True):
            index = next(
                i
                for i, oid in enumerate(item["ids"])
                if (oid == item["answer"]) == right
            )
            if item.get("pdf"):
                btn = next(
                    b
                    for b in self.buttons()
                    if b.accessibleName() == f"{index + 1}번 선택"
                )
            else:
                btn = w.area.findChildren(QFrame, "answerRow")[index].findChild(
                    QPushButton
                )
                w.area.ensureWidgetVisible(btn)
            QTest.mouseClick(btn, Qt.LeftButton)
            self.flush()
            self.assertEqual(w.session["answers"][item["id"]], item["ids"][index])

        self.click("교재 펼치기")
        self.click("읽음 표시")
        self.click("확인 문제 풀기")
        for i, item in enumerate(w.session["sheet"]):
            if i:
                self.click("다음")
            answer(item)
        self.click("연습 마치기")
        self.click("CBT 모의시험")
        start = next(
            b for b in self.buttons() if b.accessibleName() == "혼합 모의 시작"
        )
        QTest.mouseClick(start, Qt.LeftButton)
        self.flush()
        sid = w.session["id"]
        sheet = w.session["sheet"]
        self.assertEqual(len(sheet), 40)
        for i, item in enumerate(sheet):
            if i:
                self.click("다음")
            stamp += 32
            answer(item, i != 0)
            if i == 20:
                self.click("헷갈림 표시")
            self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            self.click("시험 제출")
        result = self.store.get(sid)["result"]
        self.assertEqual(result["scores"], [95, 100])
        self.assertTrue(result["passed"])
        self.click("오답노트")
        due = {sheet[0]["id"], sheet[20]["id"]}
        self.assertEqual(set(w.due), due)
        self.click("오답")
        self.click("내 답과 해설")
        self.click("관련 개념")
        self.click("해설로 돌아가기")
        self.click("목록으로")
        self.click("오늘 복습")
        self.click("2문제 복습 시작")
        for i, item in enumerate(w.session["sheet"]):
            if i:
                self.click("다음")
            answer(item)
        self.click("연습 마치기")
        w.home()
        self.assertFalse(w.due)
        stamp += 86400
        w.home()
        self.flush()
        self.assertFalse(w.today_done)
        self.assertEqual(set(w.due), due)
        self.click("집중 복습")
        self.click("2문제 복습 시작")
        self.assertEqual({q["id"] for q in w.session["sheet"]}, due)
        self.assertEqual(self.store.get(sid)["result"], result)

    def test_daily_ui(self):
        from datetime import timedelta

        from PySide6.QtCore import QDate
        from PySide6.QtWidgets import QCheckBox, QComboBox, QDateEdit

        w = self.w
        w.resize(960, 620)
        self.click("학습 계획   ·   0/10문제")
        root = w.area.widget()
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        root.findChild(QCheckBox).click()
        d = w.study_day + timedelta(days=5)
        root.findChild(QDateEdit).setDate(QDate(d.year, d.month, d.day))
        root.findChild(QComboBox).setCurrentIndex(0)
        self.click("계획 저장")
        self.assertEqual(w.days, 5)
        self.assertEqual(w.goal, 5)
        self.click("5문제 풀기")
        sheet = w.session["sheet"]
        self.assertEqual(len(sheet), 5)
        w.act("choose", sheet[0]["answer"])
        w.act("submit")
        self.click("학습 계획")
        self.click("4문제 풀기")
        self.assertNotIn(sheet[0]["group"], [q["group"] for q in w.session["sheet"]])
        for i, q in enumerate(w.session["sheet"]):
            w.act("move", i)
            w.act("choose", q["answer"])
        w.act("submit")
        self.click("학습 계획")
        self.assertIn("오늘 목표 달성", self.labels())
        w.home()
        self.flush()
        self.assertIn("D-5   ·   5/5문제", [b.text() for b in self.buttons()])
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)

    def test_last_review(self):
        from planner import notes, top_notes

        w = self.w
        w.resize(960, 620)
        self.click("시험 직전 요약")
        for i, n in enumerate(notes()):
            if i:
                self.click("다음 ›")
            self.assertIn(n.question, self.labels())
            self.assertFalse(
                next(
                    l
                    for l in w.area.widget().findChildren(QLabel)
                    if l.text() == n.answer
                ).isVisible()
            )
            self.click("정답과 풀이 보기")
            self.assertTrue(
                next(
                    l
                    for l in w.area.widget().findChildren(QLabel)
                    if l.text() == n.answer
                ).isVisible()
            )
            self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        if w.round_count:
            self.click("빈출 10개")
            n = top_notes(w.note_counts)[0]
            self.assertIn(n.question, self.labels())
            next(
                b
                for b in self.buttons()
                if b.text().startswith("관련 ") and "문제 풀기" in b.text()
            ).click()
            self.assertTrue(
                all(
                    q["id"] in {r["id"] for r in w.note_rows[n]}
                    for q in w.session["sheet"]
                )
            )
            first = w.session["sheet"][0]
            w.act("choose", next(a for a in first["ids"] if a != first["answer"]))
            w.act("submit")
            w.cram("오답·헷갈림")
            self.click("관련 1문제 풀기")
            self.assertEqual(w.session["sheet"][0]["id"], first["id"])
            w.act("choose", first["answer"])
            w.act("submit")
            w.cram("오답·헷갈림")
            self.assertIn("연결된 문제가 없습니다.", self.labels())
        w.demo = True
        w.cram()
        self.assertNotIn("빈출 10개", [x.text() for x in self.buttons()])

    def test_exam_recommendations_and_resolution(self):
        from revision import DEEP, DEPTH

        w = self.w
        w.resize(960, 620)
        q = w.bank["U15-COUNTIF"]
        sheet = assemble(
            [
                item
                for item in w.core
                if item["kind"] == "자체 제작" and item["unit"] != "U15"
            ]
        )
        sheet[20] = q
        for _ in range(2):
            sid = self.store.start(sheet, "예시", "모의")
            self.store.change(sid, "move", 20)
            self.store.change(
                sid, "choose", next(v for v in q["ids"] if v != q["answer"])
            )
            last = self.store.change(sid, "submit")
        w.result(last)
        self.flush()
        self.assertIn(DEPTH["U15"][2].title, self.labels())
        self.assertTrue(any("2회 반복 오답" in s for s in self.labels()))
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        self.click("추천 OX 1문제")
        self.assertIn(DEEP["U15", 2].prompt, self.labels())
        self.click("O")
        self.click("결과 보기")
        self.click("심화 예제 보기")
        self.assertIn(DEPTH["U15"][2].title, self.labels())
        w.analysis()
        self.flush()
        self.assertIn(DEPTH["U15"][2].title, self.labels())
        w.quick_practice()
        self.assertIn(q["id"], [item["id"] for item in w.session["sheet"]])
        w.act(
            "move",
            next(
                i for i, item in enumerate(w.session["sheet"]) if item["id"] == q["id"]
            ),
        )
        w.act("choose", q["answer"])
        w.act("submit")
        self.assertFalse(w.recommendations())
        self.assertEqual(len(w.recommendations(sid)), 1)
        w.result(last)
        self.click("미응답 39문제만 풀기")
        self.assertNotIn(q["id"], [item["id"] for item in w.session["sheet"]])

    def test_deep_quiz_shortcuts(self):
        from revision import DEEP

        w = self.w
        w.resize(960, 620)
        w.check_menu()
        self.click("심화 40문제")
        prompts = {q.prompt: q for q in DEEP.values()}
        for i in range(40):
            item = prompts.pop(next(s for s in self.labels() if s in prompts))
            self.click(item.answer)
            self.assertIn(item.note, self.labels())
            self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
            self.click("다음 문제" if i < 39 else "결과 보기")
        self.assertIn("모두 맞혔습니다.", self.labels())
        self.assertFalse(self.store.history(False))

    def test_lookup_and_quick_checks(self):
        from PySide6.QtWidgets import QLineEdit, QListWidget

        from revision import CHECKS

        w = self.w
        w.resize(960, 620)
        w.lessons()
        self.click("교재 검색")
        search = w.area.findChild(QLineEdit)
        results = w.area.findChild(QListWidget)
        search.setText("no_such_concept")
        self.assertEqual(results.count(), 0)
        search.setText("v look up")
        self.assertGreaterEqual(results.count(), 2)
        results.setCurrentRow(1)
        self.flush()
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        self.click("심화 교재 열기")
        self.assertTrue(any("VLOOKUP" in text for text in self.labels()))
        w.lessons()
        self.click("시험 직전 OX")
        self.click("전체 44문제")
        prompts = {q.prompt: q for q in CHECKS}
        self.assertEqual(len(prompts), 44)
        for i in range(44):
            item = prompts[next(t for t in self.labels() if t in prompts)]
            self.assertNotIn(item.note, self.labels())
            self.click(item.answer if i else ("O" if item.answer == "X" else "X"))
            self.assertIn(item.note, self.labels())
            self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
            self.click("결과 보기" if i == 43 else "다음 문제")
        self.click("틀린 1문제 다시 풀기")
        item = prompts[next(t for t in self.labels() if t in prompts)]
        self.click(item.answer)
        self.click("결과 보기")
        self.assertIn("모두 맞혔습니다.", self.labels())
        self.assertFalse(self.store.events(False))
        self.assertFalse(self.store.history(False))

    def test_today_and_post_answer_flag(self):
        w = self.w
        w.resize(960, 620)
        t = 1770000000
        self.store.now = lambda: t
        sheet = [q for q in w.core if q["kind"] == "자체 제작"][:3]
        w.start(sheet, "연습")
        w.act("choose", sheet[0]["answer"])
        self.click("헷갈림 표시")
        self.assertTrue(self.store.events(False)[0]["flag"])
        self.click("미응답 찾기")
        self.assertEqual(w.session["pos"], 1)
        w.hotkey("Ctrl+Right")
        self.assertEqual(w.session["pos"], 2)
        self.click("헷갈림 찾기")
        self.assertEqual(w.session["pos"], 0)
        w.hotkey("F")
        self.assertFalse(self.store.events(False)[0]["flag"])
        w.hotkey("F")
        w.act("submit")
        self.click("3문제 다시 풀기")
        w.act("choose", sheet[0]["answer"])
        w.act("submit")
        self.assertFalse(w.due)
        t += 86400
        w.home()
        self.click("집중 복습")
        self.assertEqual(w.due, [sheet[0]["id"]])
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        self.click("1문제 복습 시작")
        self.assertEqual(w.session["sheet"], sheet[:1])

    def test_review_return_paths(self):
        from PySide6.QtWidgets import QComboBox

        w = self.w
        w.resize(960, 620)
        sheet = assemble([q for q in w.pool if q["kind"] == "자체 제작"])
        sid = self.store.start(sheet, "목록 확인", "모의")
        for i in (0, 2, 4, 6, 8, 10, 12, 14):
            self.store.change(sid, "move", i)
            self.store.change(sid, "mark")
        self.store.change(sid, "submit")
        w.analysis()
        self.flush()

        def position():
            bar = w.area.verticalScrollBar()
            self.assertGreater(bar.maximum(), 0)
            bar.setValue(min(bar.maximum(), 240))
            return bar.value()

        analysis_y = position()
        next(b for b in self.buttons() if "목록 확인" in b.text()).click()
        self.flush()
        w.area.widget().findChild(QComboBox).setCurrentText("헷갈림")
        self.flush()
        result_y = position()
        self.click("해설 보기")
        self.click("관련 개념")
        self.click("해설로 돌아가기")
        self.click("다음 해설")
        self.assertIn(sheet[2]["stem"], self.labels())
        self.click("결과로")
        self.assertEqual(w.area.widget().findChild(QComboBox).currentText(), "헷갈림")
        self.assertEqual(w.area.verticalScrollBar().value(), result_y)
        self.click("학습 분석")
        self.assertEqual(w.area.verticalScrollBar().value(), analysis_y)
        w.notes("미응답", 20)
        self.flush()
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        notes_y = position()
        self.click("내 답과 해설")
        self.click("관련 개념")
        self.click("해설로 돌아가기")
        self.click("다음 해설")
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        self.click("목록으로")
        self.assertEqual(w.area.verticalScrollBar().value(), notes_y)
        self.assertIn("이전 목록", [b.text() for b in self.buttons()])
        self.assertTrue(
            next(b for b in self.buttons() if b.text() == "미응답").isChecked()
        )
        self.click("헷갈림")
        self.click("내 답과 해설")
        self.click("다음 해설")
        self.assertIn(sheet[2]["stem"], self.labels())

    def test_linked_review(self):
        w = self.w
        w.resize(960, 620)
        q = w.bank["U15-COUNTIF"]
        sid = self.store.start([q], "복습 경로")
        self.store.change(sid, "choose", next(k for k in q["ids"] if k != q["answer"]))
        self.store.change(sid, "submit")
        w.notes()
        self.flush()
        self.click("내 답과 해설")
        self.flush()
        bar = w.area.verticalScrollBar()
        bar.setValue(bar.maximum())
        y = bar.value()
        self.assertGreater(y, 0)
        for entry in ("관련 개념", "심화 예제", "OX 확인"):
            self.click(entry)
            if entry == "관련 개념":
                self.flush()
                topic = next(
                    l
                    for l in w.area.findChildren(QLabel)
                    if l.text() == "COUNT·COUNTA·COUNTIF"
                )
                self.assertFalse(topic.visibleRegion().isEmpty())
            if entry == "심화 예제":
                self.click("OX 확인")
            if entry != "관련 개념":
                self.click("O")
                self.click("결과 보기")
            resume = next(b for b in self.buttons() if b.text() == "해설로 돌아가기")
            self.assertTrue(resume.isVisible())
            self.assertEqual(w.width(), 960)
            self.click("해설로 돌아가기")
            self.flush()
            self.assertIn(q["stem"], self.labels())
            self.assertEqual(w.area.verticalScrollBar().value(), y)
        self.assertEqual(len(self.store.events(False)), 1)
        self.click("관련 개념")
        w.home()
        w.lesson("U15")
        self.flush()
        self.assertNotIn("해설로 돌아가기", [b.text() for b in self.buttons()])

    def test_glossary_focus_and_default(self):
        w = self.w
        w.resize(960, 620)
        w.lesson("U01", focus_term="휴지통")
        self.flush()
        self.flush()
        self.assertTrue(
            any(
                l.text() == "휴지통" and not l.visibleRegion().isEmpty()
                for l in w.area.findChildren(QLabel)
            )
        )
        w.lesson("U01", focus_term="없는 용어")
        self.flush()
        self.assertEqual(w.area.verticalScrollBar().value(), 0)
        self.assertNotIn("해설로 돌아가기", [b.text() for b in self.buttons()])

    def test_linked_pdf_review(self):
        w = self.w
        q = w.bank.get("2026 상시 03-37")
        if not q:
            self.skipTest("개인 자료 없음")
        w.resize(960, 620)
        sid = self.store.start([q], "원본 위치")
        record = self.store.change(sid, "submit")
        w.detail(record, 0)
        self.flush()
        view = w.source_view
        view.plus.click()
        self.flush()
        self.flush()
        for bar in (*view.bars(), w.area.verticalScrollBar()):
            bar.setValue(bar.maximum() // 2)
        before = [bar.value() for bar in (*view.bars(), w.area.verticalScrollBar())]
        self.assertTrue(all(before), before)
        self.click("심화 예제")
        self.click("해설로 돌아가기")
        self.flush()
        self.flush()
        self.assertEqual(w.source_view.zoom, 125)
        self.assertEqual(
            [b.value() for b in (*w.source_view.bars(), w.area.verticalScrollBar())],
            before,
        )
        self.click("원본 접기")
        self.click("관련 개념")
        self.click("해설로 돌아가기")
        self.assertTrue(w.source_view.source.isHidden())

    def test_search_position_and_unanswered(self):
        from PySide6.QtWidgets import QComboBox, QLineEdit, QListWidget

        w = self.w
        w.resize(960, 620)
        w.bankpage()
        self.flush()

        def field(value):
            return next(
                f for f in w.area.findChildren(QComboBox) if f.findText(value) >= 0
            )

        def items():
            return w.area.findChild(QListWidget)

        field("자체 제작").setCurrentText("자체 제작")
        field("20").setCurrentText("20")
        w.area.findChild(QLineEdit).setText("매출")
        self.flush()
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        self.assertIn(
            f"검색 결과에서 {items().count()}문제 풀기",
            [b.text() for b in self.buttons()],
        )
        items().setCurrentRow(6)
        self.flush()
        selected = items().currentItem().text()
        y = items().verticalScrollBar().value()
        self.assertGreater(y, 0)
        self.click("이 문제 풀기")
        w.hotkey("1")
        w.act("submit")
        self.flush()
        self.click("해설 보기")
        self.click("결과로")
        self.click("검색 결과로")
        self.assertEqual(w.area.findChild(QLineEdit).text(), "매출")
        self.assertEqual(field("자체 제작").currentText(), "자체 제작")
        self.assertEqual(field("20").currentText(), "20")
        self.assertEqual(items().currentItem().text(), selected)
        self.assertEqual(items().verticalScrollBar().value(), y)
        items().setCurrentRow(6)
        self.click("이 문제 풀기")
        w.hotkey("2")
        w.act("submit")
        self.click("해설 보기")
        self.click("다시 풀기")
        w.hotkey("3")
        w.act("submit")
        self.click("검색 결과로")
        self.assertEqual(items().currentItem().text(), selected)
        field("미풀이").setCurrentText("미풀이")
        items().setCurrentRow(1)
        following = items().item(2).text()
        items().itemActivated.emit(items().currentItem())
        w.hotkey("2")
        w.act("submit")
        self.click("검색 결과로")
        self.assertEqual(items().currentItem().text(), following)
        w.area.findChild(QLineEdit).setText(following)
        self.assertEqual(items().count(), 1)
        self.click("검색 결과에서 1문제 풀기")
        w.hotkey("1")
        w.act("submit")
        self.click("검색 결과로")
        self.assertEqual(items().count(), 0)
        self.assertIn("이 조건에 맞는 문제를 모두 풀었습니다.", self.labels())

    def test_paper_return(self):
        from PySide6.QtWidgets import QComboBox

        w = self.w
        w.resize(960, 620)
        w.papers("2024")
        self.flush()
        for title in ("한 문제씩 채점", "40분 시험 후 채점"):
            buttons = [b for b in self.buttons() if b.text() == title]
            if not any(q.get("round", "").startswith("2024") for q in w.pool):
                self.skipTest("2024 개인 기출 자료 없음")
            self.assertTrue(buttons)
            buttons[-1].click()
            name = w.session["label"]
            self.assertEqual(w.session["deadline"] is None, title == "한 문제씩 채점")
            w.hotkey("1")
            w.act("submit")
            self.flush()
            self.click("회차 목록으로")
            self.assertEqual(w.area.findChild(QComboBox).currentText(), "2024")
            self.assertTrue(
                any(name in t and "방금 푼 회차" in t for t in self.labels())
            )
            self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)

    def test_search_review_and_result_filter(self):
        from PySide6.QtWidgets import QComboBox, QLineEdit, QListWidget

        from design import ScorePlot

        w = self.w
        w.resize(960, 620)
        w.bankpage()
        self.flush()
        root = w.area.widget()
        query = root.findChild(QLineEdit)
        listing = root.findChild(QListWidget)
        query.setText("no_match_015_xyz")
        self.assertEqual(listing.count(), 0)
        self.assertFalse(
            next(
                x for x in self.buttons() if x.text() == "검색 결과에서 풀기"
            ).isEnabled()
        )
        query.setText("스 팸")
        self.assertGreater(listing.count(), 0)
        listing.setCurrentRow(0)
        self.click("이 문제 풀기")
        q = w.session["sheet"][0]
        w.act("mark")
        w.act("choose", next(x for x in q["ids"] if x != q["answer"]))
        w.act("submit")
        self.click("오답노트")
        self.click("헷갈림")
        self.assertIn("내 답과 해설", [x.text() for x in self.buttons()])
        self.click("내 답과 해설")
        self.assertIn(q["feedback"][0], self.labels())
        sheet = assemble([q for q in w.pool if q["kind"] == "자체 제작"])
        sid = self.store.start(sheet, "기초 모의", "모의")
        self.store.change(sid, "mark")
        self.store.change(sid, "choose", sheet[0]["answer"])
        w.result(self.store.change(sid, "submit"))
        self.flush()
        select = w.area.widget().findChild(QComboBox)
        for title, n in [("헷갈림", 1), ("오답·미응답", 39), ("전체 문항", 40)]:
            select.setCurrentText(title)
            self.flush()
            self.assertEqual(
                sum(x.isVisible() and x.text() == "해설 보기" for x in self.buttons()),
                n,
            )
        w.analysis()
        self.flush()
        self.assertIn("2.5점", w.area.widget().findChild(ScorePlot).accessibleName())
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)

    def test_quick_practice(self):
        from engine import core_question

        self.click("핵심 10문제 풀기")
        w = self.w
        sheet = w.session["sheet"]
        self.assertEqual(len({q["group"] for q in sheet}), 10)
        self.assertEqual(sum(q["subject"] == "computer" for q in sheet), 5)
        self.assertTrue(all(core_question(q) for q in sheet))
        w.act("choose", next(k for k in sheet[0]["ids"] if k != sheet[0]["answer"]))
        w.act("submit")
        w.home()
        self.click("핵심 10문제 풀기")
        self.assertIn(sheet[0]["group"], [q["group"] for q in w.session["sheet"]])

    def test_pass_gap_and_drill(self):
        from engine import pass_gap

        for a in range(21):
            for b in range(21):
                x, y, z = pass_gap([5 * a, 5 * b])
                self.assertGreaterEqual(min(a + x, b + y), 8)
                self.assertEqual(x + y + z, max(24 - a - b, 8 - a, 8 - b, 0))
        w = self.w
        sheet = assemble([q for q in w.pool if q["kind"] == "자체 제작"])
        sid = self.store.start(sheet, "연습용 시험", "모의")
        for n in [*range(13), *range(20, 27)]:
            self.store.change(sid, "move", n)
            self.store.change(sid, "choose", sheet[n]["answer"])
        w.result(self.store.change(sid, "submit"))
        self.flush()
        self.assertIn(
            "합격까지 4문제   ·   스프레드시트 일반 1문제 + 과목 상관없이 3문제",
            self.labels(),
        )
        self.click("핵심 10문제 풀기   ·   컴퓨터 3 · 스프레드시트 7")
        self.assertEqual(
            sum(q["subject"] == "spreadsheet" for q in w.session["sheet"]), 7
        )

    def test_archive(self):
        from PySide6.QtWidgets import QComboBox, QListWidget

        w = self.w
        if not w.archive:
            self.skipTest("개인 자료 없음")
        self.assertFalse(any(archived(q) for q in w.pool))
        self.assertTrue(all(q.get("feedback") for q in w.pool))
        self.assertTrue(
            all(
                x not in w.archive_ids for keys in w.lesson_links.values() for x in keys
            )
        )
        w.bankpage()
        self.flush()
        self.assertEqual(w.area.widget().findChild(QListWidget).count(), len(w.core))
        scope = next(
            x
            for x in w.area.widget().findChildren(QComboBox)
            if x.currentText() == "핵심 연습"
        )
        scope.setCurrentText("2027 기준 전체")
        self.assertEqual(w.area.widget().findChild(QListWidget).count(), len(w.pool))
        self.click("구기출 보관함")
        self.assertEqual(w.area.widget().findChild(QListWidget).count(), len(w.archive))
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        self.click("회차별 보기")
        years = w.area.widget().findChild(QComboBox)
        self.assertLess(int(years.currentText()), 2017)
        years.setCurrentIndex(years.count() - 1)
        self.flush()
        self.assertNotIn("40분 시험 후 채점", [x.text() for x in self.buttons()])
        self.click("기본 학습으로")
        self.assertGreaterEqual(
            int(w.area.widget().findChild(QComboBox).currentText()), 2017
        )
        old = w.archive[0]
        sid = self.store.start([old], "과거 기록")
        self.store.change(sid, "mark")
        self.store.change(
            sid, "choose", next(x for x in old["ids"] if x != old["answer"])
        )
        self.store.change(sid, "submit")
        w.home()
        self.flush()
        self.assertTrue(w.archive_latest[old["id"]]["flag"])
        self.assertFalse(w.latest or w.seen or w.review or w.hist or w.events)
        self.assertEqual([x["id"] for x in w.archive_hist], [sid])
        w.archive_history()
        self.flush()
        next(x for x in self.buttons() if "과거 기록" in x.text()).click()
        self.flush()
        self.assertIn("구기출 보관함", [x.text() for x in self.buttons()])
        w.toggle()
        self.assertFalse(w.archive_hist)
        self.assertTrue(all(q["kind"] == "데모" for q in w.pool))

    def test_archive_exam_and_mixed_history(self):
        w = self.w
        if not w.archive:
            self.skipTest("개인 자료 없음")
        old = w.archive[0]
        recent = w.pool[0]
        sheet = [q for q in w.archive if q["round"] == old["round"]]
        self.assertEqual(len(sheet), 40)
        sid = self.store.start(sheet, "구기출", "회차")
        self.store.change(sid, "submit")
        mixed = self.store.start([recent, old], "혼합")
        self.store.change(mixed, "choose", recent["answer"])
        self.store.change(mixed, "submit")
        main = self.store.start(
            assemble([q for q in w.pool if q["kind"] == "자체 제작"]), "현재", "모의"
        )
        self.store.change(main, "submit")
        w.refresh()
        self.assertEqual([x["id"] for x in w.exams], [main])
        self.assertEqual([x["id"] for x in w.archive_hist], [mixed, sid])
        self.assertIn(recent["id"], w.latest)
        self.assertTrue(w.archive_ids.isdisjoint(w.latest))
        self.assertEqual(self.store.get(sid)["result"]["missing"], 40)
        self.assertFalse(any(archived(q) for q in assemble(w.archive + w.pool)))

    def test_expected(self):
        from depth import unit

        w = self.w
        expected = [q for q in w.pool if q["kind"] == "예상"]
        self.assertEqual(len(expected), 14)
        self.assertEqual(
            {q["syllabus_ref"] for q in expected},
            {20, 21, 50, 51, 52, 53, 54, 55, 58, 72, 73, 113, 120, 121},
        )
        keys = {
            20: "시간 및 언어",
            21: "게임의 캡처",
            50: "지난달 상담",
            51: "지도학습",
            52: "해지 처리 후",
            53: "다음 달의 매출액",
            54: "원문에서",
            55: "조사 조건",
            58: "집단별 오판",
            72: "PDF",
            73: "원본을 수정",
            113: "페이지 레이아웃",
            120: "B3:F12를 선택",
            121: "선택한 프린터",
        }
        for q in expected:
            self.assertTrue(
                q["options"][q["ids"].index(q["answer"])].startswith(
                    keys[q["syllabus_ref"]]
                )
            )
            self.assertEqual(unit(q["syllabus_ref"]), q["unit"])
            self.assertFalse(q.get("round"))
        w.lesson("U06")
        self.flush()
        self.click("2027 예상 문제 풀기   ·   5문항")
        q = w.session["sheet"][0]
        self.assertEqual(q["kind"], "예상")
        self.assertTrue(
            any(
                "2027 예상 문제" in x.text()
                for x in w.area.widget().findChildren(QLabel)
            )
        )
        w.act("choose", q["answer"])
        w.act("submit")
        w.refresh()
        self.assertTrue(w.latest[q["id"]]["ok"])
        self.assertFalse(w.archive_hist)

    def flush(self):
        for _ in range(3):
            self.app.processEvents()

    def buttons(self):
        return self.w.centralWidget().findChildren(QPushButton)

    def click(self, title):
        next(x for x in self.buttons() if x.text() == title).click()
        self.flush()

    def labels(self):
        return [l.text() for l in self.w.area.widget().findChildren(QLabel)]

    def test_resize(self):
        for width, height in [(960, 620), (1240, 800), (1570, 925), (960, 620)]:
            self.w.resize(width, height)
            self.flush()
            self.assertEqual(self.w.size().width(), width)
            self.assertEqual(self.w.area.horizontalScrollBar().maximum(), 0)
            self.assertEqual(self.w.area.verticalScrollBar().maximum(), 0)
            self.assertIn("미응시", self.labels())
            self.assertEqual(
                [x.value() for x in self.w.area.findChildren(QProgressBar)], [0, 0]
            )
            self.assertEqual(QFontInfo(self.buttons()[0].font()).family(), "SUITE")
            for sid in SUB:
                n = sum(q["subject"] == sid for q in self.w.core)
                self.assertIn(f"{n:,}문항", self.labels())
            body = self.w.sizing.home[1].parentWidget()
            self.assertLessEqual(body.width(), 1110)
            self.assertLessEqual(
                abs(body.x() * 2 + body.width() - body.parentWidget().width()), 2
            )
            side = self.w.centralWidget().findChild(QFrame, "side")
            for label in side.findChildren(QLabel):
                if label.text():
                    self.assertGreaterEqual(
                        label.width() + 1,
                        label.fontMetrics().horizontalAdvance(label.text()),
                        label.text(),
                    )
        self.assertFalse(self.store.events(False))

    def test_navigation(self):
        self.w.resize(960, 620)
        for name, _ in MENU[1:] + MENU[:1]:
            self.click(name)
            self.assertEqual(
                [x.text() for x in self.buttons() if x.objectName() == "current"],
                [name],
            )
            self.assertTrue(
                all(
                    not x.icon().isNull()
                    for x in self.buttons()
                    if x.objectName() in ("nav", "current")
                )
            )
        self.click("교재 펼치기")
        self.assertIn("읽음 표시", [x.text() for x in self.buttons()])
        self.click("학습 홈")
        self.click("단원 OX")
        self.assertTrue(any("파일" in s for s in self.labels()))
        self.click("개념 교재")
        self.click("교재 실습")
        self.assertIn("과제 확인", [x.text() for x in self.buttons()])
        self.click("학습 홈")
        self.click("모의시험")
        self.assertIn(
            "CBT 모의시험",
            [x.text() for x in self.buttons() if x.objectName() == "current"],
        )
        self.click("학습 홈")
        for sid, name in SUB.items():
            next(
                x for x in self.buttons() if x.accessibleName() == name + " 단원 목록"
            ).click()
            self.flush()
            self.assertEqual(
                sum(x.text() == "학습하기" for x in self.buttons()),
                sum(u["subject_id"] == sid for u in UNITS.values()),
            )
            self.click("학습 홈")

    def test_history(self):
        self.store.db.execute("insert into reading values ('U01',1)")
        pool = [q for q in self.w.pool if q["kind"] == "자체 제작"]
        self.w.start(assemble(pool), "테스트", "모의")
        self.assertIsNone(self.w.centralWidget().findChild(QFrame, "side"))
        self.w.act("submit")
        self.w.home()
        self.flush()
        self.assertIn("02. " + UNITS["U02"]["title"], self.labels())
        self.assertIn("집중 복습", [x.text() for x in self.buttons()])
        self.assertNotIn("미응시", self.labels())
        self.assertEqual(
            [x.value() for x in self.w.area.findChildren(QProgressBar)], [1, 0]
        )
        for demo in (True, False):
            mode = next(x for x in self.buttons() if x.objectName() == "mode")
            mode.menu().actions()[int(demo)].trigger()
            self.flush()
            self.assertEqual(self.w.demo, demo)
            self.assertEqual("미응시" in self.labels(), demo)
            self.assertEqual(
                "집중 복습" in [x.text() for x in self.buttons()], not demo
            )
        for width, height in [(960, 620), (1240, 800)]:
            self.w.resize(width, height)
            self.flush()
            self.assertEqual(self.w.area.horizontalScrollBar().maximum(), 0)
            self.assertEqual(self.w.area.verticalScrollBar().maximum(), 0)
        self.click("결과 보기")
        self.assertIn("문항별 해설", self.labels())
        self.click("학습 홈")
        self.click("집중 복습")
        self.assertIn(
            "오답노트",
            [x.text() for x in self.buttons() if x.objectName() == "current"],
        )
        self.assertEqual(len(self.store.history(False)), 1)
        self.assertEqual(self.store.history(True), [])
