import tempfile
import unittest
from pathlib import Path

from app import QApplication, QLabel, Qt, Store, Window
from engine import P
from tools.formula_cases import check, table


class ExcelRegression(unittest.TestCase):
    def test_cell_types(self):
        self.assertEqual(table("AB", 1, [[0, None]]), {"A1": 0})
        case = {"id": "test", "expected": 1}
        result = {"id": "test", "value": 1.0, "display": "1", "error": ""}

        def compare(**changes):
            return check([case], {"results": [{**result, **changes}]})

        self.assertFalse(compare())
        self.assertTrue(compare(value=True))
        self.assertTrue(compare(value="1"))
        self.assertTrue(compare(error="invalid"))
        self.assertTrue(compare(id="old"))
        case["expected"] = "#N/A"
        self.assertFalse(compare(display="#N/A"))
        self.assertTrue(compare(display="#REF!"))

    @unittest.skipUnless((P / "excel_evidence.json").exists(), "local Excel evidence")
    def test_revealed_only(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "qa.db")
            w = Window(store)
            w.setAttribute(Qt.WA_DontShowOnScreen)
            w.resize(960, 620)
            w.show()
            try:
                for k in ["2015-06-27 정기 2회-31", "2024 상시 01-29"]:
                    q = w.bank[k]
                    for reveal in [False, True]:
                        panel = w.page("검산", 5)
                        w.display(panel, q, None, reveal, False)
                        app.processEvents()
                        body = " ".join(
                            l.text() for l in w.area.widget().findChildren(QLabel)
                        )
                        self.assertEqual("계산 사례" in body, reveal)
                        self.assertEqual(q["feedback"][0] in body, reveal)
                        self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
                self.assertEqual(store.events(False), [])
            finally:
                w.close()
                store.db.close()
