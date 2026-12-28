"""Apply reviewed option notes without changing any source key or learner data."""

import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from engine import P, validate
from tools.review import annotate, signature


def merge(rows, notes, edits):
    by_id = {q["id"]: q for q in rows}
    revised = dict(notes)
    for key, update in edits.items():
        q = by_id[key]
        if signature(q) != update["signature"]:
            raise ValueError(f"원문 불일치 {key}")
        reasons = update["feedback"]
        if (
            not isinstance(reasons, list)
            or len(reasons) != 4
            or not all(isinstance(x, str) and x.strip() for x in reasons)
            or len(set(reasons)) != 4
        ):
            raise ValueError(f"선택지별 해설 확인 필요 {key}")
        revised[key] = {
            **notes.get(key, {}),
            "signature": signature(q),
            "feedback": reasons,
            "disputed": update.get("disputed", q.get("disputed", False)),
            "unit": update.get("unit", q["unit"]),
            "detail": update.get("detail", q["detail"]),
        }
    changed = [dict(by_id[k]) for k in edits]
    annotate(changed, {k: revised[k] for k in edits})
    validate([dict(q) for q in changed])
    for q in changed:
        if signature(q) != signature(by_id[q["id"]]):
            raise ValueError(q["id"])
    return changed, revised


def apply(root: Path, batch="annotation.json"):
    if not batch.endswith(".json") or Path(batch).name != batch:
        raise ValueError(batch)
    src = root / "review.json"
    edits = json.loads((root / batch).read_text("utf8"))
    original = src.read_bytes()
    notes = json.loads(original)
    with closing(
        sqlite3.connect(root.joinpath("bank.sqlite3").as_uri() + "?mode=rw", uri=True)
    ) as db:
        rows = [json.loads(v) for (v,) in db.execute("SELECT payload FROM bank")]
        changed, revised = merge(rows, notes, edits)
        current = {q["id"]: q for q in rows}
        if revised == notes and all(q == current[q["id"]] for q in changed):
            return
        folder = root / f"backup_before_{Path(batch).stem}_{uuid4().hex[:12]}"
        folder.mkdir()
        shutil.copy2(src, folder / src.name)
        with closing(sqlite3.connect(folder / "bank.sqlite3")) as backup:
            db.backup(backup)
        shutil.copy2(root / batch, folder / batch)
        tmp = folder / "pending.tmp"
        tmp.write_text(json.dumps(revised, ensure_ascii=False, indent=1), "utf8")
        try:
            with db:
                db.executemany(
                    "UPDATE bank SET payload=? WHERE id=?",
                    [(json.dumps(q, ensure_ascii=False), q["id"]) for q in changed],
                )
                tmp.replace(src)
        except BaseException:
            if src.read_bytes() != original:
                tmp.write_bytes(original)
                tmp.replace(src)
            raise
    print("수정 문항", len(changed))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("batch", nargs="?", default="annotation.json")
    apply(P, parser.parse_args().batch)
