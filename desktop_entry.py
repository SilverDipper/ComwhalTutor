"""Windowed build. Smoke checks must never read or write learner progress."""

import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from app import Qt, Store, Window, create_application, main
from reading import font_family
from revision import DEEP, drill


def smoke():
    import pymupdf

    app = create_application([])
    with TemporaryDirectory() as folder:
        store = Store(Path(folder) / "check.db")
        w = Window(store)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        try:
            if w.windowIcon().pixmap(32, 32).isNull():
                return 21
            if font_family() != "SUITE" or not pymupdf.VersionBind:
                return 2
            for show in (
                w.home,
                w.daily,
                w.cram,
                w.reference,
                lambda: w.check_play(drill(limit=10)),
                lambda: w.check_play([DEEP["U15", 2]]),
                w.papers,
                w.settings,
            ):
                show()
                app.processEvents()
            if "--expect-private" in sys.argv:
                pdf = [q for q in w.core if q.get("pdf")]
                if not pdf:
                    return 23
                q = pdf[0]
                w.start([q], "PDF")
                app.processEvents()
                w.source_view.plus.click()
                app.processEvents()
                w.hotkey("1")
                for _ in range(4):
                    app.processEvents()
                if (
                    w.source_view.zoom != 125
                    or not w.source_view.source.isVisible()
                    or not w.area.isVisible()
                    or w.session["answers"].get(q["id"]) != q["ids"][0]
                ):
                    return 22
                w.act("submit")
                w.home()
                w.daily_practice()
                for _ in range(3):
                    app.processEvents()
                if (
                    not w.session
                    or len(w.session["sheet"]) != 9
                    or any(item["group"] == q["group"] for item in w.session["sheet"])
                ):
                    return 24
                w.act("submit")
            elif any(q.get("round") for q in w.pool):
                return 3
            if "--verify-migration" in sys.argv:
                path = Path(sys.argv[sys.argv.index("--verify-migration") + 1])
                previous = store.restore(path)
                w.analysis()
                app.processEvents()
                plan = w.recommendations()
                if (
                    len(plan) != 1
                    or plan[0].wrong_sessions != 2
                    or (plan[0].unit, plan[0].topic, plan[0].ids)
                    != ("U15", 2, ("U15-COUNTIF",))
                    or "U15" not in w.read
                    or len(w.exams) != 2
                    or any(
                        store.get(e["id"])["result"]["scores"] != [100, 95]
                        for e in w.exams
                    )
                    or len(w.events) != 80
                    or (w.exam_date, w.goal) != (date(2027, 3, 1), 20)
                ):
                    return 5
                store.restore(previous)
                w.home()
                if (
                    w.exams
                    or w.read
                    or w.recommendations()
                    or w.exam_date is not None
                    or w.goal != 10
                ):
                    return 6
            w.quick_practice()
            for i, q in enumerate(w.session["sheet"]):
                w.act("move", i)
                w.act("choose", q["answer"])
            w.act("submit")
            app.processEvents()
            return (
                0
                if store.get(store.history(False)[0]["id"])["result"]["correct"] == 10
                else 4
            )
        finally:
            w.close()
            store.db.close()


if __name__ == "__main__":
    sys.exit(smoke() if "--self-test" in sys.argv else main())
