import tempfile
import unittest
from pathlib import Path

from app import UNITS, QApplication, QLabel, QPushButton, Qt, Store, Window
from workshop import LESSONS, Diagram


class WorkshopTest(unittest.TestCase):
    def test_chapters(self):
        self.assertEqual(set(UNITS), set(LESSONS))
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "reader.db")
            w = Window(store)
            w.setAttribute(Qt.WA_DontShowOnScreen)
            w.resize(960, 620)
            w.show()
            try:
                for u, lesson in LESSONS.items():
                    w.lesson(u)
                    app.processEvents()
                    root = w.area.widget()
                    d = root.findChild(Diagram)

                    def press(title, root=root):
                        next(
                            btn
                            for btn in root.findChildren(QPushButton)
                            if btn.text() == title
                        ).click()
                        app.processEvents()

                    def shown(value, root=root):
                        return any(
                            value in x.text() and x.isVisible()
                            for x in root.findChildren(QLabel)
                        )

                    self.assertGreaterEqual(len(lesson.points), 2)
                    for topic, description in lesson.points:
                        self.assertTrue(shown(topic) and shown(description))
                    self.assertFalse(any(shown(t) for t in lesson.reasons))
                    self.assertFalse(shown(lesson.steps[0]))
                    press("풀이 보기")
                    self.assertTrue(all(shown(part) for part in lesson.steps))
                    press("풀이 접기")
                    self.assertFalse(shown(lesson.steps[1]))
                    pictures = []
                    for i, (title, desc) in enumerate(lesson.scenes):
                        press(title)
                        self.assertEqual(d.scene, i)
                        self.assertTrue(shown(desc))
                        pictures.append(d.grab().toImage())
                        self.assertEqual(d.small, [], u)
                        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0, u)
                    self.assertNotEqual(*pictures, u)
                    for j in range(4):
                        press(str(j + 1))
                        self.assertTrue(
                            all(shown(reason) for reason in lesson.reasons), (u, j)
                        )
                        self.assertTrue(
                            shown(
                                f"정답은 {j + 1}번입니다."
                                if j == lesson.answer
                                else f"내 답 {j + 1}번    ·    정답 {lesson.answer + 1}번"
                            )
                        )
                        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0, u)
                    for k in w.lesson_links.get(u, []):
                        self.assertEqual(w.bank[k]["unit"], u)
                        self.assertFalse(w.bank[k].get("disputed"))
                        self.assertTrue(shown(w.bank[k]["round"]))
                    next(
                        btn
                        for btn in root.findChildren(QPushButton)
                        if "펼치기" in btn.text()
                    ).click()
                    app.processEvents()
                    self.assertEqual(w.area.horizontalScrollBar().maximum(), 0, u)
                    press("읽음 표시")
                    self.assertIn(u, w.read)
                self.assertEqual(store.events(False), [])
                self.assertEqual(
                    store.db.execute("select count(*) from reading").fetchone()[0], 22
                )
                if w.lesson_links:
                    w.lesson("U15")
                    app.processEvents()
                    press("문제 풀기", w.area.widget())
                    self.assertIn(w.session["sheet"][0]["id"], w.lesson_links["U15"])
                    w.act("choose", w.session["sheet"][0]["answer"])
                    w.act("submit")
                    self.assertEqual(len(store.events(False)), 1)
                    w.demo = True
                    w.lesson("U15")
                    self.assertFalse(
                        any(
                            x.text() == "문제 풀기"
                            for x in w.area.widget().findChildren(QPushButton)
                        )
                    )
            finally:
                w.close()
                store.db.close()
