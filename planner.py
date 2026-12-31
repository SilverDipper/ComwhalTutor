"""Date-based study goals and short revision notes. No external services."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from functools import cache
from math import ceil
from random import shuffle

from engine import SUB, UNITS, C, core_question


@dataclass(frozen=True)
class Note:
    unit: str
    tags: tuple
    title: str
    question: str
    answer: str


@cache
def notes():
    result = []
    for line in (C / "final_review.txt").read_text("utf-8-sig").splitlines():
        number, tags, title, question, answer = line.split("|")
        unit = "U" + number
        if unit not in UNITS or not title or not question or not answer:
            raise ValueError(line)
        result.append(
            Note(
                unit,
                tuple(normalize(t) for t in tags.split(",") if t),
                title,
                question,
                answer,
            )
        )
    return tuple(result)


def normalize(s):
    return "".join(s.casefold().split())


def index_notes(pool):
    groups = defaultdict(list)
    rounds = set()
    for q in pool:
        if core_question(q) and q["kind"] in ("복원", "정기 기출") and q.get("round"):
            groups[q["unit"], normalize(q["detail"])].append(q)
            rounds.add(q["round"])
    matches = {
        n: [q for tag in dict.fromkeys(n.tags) for q in groups[n.unit, tag]]
        for n in notes()
    }
    counts = {n: len({q["round"] for q in rows}) for n, rows in matches.items()}
    return matches, counts, len(rounds)


def daily_progress(events, day):
    return {
        e["variant"]
        for e in events
        if e["choice"] and date.fromtimestamp(e["stamp"]) == day
    }


def top_notes(counts):
    result = []
    for subject in SUB:
        choices = [
            n for n in counts if counts[n] and UNITS[n.unit]["subject_id"] == subject
        ]
        result.extend(sorted(choices, key=lambda n: -counts[n])[:5])
    return result


def countdown(days):
    if days is None:
        return "학습 계획"
    if days < 0:
        return "시험일 변경"
    return f"D-{days}" if days else "시험 당일"


def reading_tasks(stamps, day, days, counts):
    if days is not None and days <= 1:
        return [], 0
    done = {unit for unit, stamp in stamps.items() if date.fromtimestamp(stamp) == day}
    unread = [u for u in UNITS if u not in stamps]
    available = len(unread) + len(done)
    quota = min(3, ceil(available / (days - 1))) if days else min(1, available)
    if days and len(unread) > 3 * (days - 1):
        # With little time left, start with units seen across the most rounds.
        weight = {
            u: max((counts[n] for n in counts if n.unit == u), default=0)
            for u in unread
        }
        unread.sort(key=lambda u: -weight[u])
    return unread[: max(0, quota - len(done))], quota


def daily_sheet(pool, done, seen, due, preferred, remaining, weaker=None):
    candidates = [
        q
        for q in pool
        if q["kind"] != "데모" and core_question(q) and q["group"] not in done
    ]
    shuffle(candidates)
    rank = {key: i for i, key in enumerate(dict.fromkeys([*preferred, *due]))}
    candidates.sort(key=lambda q: (rank.get(q["id"], len(rank)), q["group"] in seen))
    order = list(SUB)
    if weaker in order:
        order.sort(key=lambda s: s != weaker)
    unique = {}
    for i in range(min(remaining, 10)):
        subject = (
            order[(i + len(done)) % 2] if weaker is None else order[int(i % 3 == 2)]
        )
        available = (q for q in candidates if q["group"] not in unique)
        q = next((q for q in available if q["subject"] == subject), None)
        if q is None:
            q = next((q for q in candidates if q["group"] not in unique), None)
        if q is None:
            break
        unique[q["group"]] = q
    return list(unique.values())
