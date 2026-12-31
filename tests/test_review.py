import unittest
from datetime import date, datetime, timedelta

from engine import review_calendar


class ExamPlan(unittest.TestCase):
    def test_each_depth_check_and_matching(self):
        from revision import DEEP, DEPTH, section_index

        self.assertEqual(len(DEEP), 40)
        self.assertEqual(len({q.prompt for q in DEEP.values()}), 40)
        for (u, i), check in DEEP.items():
            self.assertEqual((check.unit, check.depth), (u, i))
            self.assertTrue(DEPTH[u][i].title)
        for detail, index in [
            ("DCOUNTA", 14),
            ("COUNTIF", 2),
            ("COUNT", 1),
            ("IFERROR", 13),
            ("VLOOKUP", 11),
            ("IF", 4),
            ("SUMPRODUCT", 16),
            ("기본 함수", None),
        ]:
            self.assertEqual(
                section_index({"unit": "U15", "detail": detail}), index, detail
            )
        self.assertEqual(
            section_index(
                {"unit": "U17", "detail": "데이터 표", "stem": "두 변수 데이터 표"}
            ),
            2,
        )
        self.assertEqual(
            section_index({"unit": "U04", "detail": "SMTP", "stem": "TCP"}), 6
        )
        self.assertIsNone(section_index({"unit": "U03", "detail": "캐시 메모리"}))

    def test_repeats_resolution_and_priority(self):
        from revision import priorities

        bank = {
            key: {"unit": u, "detail": name, "kind": "복원"}
            for key, u, name in [
                ("a", "U15", "SUMIF"),
                ("b", "U15", "COUNTIF"),
                ("c", "U04", "SMTP"),
                ("d", "U15", "IF"),
                ("f", "U04", "IPv6"),
            ]
        }
        bank["x"] = {**bank["d"], "disputed": True}

        def event(sid, k, choice="1", ok=False, flag=False):
            return {"sid": sid, "qid": k, "choice": choice, "ok": ok, "flag": flag}

        rows = [
            event(1, "a"),
            event(2, "a"),
            event(2, "b"),
            event(2, "c"),
            event(2, "d", None),
            event(2, "x"),
            event(2, "f", "2", True, True),
        ]
        plan = priorities(rows, bank, [2, 1], [35, 80])
        self.assertEqual([p.unit for p in plan], ["U04", "U15", "U04"])
        self.assertEqual((plan[1].wrong, plan[1].wrong_sessions), (2, 2))
        self.assertEqual(plan[2].flagged, 1)
        rows.extend([event(3, k, ok=True) for k in "ab"])
        self.assertEqual(len(priorities(rows, bank, [2, 1])), 2)
        self.assertEqual(
            priorities(rows, bank, [2, 1], current=True)[0].wrong_sessions, 2
        )
        self.assertEqual(priorities(rows, bank, [1], current=True)[0].wrong_sessions, 1)

    def test_guidance_edges(self):
        from revision import guidance

        for scores, missing, expected in [
            ([0, 0], 40, "판단할 수 없습니다"),
            ([35, 100], 0, "과락"),
            ([20, 35], 0, "컴퓨터 일반은 4문제, 스프레드시트 일반은 1문제"),
            ([40, 80], 0, "한 문제만"),
            ([55, 60], 0, "1문제"),
            ([100, 100], 0, "만점"),
        ]:
            self.assertIn(
                expected,
                guidance(
                    {
                        "scores": scores,
                        "missing": missing,
                        "passed": min(scores) >= 40 and sum(scores) >= 120,
                    }
                ),
            )


class Calendar(unittest.TestCase):
    def test_all_units_and_search_scope(self):
        from collections import Counter

        from revision import CHECKS, UNITS, drill, lookup

        self.assertEqual(Counter(q.unit for q in CHECKS), {key: 2 for key in UNITS})
        self.assertEqual(len(drill("computer")), 16)
        self.assertEqual(len(drill("spreadsheet")), 28)
        self.assertEqual(len(set(drill(limit=10))), 10)
        self.assertFalse(lookup("서브넷", "spreadsheet"))
        self.assertEqual(lookup("서브넷", "computer")[0].unit, "U04")

    def test_same_day_repeats_late_reviews_and_reset(self):
        start = datetime(2026, 12, 30, 12)
        events = []

        def record(days, ok=True, flag=False):
            events.append(
                {
                    "qid": "q",
                    "stamp": (start + timedelta(days=days)).timestamp(),
                    "ok": ok,
                    "flag": flag,
                }
            )
            return review_calendar(events).get("q")

        self.assertIsNone(record(0))
        self.assertEqual(record(0, False), (date(2026, 12, 30), 0))
        self.assertEqual(record(0), (date(2026, 12, 31), 1))
        self.assertEqual(record(0), (date(2026, 12, 31), 1))
        self.assertEqual(record(2), (date(2027, 1, 4), 2))
        self.assertEqual(record(4), (date(2027, 1, 4), 2))
        self.assertEqual(record(5), (date(2027, 1, 11), 3))
        self.assertIsNone(record(12))
        self.assertEqual(record(13, flag=True)[1], 0)
        self.assertEqual(record(13)[1], 1)
        self.assertEqual(record(14, False)[1], 0)
