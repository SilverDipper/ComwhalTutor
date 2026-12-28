import tempfile
import unittest
from pathlib import Path

from app import (
    QApplication,
    QComboBox,
    QLabel,
    QLineEdit,
    QPushButton,
    Qt,
    Store,
    Window,
)
from depth import BASE, DEPTH, unit


class Textbook(unittest.TestCase):
    def test_index(self):
        self.assertEqual(
            {k: len(v) for k, v in DEPTH.items()},
            {"U03": 6, "U04": 8, "U15": 17, "U17": 9},
        )
        self.assertEqual(
            {
                n
                for group in DEPTH.values()
                for sec in group
                for n in sec.refs
                if unit(n) == "U17"
            },
            set(range(102, 108)),
        )
        self.assertEqual(
            len((BASE / "coverage.txt").read_text("utf-8-sig").splitlines()), 124
        )
        self.assertEqual(len({s.title for group in DEPTH.values() for s in group}), 40)

    def test_depth(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "depth.db")
            w = Window(store)
            w.setAttribute(Qt.WA_DontShowOnScreen)
            w.resize(960, 620)
            w.show()

            def press(title):
                next(
                    btn
                    for btn in w.area.widget().findChildren(QPushButton)
                    if btn.text() == title
                ).click()
                app.processEvents()

            def visible():
                return [
                    l.text()
                    for l in w.area.widget().findChildren(QLabel)
                    if l.isVisible()
                ]

            try:
                for u, group in DEPTH.items():
                    w.depth_index(u)
                    app.processEvents()
                    self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
                    entry = w.area.widget().findChild(QLineEdit)
                    entry.setText("no_matches_999")
                    self.assertIn("이 분야에서 일치하는 내용이 없습니다.", visible())
                    entry.setText("")
                    press("01     " + group[0].title)
                    for i, sec in enumerate(group):
                        if i:
                            press("다음 ›")
                        self.assertIn(sec.title, visible())
                        self.assertNotIn(sec.solution, visible())
                        press("풀이와 오답 분석 보기")
                        app.processEvents()
                        self.assertIn(sec.solution, visible())
                        self.assertIn(sec.trap, visible())
                        self.assertEqual(
                            w.area.horizontalScrollBar().maximum(), 0, sec.title
                        )
                        self.assertEqual(
                            w.area.widget().findChild(QComboBox).currentIndex(), i
                        )
                        if sec.title in w.depth_links:
                            self.assertNotIn(w.depth_links[sec.title], w.archive_ids)
                            self.assertIn(
                                w.bank[w.depth_links[sec.title]]["round"],
                                " ".join(visible()),
                            )
                        else:
                            self.assertNotIn(
                                "기출 풀기",
                                [
                                    x.text()
                                    for x in w.area.widget().findChildren(QPushButton)
                                ],
                            )
                        self.assertNotIn(sec.reasoning, visible())
                        press("변형 풀이 보기")
                        self.assertIn(sec.reasoning, visible())
                        press("변형 풀이 접기")
                        press("풀이 접기")
                        self.assertNotIn(sec.trap, visible())
                self.assertEqual(store.events(False), [])
                if w.depth_links:
                    u, i, sec = next(
                        (u, i, sec)
                        for u, group in DEPTH.items()
                        for i, sec in enumerate(group)
                        if sec.title in w.depth_links
                    )
                    w.study_depth(u, i)
                    press("기출 풀기")
                    self.assertEqual(
                        w.session["sheet"][0]["id"], w.depth_links[sec.title]
                    )
                    w.act("choose", w.session["sheet"][0]["answer"])
                    w.act("submit")
                    self.assertEqual(len(store.events(False)), 1)
                    w.demo = True
                    w.study_depth("U15")
                    self.assertNotIn(
                        "기출 풀기",
                        [x.text() for x in w.area.widget().findChildren(QPushButton)],
                    )
            finally:
                w.close()
                store.db.close()
