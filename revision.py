"""Short, ungraded textbook drills and the offline reference index."""

import re
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from random import sample

from depth import DEPTH
from engine import BOOK, SUB, TERM_NOTES, UNITS, C, core_question, pass_gap
from workshop import LESSONS


@dataclass(frozen=True)
class Check:
    unit: str
    answer: str
    prompt: str
    note: str
    depth: int | None = None


def load_checks():
    checks = []
    for line in (C / "checks.txt").read_text("utf-8-sig").splitlines():
        number, answer, prompt, note = line.split("|")
        unit = "U" + number
        if (
            unit not in UNITS
            or answer not in ("O", "X")
            or not prompt.strip()
            or not note.strip()
        ):
            raise ValueError(line)
        checks.append(Check(unit, answer, prompt, note))
    return tuple(checks)


CHECKS = load_checks()


def drill(subject=None, unit=None, limit=None):
    pool = [
        item
        for item in CHECKS
        if (not unit or item.unit == unit)
        and (not subject or UNITS[item.unit]["subject_id"] == subject)
    ]
    return sample(pool, min(limit or len(pool), len(pool)))


@dataclass(frozen=True)
class Entry:
    unit: str
    title: str
    body: str
    category: str
    depth: int | None = None


@cache
def entries():
    items = []
    for u, (_, _, terms) in BOOK.items():
        for term, meaning in terms.items():
            items.append(Entry(u, term, TERM_NOTES.get(term, meaning), "용어"))
        for title, description in LESSONS[u].points:
            items.append(Entry(u, title, description, "핵심 정리"))
        for i, sec in enumerate(DEPTH.get(u, ())):
            items.append(
                Entry(
                    u,
                    sec.title,
                    sec.concept + " " + sec.method + "\n" + sec.trap,
                    "심화",
                    i,
                )
            )
    return tuple(items)


def normalize(text):
    return "".join(text.casefold().split())


def deep_material():
    checks = {}
    patterns = defaultdict(list)
    for line in (C / "depth_checks.txt").read_text("utf-8-sig").splitlines():
        number, order, prefix, aliases, answer, prompt, note = line.split("|")
        u, i = "U" + number, int(order) - 1
        if (
            not DEPTH[u][i].title.startswith(prefix)
            or (u, i) in checks
            or answer not in ("O", "X")
            or not prompt
            or not note
        ):
            raise ValueError(line)
        checks[u, i] = Check(u, answer, prompt, note, i)
        for alias in aliases.split(","):
            # COUNT must not match DCOUNT or COUNTIF.
            term = re.escape(alias)
            if alias.isascii():
                term = r"(?<![a-z])" + term + r"(?![a-z])"
            patterns[u].append((len(alias), re.compile(term), i))
    if set(checks) != {
        (u, i) for u, sections in DEPTH.items() for i in range(len(sections))
    }:
        raise ValueError("심화 교재와 OX 목록이 일치하지 않습니다.")
    return checks, patterns


DEEP, PATTERNS = deep_material()


def section_index(q):
    u = q["unit"]
    if u not in PATTERNS:
        return None
    fields = [normalize(q.get(k, "")) for k in ("detail", "stem")]
    if u == "U17":
        text = " ".join(fields)
        if "두변수" in text or "2변수" in text:
            return 2
        if "한변수" in text or "1변수" in text:
            return 1
    for text in fields:
        hits = [
            (m.start(), -length, i)
            for length, pattern, i in PATTERNS[u]
            if (m := pattern.search(text))
        ]
        if hits:
            return min(hits)[2]
    return None


def topic_key(q):
    index = section_index(q)
    return (q["unit"], index if index is not None else q["detail"])


@dataclass(frozen=True)
class Recommendation:
    unit: str
    topic: int | str
    wrong_sessions: int
    wrong: int
    flagged: int
    ids: tuple

    @property
    def title(self):
        return (
            DEPTH[self.unit][self.topic].title
            if isinstance(self.topic, int)
            else f"{UNITS[self.unit]['title']} · {self.topic}"
            if self.topic.startswith(".")
            else self.topic
        )


def priorities(events, bank, sessions, scores=None, *, current=False):
    """Session IDs newest first. Only repeated misses in distinct sessions count."""
    if not sessions:
        return []
    grouped = defaultdict(list)
    latest = {}
    for e in events:
        k = e["qid"]
        if k not in bank or not core_question(bank[k]) or bank[k]["kind"] == "데모":
            continue
        latest[k] = e
        if e["sid"] in sessions and e["choice"] and (not e["ok"] or e["flag"]):
            grouped[topic_key(bank[k])].append(e)
    result = []
    for (unit, topic), items in grouped.items():
        active = [
            e
            for e in items
            if (
                e["sid"] == sessions[0]
                if current
                else latest[e["qid"]]["sid"] == e["sid"]
            )
        ]
        if not active:
            continue
        result.append(
            Recommendation(
                unit,
                topic,
                len({e["sid"] for e in items if not e["ok"]}),
                sum(not e["ok"] for e in active),
                sum(bool(e["ok"]) for e in active),
                tuple(
                    e["qid"]
                    for e in sorted(active, key=lambda row: (row["ok"], -row["sid"]))
                ),
            )
        )
    points = dict(zip(SUB, scores or (60, 60), strict=True))

    def rank(item):
        score = points[UNITS[item.unit]["subject_id"]]
        return (
            not item.wrong,
            score >= 40,
            -item.wrong_sessions,
            -item.wrong,
            score,
            -item.flagged,
            item.title,
        )

    return sorted(result, key=rank)


def guidance(result, plan=()):
    scores = result["scores"]
    missing = result["missing"]
    required = pass_gap(scores)
    subject = list(SUB.values())[scores.index(min(scores))]
    if missing == 40:
        return "응답한 문제가 없어 취약 단원을 판단할 수 없습니다. 먼저 핵심 10문제를 풀어 보세요."
    if max(scores) < 40:
        text = f"두 과목 모두 과락입니다. 40점까지 컴퓨터 일반은 {required[0]}문제, 스프레드시트 일반은 {required[1]}문제가 부족합니다."
    elif min(scores) < 40:
        text = f"{subject}에서 {max(required[:2])}문제를 더 맞혀야 과락을 피할 수 있습니다."
    elif not result["passed"]:
        text = f"과락은 없습니다. 어느 과목이든 {required[2]}문제를 더 맞히면 평균 60점입니다."
    elif min(scores) == 40:
        text = f"{subject}은 40점으로 한 문제만 더 틀려도 과락입니다."
    elif min(scores) == 100:
        text = "두 과목 모두 만점입니다. 다음 시험은 처음 보는 유형 위주로 풀어 보세요."
    else:
        text = ""
    if plan and plan[0].wrong_sessions > 1 and plan[0].wrong:
        text += f" 최근 시험 중 {plan[0].wrong_sessions}회에서 ‘{plan[0].title}’ 문제를 틀렸습니다."
    elif plan and not text:
        text = f"‘{plan[0].title}’ 문제를 다시 풀어 보세요."
    if missing:
        text += f" 미응답 {missing}문제는 취약 개념을 고를 때 제외했습니다."
    return text.strip()


def lookup(query, subject=None):
    term = normalize(query)
    results = []
    for item in entries():
        if subject and subject != UNITS[item.unit]["subject_id"]:
            continue
        title = normalize(item.title)
        if term in title:
            rank = 0 if term == title else 1 if title.startswith(term) else 2
        elif term in normalize(item.body):
            rank = 3
        else:
            continue
        results.append((rank, item))
    return [item for _, item in sorted(results, key=lambda pair: pair[0])]
