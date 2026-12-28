import tempfile
import unittest
from pathlib import Path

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
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / "study.db")
        self.addCleanup(self.store.db.close)
        self.w = Window(self.store)
        self.w.setAttribute(Qt.WA_DontShowOnScreen)
        self.w.show()
        self.addCleanup(self.w.close)
        self.flush()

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
        self.assertEqual(w.area.widget().findChild(QListWidget).count(), len(w.pool))
        self.click("구기출 보관함")
        self.assertEqual(w.area.widget().findChild(QListWidget).count(), len(w.archive))
        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
        self.click("회차별 보기")
        years = w.area.widget().findChild(QComboBox)
        self.assertLess(int(years.currentText()), 2017)
        years.setCurrentIndex(years.count() - 1)
        self.flush()
        self.assertNotIn("40분 시험", [x.text() for x in self.buttons()])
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
                n = sum(q["subject"] == sid for q in self.w.pool)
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
