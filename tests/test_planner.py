import sqlite3
import unittest
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from engine import UNITS, Store, content, read_plan, validate
from planner import (
    daily_progress,
    daily_sheet,
    index_notes,
    notes,
    reading_tasks,
    top_notes,
)


class Planner(unittest.TestCase):
    def test_dates_and_legacy_backup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = Store(root / "study.db")
            with closing(store.db):
                store.backup(root / "old.bak")
                store.save_plan(date(2028, 2, 29), 20)
                self.assertEqual(read_plan(store.db), (date(2028, 2, 29), 20))
                new = store.restore(root / "old.bak")
                self.assertEqual(read_plan(store.db), (None, 10))
                store.restore(new)
                self.assertEqual(read_plan(store.db), (date(2028, 2, 29), 20))
                store.save_plan(None, 5)
                with closing(sqlite3.connect(new)) as bad:
                    bad.execute("update study_plan set goal=0")
                    bad.commit()
                with self.assertRaises(ValueError):
                    store.restore(new)
                self.assertEqual(read_plan(store.db), (None, 5))
            reopened = Store(root / "study.db")
            with closing(reopened.db):
                self.assertEqual(read_plan(reopened.db), (None, 5))

    def test_daily_boundary(self):
        day = date(2027, 1, 1)
        today = datetime(2027, 1, 1).timestamp()
        events = [
            {"variant": k, "stamp": t, "choice": choice}
            for k, t, choice in [
                ("a", today - 1, "1"),
                ("b", today, None),
                ("c", today, "2"),
                ("c", today + 5, "3"),
            ]
        ]
        self.assertEqual(daily_progress(events, day), {"c"})
        for days in (-1, 0, 1):
            self.assertEqual(reading_tasks({}, day, days, {}), ([], 0))
        self.assertEqual(reading_tasks({}, day, None, {}), (["U01"], 1))
        self.assertEqual(reading_tasks({"U01": today}, day, 12, {}), (["U02"], 2))
        self.assertEqual(
            reading_tasks({"U01": today - 1}, day, 12, {}), (["U02", "U03"], 2)
        )
        self.assertEqual(len(reading_tasks({}, day, 2, {})[0]), 3)

    def test_frequencies(self):
        self.assertEqual({n.unit for n in notes()}, set(UNITS))
        self.assertEqual(len(notes()), 44)
        template = {
            "unit": "U15",
            "detail": "COUNTIF",
            "kind": "복원",
            "round": "2025 상시 01",
        }
        rows = [
            template,
            template,
            {**template, "round": "2026 상시 01"},
            {**template, "kind": "정기 기출", "round": "2015 정기"},
            {**template, "round": "주의", "disputed": True},
            {**template, "kind": "예상", "round": "A"},
        ]
        mapping, counts, total = index_notes(rows)
        self.assertEqual(total, 2)
        n = top_notes(counts)[0]
        self.assertEqual((n.unit, counts[n], len(mapping[n])), ("U15", 2, 3))
        self.assertFalse(top_notes(index_notes([])[1]))

    def test_daily_batch(self):
        pool = [q for q in validate(content()).values() if q["kind"] == "자체 제작"]
        done = {pool[0]["group"]}
        batch = daily_sheet(pool, done, set(), [], [pool[1]["id"]], 12, "computer")
        self.assertEqual(batch[0]["id"], pool[1]["id"])
        self.assertEqual(len({q["group"] for q in batch}), 10)
        self.assertNotIn(pool[0]["group"], [q["group"] for q in batch])
        self.assertEqual(sum(q["subject"] == "computer" for q in batch), 7)
        self.assertEqual(len(daily_sheet(pool, done, set(), [], [], 2)), 2)
        self.assertFalse(daily_sheet(pool, done, set(), [], [], 0))
