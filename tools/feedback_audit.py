"""Cache per-option structural checks separately from editorial judgements."""

import hashlib
import json
from collections import defaultdict

from engine import P, content, validate
from tools.review import signature


def audit(bank, previous):
    records = {}
    changed = []
    for key, q in bank.items():
        option_notes = q.get("feedback")
        # Include source ordering, answer, imagery, and any supporting commentary.
        stamp = hashlib.sha256(
            json.dumps(
                [
                    signature(q),
                    q["ids"],
                    option_notes,
                    q.get("comment"),
                    q.get("solution"),
                ],
                ensure_ascii=False,
            ).encode()
        ).hexdigest()
        if previous.get(key, {}).get("stamp") == stamp:
            records[key] = previous[key]
            continue
        changed.append(key)
        if option_notes:
            clean = [line.strip() for line in option_notes]
            if len(set(clean)) != 4 or not all(clean):
                raise ValueError(key)
            status = "보기별 해설"
        elif q.get("comment", "").strip():
            status = "공통 해설만 있음"
        else:
            raise ValueError(key)
        records[key] = {"stamp": stamp, "status": status}
    return records, changed


def compare_groups(bank):
    """Use the existing source groups. Match by option text, never position."""
    groups = defaultdict(list)
    for q in bank.values():
        if q.get("round") and q.get("group"):
            groups[q["group"]].append(q)
    counts = {"groups": 0, "reordered": 0, "with_notes": 0}
    flags = []
    for rows in groups.values():
        if len(rows) < 2:
            continue
        counts["groups"] += 1
        orderings = set()
        answers = set()
        linked = defaultdict(set)
        wording = defaultdict(set)

        def clean(x):
            return "".join(x.split())

        for q in rows:
            options = tuple(map(clean, q["options"]))
            orderings.add(options)
            answers.add(options[q["ids"].index(q["answer"])])
            for option, note in zip(options, q.get("feedback") or []):
                linked[clean(note)].add(option)
                wording[option].add(clean(note))
        counts["reordered"] += len(orderings) > 1
        counts["with_notes"] += bool(linked)
        issues = []
        if len(answers) > 1:
            issues.append("answer")
        if any(len(opts) > 1 for opts in linked.values()):
            issues.append("moved")
        if any(len(notes) > 1 for notes in wording.values()):
            issues.append("wording")
        if issues:
            flags.append({"ids": [q["id"] for q in rows], "issues": issues})
    return counts, flags


def main():
    path = P / "feedback_checks.json"
    previous = json.loads(path.read_text("utf8")) if path.is_file() else {}
    bank = validate(content())
    records, changed = audit(bank, previous)
    P.mkdir(parents=True, exist_ok=True)
    counts, flags = compare_groups(bank)
    print(counts, "대조 필요", len(flags))
    report = P / "feedback_groups.json"
    text = json.dumps({"counts": counts, "flags": flags}, ensure_ascii=False, indent=1)
    if not report.exists() or report.read_text("utf8") != text:
        report.write_text(text, "utf8")
    if changed or previous.keys() != records.keys():
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(records, ensure_ascii=False, indent=1), "utf8")
        tmp.replace(path)
    print(
        "검사 대상",
        len(records),
        "신규·변경",
        len(changed),
        "공통 해설만",
        sum(not q.get("feedback") for q in bank.values()),
    )


if __name__ == "__main__":
    main()
