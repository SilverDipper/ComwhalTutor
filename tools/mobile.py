"""Run from project root with python -B -m tools.mobile [--private]."""
import collections
import hashlib
import json
import sys
from pathlib import Path

import engine as pc

ROOT = Path(__file__).resolve().parents[1] / "android"
MAIN = ROOT / "app/src/main/assets"
TEST = ROOT / "app/src/test/resources"


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()


def question(q):
    row = {k: q[k] for k in ("id", "group", "kind", "subject", "unit", "stem", "ids",
                             "options", "answer", "feedback", "round", "number", "compat",
                             "disputed", "caution", "comment", "detail") if k in q}
    row.setdefault("compat", "자체 교재 · 전수 검증 전")
    row["eligible"] = pc.core_question(q)
    row["version"] = hashlib.sha256(encode(row)).hexdigest()
    return row


def bundle(rows):
    return encode(dict(schema=1, version="1.0-1", items=rows))


def memory():
    import revision
    cards = []

    def add(unit, kind, front, back, source, answer="알았어요"):
        uid = kind + "-" + unit + "-" + hashlib.sha256(front.encode()).hexdigest()[:16]
        options = ["몰랐어요", "알았어요"] if kind == "암기 카드" else ["O", "X"]
        row = dict(id=uid, group=uid, kind=kind, unit=unit, subject=pc.UNITS[unit]["subject_id"],
                   stem=front, detail=back, ids=options, options=options, answer=answer,
                   feedback=[back,back], compat=source+" · 자체 교재 · 전수 검증 전", eligible=False)
        row["version"] = hashlib.sha256(encode(row)).hexdigest()
        cards.append(row)

    for unit, (_, _, terms) in pc.BOOK.items():
        for term, definition in terms.items():
            add(unit, "암기 카드", term, definition, "lessons.txt")
    for unit, term, text in [("U02","Ctrl+Shift+Esc",revision.CHECKS[2].note),
                             ("U18","F11 · Alt+F1",revision.CHECKS[35].note),
                             ("U21","Ctrl+P",pc.BOOK["U21"][0])]:
        assert term.split(" ")[0] in text
        add(unit, "암기 카드", term, text, "lessons.txt" if unit=="U21" else "checks.txt")
    for check in (*revision.CHECKS, *revision.DEEP.values()):
        add(check.unit, "빠른 OX", check.prompt, check.note,
            "checks.txt" if check.depth is None else "depth_checks.txt", check.answer)
    assert len({c["id"] for c in cards}) == len(cards)
    print(collections.Counter(c["kind"] for c in cards))
    (MAIN / "memory.json").write_bytes(bundle(cards))


def base():
    pc.P = ROOT / "no-private-content"
    rows = [q for q in pc.validate(pc.content()).values() if q["kind"] in {"자체 제작", "예상"}]
    MAIN.mkdir(parents=True, exist_ok=True)
    TEST.mkdir(parents=True, exist_ok=True)
    memory()
    (MAIN / "base.json").write_bytes(bundle([question(q) for q in rows]))
    (MAIN / "rules.json").write_bytes(encode(dict(profile=pc.RULES, mix=pc.MIX,
        units={k: v["title"] for k, v in pc.UNITS.items()})))
    sheet = [q for sub in pc.SUB for q in [x for x in rows if x["subject"] == sub][:20]]
    cases = []
    for a in range(21):
        for b in range(21):
            answers = {q["id"]: q["answer"] for q in sheet[:a]+sheet[20:20+b]}
            result = pc.grade(sheet, answers, [])
            cases.append([a,b,*result["scores"],result["average"],int(result["passed"]),result["missing"]])
    (TEST / "pc.json").write_bytes(encode(cases))
    print(collections.Counter(q["kind"] for q in rows))


if __name__ == "__main__":
    if sys.argv[1:]:
        raise ValueError("Unsupported option")
    base()
