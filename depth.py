"""Offline textbook sections and reproducible text matching; no source questions here."""

import re
from dataclasses import dataclass
from pathlib import Path

BASE = Path(__file__).with_name("content")
FIRST = (
    1,
    14,
    25,
    41,
    46,
    50,
    55,
    59,
    65,
    70,
    74,
    79,
    82,
    87,
    91,
    96,
    102,
    108,
    111,
    113,
    118,
    122,
)


def unit(number):
    return f"U{sum(number >= n for n in FIRST):02}"


@dataclass(frozen=True)
class Section:
    unit: str
    refs: tuple
    title: str
    pattern: re.Pattern
    concept: str
    method: str
    table: tuple
    question: str
    solution: str
    trap: str
    variation: str
    reasoning: str


def sections():
    groups = {}
    source = (BASE / "depth.txt").read_text("utf-8-sig")
    variations = (BASE / "variations.txt").read_text("utf-8-sig").splitlines()
    for raw, item in zip(source.strip().split("\n\n"), variations, strict=True):
        section_id, order, variation, reasoning = item.split("|")
        head, principle, method, data, question, answer, trap = raw.splitlines()
        code, refs, title, rx = head.split("|", 3)
        u = "U" + code
        if (
            section_id != code
            or int(order) != len(groups.get(u, [])) + 1
            or not variation
            or not reasoning
        ):
            raise ValueError(title)
        ids = tuple(map(int, refs.split(",")))
        rows = tuple(
            tuple(s.replace("∕", "/") for s in row.split("/"))
            for row in data.split(";")
        )
        if (
            any(unit(i) != u for i in ids)
            or len({len(row) for row in rows}) != 1
            or not all(s.strip() for row in rows for s in row)
        ):
            raise ValueError(title)
        groups.setdefault(u, []).append(
            Section(
                u,
                ids,
                title,
                re.compile(rx, re.IGNORECASE),
                principle,
                method,
                rows,
                question,
                answer,
                trap,
                variation,
                reasoning,
            )
        )
    return groups


def normalized(q):
    return re.sub(r"\s+", "", q["stem"] + " " + " ".join(q["options"])).lower()


DEPTH = sections()
