import tempfile
import unittest
from pathlib import Path

from app import QApplication, QComboBox, QLabel, QListWidget, Qt, Store, Window
from engine import archived, assemble, content, current_note, grade, validate
from tools.review import annotate, classify, signature


class Review(unittest.TestCase):
    def test_options_are_bound_to_source(self):
        q = {
            "id": "one",
            "number": 1,
            "stem": "질문",
            "options": list("ABCD"),
            "answer": "2",
            "kind": "정기 기출",
            "round": "R",
            "group": "test",
        }
        note = {
            "signature": signature(q),
            "unit": "U04",
            "detail": "주소",
            "feedback": list("abcd"),
            "disputed": True,
        }
        old = q.copy()
        annotate([q], {"one": note})
        self.assertEqual(current_note(old, {"one": q})["feedback"], list("abcd"))
        self.assertNotIn("feedback", old)
        for change in [
            {"answer": "3"},
            {"options": list("ABDC")},
            {"pics": [["new.gif"]]},
        ]:
            changed = {**old, **change}
            with self.assertRaises(ValueError):
                annotate([changed], {"one": note})
            self.assertNotIn("feedback", current_note(changed, {"one": q}))

    def test_pictures(self):
        q = {
            "id": "one",
            "unit": "U04",
            "stem": "질문",
            "options": [""] * 4,
            "answer": "2",
            "kind": "정기 기출",
            "round": "R",
            "group": "test",
            "feedback": list("abcd"),
            "pics": [[], ["a"], ["b"], ["c"], ["d"]],
        }
        validate([q])
        q["pics"][4] = []
        with self.assertRaises(ValueError):
            validate([q])

    def test_rules(self):
        for n, stem, topic in [
            (1, "멀티미디어의 특징", "디지털기술용어"),
            (1, "유니코드", "문자코드"),
            (21, "고급 필터 조건", "고급필터"),
            (21, "창 나누기를 위한 셀 포인터", "창나누기"),
        ]:
            self.assertEqual(
                classify({"number": n, "stem": stem, "options": []})[1], topic
            )

    def test_scope(self):
        for word, u in [
            ("부분합", "U17"),
            ("데이터 통합", "U17"),
            ("텍스트 나누기", "U16"),
            ("메모", "U12"),
            ("이름 정의", "U12"),
        ]:
            self.assertEqual(
                classify({"number": 21, "stem": word, "options": []})[0], u
            )

    def test_score_and_diagnosis(self):
        s = assemble(
            [q for q in validate(content()).values() if q["kind"] == "자체 제작"]
        )
        s[0]["disputed"] = True
        result = grade(s, {x["id"]: x["answer"] for x in s}, [s[0]["id"]])
        self.assertEqual(result["average"], 100)
        self.assertEqual(sum(x["answered"] for x in result["analysis"]), 39)

    def test_private_ui(self):
        reviewed = [q for q in content() if q.get("compat") == "정답 주의"]
        if not reviewed:
            self.skipTest("개인 해설 없음")
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "test.db")
            w = Window(store)
            w.setAttribute(Qt.WA_DontShowOnScreen)
            w.show()
            try:
                for archive in (True, False):
                    w.bankpage(archive=archive)
                    app.processEvents()
                    body = w.area.widget()
                    next(
                        x
                        for x in body.findChildren(QComboBox)
                        if x.findText("정답 주의") >= 0
                    ).setCurrentText("정답 주의")
                    self.assertEqual(
                        body.findChild(QListWidget).count(),
                        sum(archived(q) == archive for q in reviewed),
                    )
                    self.assertEqual(w.area.horizontalScrollBar().maximum(), 0)
                reviewed = [q for q in reviewed if not archived(q)]
                for item in [
                    next(x for x in reviewed if x.get("pdf")),
                    next(x for x in reviewed if not x.get("pdf")),
                ]:
                    q = w.bank[item["id"]]
                    w.start([q], "검수")

                    def texts():
                        app.processEvents()
                        return " ".join(
                            l.text() for l in w.area.widget().findChildren(QLabel)
                        )

                    self.assertNotIn(q["feedback"][0], texts())
                    w.act("choose", q["answer"])
                    self.assertTrue(all(t in texts() for t in q["feedback"]))
                    w.act("submit")
                    w.refresh()
                    self.assertFalse(w.events)
                    self.assertIn(q["id"], w.latest)
                    self.assertNotIn(q["id"], w.review)
                self.assertEqual(len(store.events(False)), 2)
            finally:
                w.close()
                store.db.close()
