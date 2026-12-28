import unittest

from engine import BOOK, TERM_NOTES, content, current_note, validate
from tools.apply_feedback import merge
from tools.review import signature


class FeedbackTest(unittest.TestCase):
    def test_compare_reordered_notes(self):
        from tools.feedback_audit import compare_groups

        q = {
            "group": "a",
            "round": "기출",
            "id": "a",
            "options": list("abcd"),
            "ids": list("1234"),
            "answer": "2",
            "feedback": list("ABCD"),
        }
        r = dict(q, id="b", options=list("dcba"), answer="3", feedback=list("DCBA"))
        bank = {"a": q, "b": r, "demo": dict(q, round=None, answer="1")}
        counts, flags = compare_groups(bank)
        self.assertEqual(counts["reordered"], 1)
        self.assertEqual(flags, [])
        r["answer"] = "2"
        r["feedback"] = q["feedback"]
        self.assertEqual(
            compare_groups(bank)[1][0]["issues"], ["answer", "moved", "wording"]
        )

    def test_delta(self):
        from tools.feedback_audit import audit

        q = next(content())
        q["ids"] = list("1234")
        rows = {q["id"]: q}
        previous, changed = audit(rows, {})
        self.assertEqual(changed, list(rows))
        self.assertFalse(audit(rows, previous)[1])
        q["feedback"][0] += " 변경"
        self.assertEqual(audit(rows, previous)[1], list(rows))

    def test_coverage(self):
        self.assertEqual(set(TERM_NOTES), {x for _, _, t in BOOK.values() for x in t})
        for q in validate(content()).values():
            if "feedback" in q:
                self.assertEqual(len(set(q["feedback"])), 4, q["id"])
                self.assertTrue(all(x.strip() for x in q["feedback"]), q["id"])
            else:
                self.assertTrue(q.get("comment", "").strip(), q["id"])

    def test_review_after_shuffle(self):
        for q in validate(content()).values():
            if q["kind"] not in {"데모", "자체 제작"}:
                continue
            bank = {q["id"]: q}
            old = {
                **q,
                "ids": q["ids"][::-1],
                "options": q["options"][::-1],
                "feedback": ["이전"] * 4,
            }
            self.assertEqual(current_note(old, bank)["feedback"], q["feedback"][::-1])
            self.assertEqual(old["feedback"], ["이전"] * 4)
            for patch in (
                {"answer": "다른 답"},
                {"stem": "다른 지문"},
                {"options": q["options"]},
            ):
                self.assertEqual(
                    current_note({**old, **patch}, bank)["feedback"], old["feedback"]
                )

    def test_external(self):
        q = {
            "id": "q",
            "number": 1,
            "unit": "U01",
            "detail": "파일",
            "stem": "문제",
            "options": list("abcd"),
            "group": "one",
            "kind": "정기 기출",
            "answer": "1",
            "round": "one",
        }
        edit = {"signature": signature(q), "feedback": list("가나다라")}
        changed, _ = merge([q], {}, {"q": edit})
        self.assertEqual(signature(changed[0]), signature(q))
        self.assertNotIn("feedback", q)
        for patch in (
            {"answer": "3"},
            {"options": list("bacd")},
            {"pics": [["x.png"], [], [], [], []]},
        ):
            with self.assertRaises(ValueError):
                merge([{**q, **patch}], {}, {"q": edit})
        for bad in (["반복"] * 4, ["", "b", "c", "d"], list("123")):
            with self.assertRaises(ValueError):
                merge([q], {}, {"q": {**edit, "feedback": bad}})
