import json
import tempfile
import unittest
from itertools import product
from pathlib import Path

from PySide6.QtGui import QFontInfo

from app import P, QApplication, QLabel, Qt, Store, Window
from lab_view import Lab
from labs import (
    FORMATS,
    GAPS,
    LABS,
    OVERLAPS,
    RULES,
    VALUES,
    evaluate,
    formatted,
    masks,
    series_layout,
)


class Labs(unittest.TestCase):
    def test_exercises(self):
        for k, (_, _, _, _, choices, start) in LABS.items():
            self.assertFalse(evaluate(k, *start)[-1])
            self.assertTrue(
                any(
                    evaluate(k, *x)[-1]
                    for x in product(*(range(len(c)) for c in choices))
                )
            )
        self.assertEqual(formatted(7.5, 4), "000008")
        self.assertEqual(formatted(12, 1), "12.")
        self.assertEqual(formatted(0, 5), " " * 7)
        self.assertEqual(masks([(84, 86), (85, 86)], 0), ["111", "000"])
        self.assertEqual(masks([(84, 86), (85, 86)], 3), ["111", "011"])
        self.assertEqual(series_layout(150, 100, 2)[1], 0)
        self.assertGreater(series_layout(0, 0, 2)[0], series_layout(500, 0, 2)[0])

    @unittest.skipUnless((P / "visual_results.json").exists(), "local Excel report")
    def test_excel(self):
        run = json.loads((P / "visual_results.json").read_text("utf-8-sig"))
        fixture = json.loads((P / "visual_inputs.json").read_text("utf-8-sig"))
        expected = {
            (v, f): formatted(v, i) for i, f in enumerate(FORMATS) for v in VALUES
        }
        for r in run["formats"]:
            key = r["value"], r["code"]
            if key in expected:
                self.assertEqual(expected.pop(key), r["text"])
        self.assertFalse(expected)
        for i, r in enumerate(run["highlights"]):
            scores = fixture["tables"][i // 6]
            self.assertEqual(r["rule"], RULES[i % 6])
            self.assertEqual(
                masks(list(zip(scores["b"], scores["c"])), i % 6), r["rows"]
            )
        self.assertEqual(len(run["highlights"]), 6 * len(fixture["tables"]))
        self.assertEqual(
            {
                (c["plot"], c["gap"], c["overlap"], c["series"], c["points"])
                for c in run["chart"]
            },
            {
                (p, g, o, n, m)
                for p, n, m in [(1, 5, 2), (2, 2, 5)]
                for g in GAPS
                for o in OVERLAPS
            },
        )

    def test_desktop(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "lab.db")
            w = Window(store)
            w.setAttribute(Qt.WA_DontShowOnScreen)
            w.resize(960, 620)
            w.show()
            try:
                app.processEvents()
                self.assertEqual(
                    QFontInfo(w.findChild(QLabel).font()).family(), "SUITE"
                )
                hints = set()
                for k, solution in zip(
                    LABS,
                    [(15, 6), (2,), (3, 5), (1, 0), (1, 0), (1, 2), (0,), (2, 1)],
                    strict=True,
                ):
                    w.experiment(k)
                    app.processEvents()
                    panel = w.area.widget().findChild(Lab)
                    panel.check.click()
                    app.processEvents()
                    self.assertTrue(panel.message.text())
                    self.assertNotIn(panel.message.text(), hints)
                    hints.add(panel.message.text())
                    self.assertEqual(w.area.horizontalScrollBar().maximum(), 0, k)
                    if k == "bits":
                        panel.cells[1, 0].click()
                        self.assertEqual(panel.choices[0].currentIndex(), 0)
                    for menu, i in zip(panel.choices, solution, strict=True):
                        menu.setCurrentIndex(i)
                    panel.check.click()
                    app.processEvents()
                    self.assertEqual("정답입니다.", panel.message.text(), k)
                    self.assertEqual(w.area.horizontalScrollBar().maximum(), 0, k)
                    panel.reset()
                    self.assertFalse(panel.ok)
                    self.assertFalse(panel.message.text())
                self.assertFalse(store.events(False))
            finally:
                w.close()
                store.db.close()
