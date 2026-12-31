"""Offline written study domain. UTC epoch times, stable option IDs and immutable sheets."""

import hashlib
import json
import math
import random
import sqlite3
import sys
import time
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

from tools.study import diagnose, score

ROOT = Path(__file__).resolve().parent
C = ROOT / "content"


def resource_root():
    if not getattr(sys, "frozen", False):
        return ROOT
    local = Path(sys.executable).resolve().parent
    if local.parent.name == "dist" and (local.parent.parent / "app.py").is_file():
        return local.parent.parent
    return local


EXTERNAL = resource_root()
P = EXTERNAL / "content/past/private"


def read(name):
    return json.loads((C / name).read_text("utf8"))


RULES = read("sources/official.json")["profile"]
UNITS = {u["id"]: u for u in read("sources/scope.json")["units"]}
CAT = {c["id"]: c for c in read("sample/catalog.json")["concepts"]}
SUB = {"computer": "컴퓨터 일반", "spreadsheet": "스프레드시트 일반"}
BOOK = {}
for line in (C / "lessons.txt").read_text("utf8").splitlines():
    if line.startswith("#") and line[1:3].isdigit():
        no, body, tip = line[1:].split("|")
        terms = {}
        BOOK["U" + no] = (body, tip, terms)
    else:
        key, value = line.split("|")
        terms[key] = value


TERM_NOTES = dict(
    line.split("|", 1) for line in (C / "term_notes.txt").read_text("utf8").splitlines()
)
DISTRACTORS = {
    (answer, option): note
    for line in (C / "distractors.txt").read_text("utf8").splitlines()
    for answer, option, note in [line.split("|")]
}
PROMPTS = dict(
    line.split("|", 1) for line in (C / "basic.txt").read_text("utf8").splitlines()
)


def original(uid, label, stem, options, feedback, difficulty):
    rng = random.Random(uid)
    order = rng.sample(range(4), 4)
    return {
        "id": uid,
        "unit": uid[:3],
        "detail": label,
        "stem": stem,
        "options": [options[i] for i in order],
        "feedback": [feedback[i] for i in order],
        "answer": str(order.index(0) + 1),
        "group": uid,
        "kind": "자체 제작",
        "difficulty": difficulty,
    }


def applied_topic(n, stem):
    for marker, name in [
        ("8비트", "비트 조합"),
        ("화소", "이미지 용량"),
        ("=$A3", "혼합 참조"),
        ("AVERAGE", "평균과 빈 셀"),
        ("SUMIF", "조건부 합계와 개수"),
        ("IF(AND", "논리 함수와 반올림"),
        ("MID(", "문자열 추출"),
    ]:
        if marker in stem:
            return name
    return {
        "03": "자료 표현",
        "06": "일반화",
        "07": "사실 검증",
        "14": "조건부 서식",
        "16": "고급 필터",
        "17": "목표값 찾기",
    }.get(n, "수식 계산")


def content():
    for u, (_, _, terms) in BOOK.items():
        for name in terms:
            uid = u + "-" + name
            choices = [name] + random.Random(uid).sample(sorted(set(terms) - {name}), 3)
            yield original(
                uid,
                name,
                PROMPTS[name],
                choices,
                [DISTRACTORS.get((name, x), TERM_NOTES[x]) for x in choices],
                "기초",
            )
    for line in (C / "applied.txt").read_text("utf8").splitlines():
        n, stem, *pairs = line.split("|")
        uid = "U" + n + "-" + hashlib.sha256(stem.encode()).hexdigest()[:10]
        yield original(
            uid,
            applied_topic(n, stem),
            stem,
            pairs[::2],
            pairs[1::2],
            "심화",
        )
    for line in (C / "expected_2027.txt").read_text("utf8").splitlines():
        ref, u, topic, stem, answer, *pairs = line.split("|")
        if len(pairs) != 8:
            raise ValueError(f"예상 문제 {ref} 보기 확인")
        uid = f"{u}-expected-2027-{ref}"
        yield {
            "id": uid,
            "group": uid,
            "unit": u,
            "detail": topic,
            "stem": stem,
            "options": pairs[::2],
            "feedback": pairs[1::2],
            "answer": answer,
            "difficulty": "응용",
            "kind": "예상",
            "syllabus_ref": int(ref),
            "compat": "2027 예상",
            "caution": "출제기준을 바탕으로 만든 연습 문제입니다.",
        }
    for q in read("sample/questions.json")["questions"]:
        c = CAT[q["primary_concept_id"]]
        if q["subject_id"] != c["subject_id"]:
            raise ValueError(q["id"])
        yield {
            "id": q["id"],
            "unit": c["scope_ids"][0],
            "detail": c["title"],
            "kind": "데모",
            "stem": q["stem"],
            "group": q["variant_group_id"],
            "answer": q["correct_option_id"],
            "options": [o["text"] for o in q["options"]],
            "feedback": [o["feedback"] for o in q["options"]],
            "ids": [o["id"] for o in q["options"]],
            "pool": q["pool"],
            "difficulty": {"easy": "기초", "medium": "응용", "hard": "심화"}[
                q["difficulty"]
            ],
            "cid": c["id"],
        }
    dbpath = P / "bank.sqlite3"
    if dbpath.exists():
        db = sqlite3.connect(dbpath.as_uri() + "?mode=ro", uri=True)
        try:
            for row in db.execute("select payload from bank order by sitting desc,num"):
                yield json.loads(row[0])
        finally:
            db.close()


def current_note(q, bank):
    """Apply matching annotations without rewriting a previously saved paper."""
    from tools.review import signature

    latest = bank.get(q["id"])
    if (
        latest
        and q.get("kind") in ("자체 제작", "데모", "예상")
        and q["kind"] == latest["kind"]
        and (q["stem"], q["answer"]) == (latest["stem"], latest["answer"])
    ):
        # Saved sheets can have a different display order.
        keys = list(zip(q["ids"], q["options"], strict=True))
        current = dict(
            zip(
                zip(latest["ids"], latest["options"], strict=True),
                latest["feedback"],
                strict=True,
            )
        )
        if len(keys) == len(current) == 4 and set(keys) == set(current):
            return {**q, "feedback": [current[k] for k in keys]}
    if q.get("round") and latest and signature(q) == signature(latest):
        return {
            **q,
            **{
                key: latest[key]
                for key in (
                    "unit",
                    "detail",
                    "disputed",
                    "feedback",
                    "compat",
                    "caution",
                )
                if key in latest
            },
        }
    return q


def validate(rows):
    bank = {}
    for q in rows:
        uid = q["id"]
        ids = q.setdefault("ids", list("1234"))
        if (
            not uid
            or uid in bank
            or q["unit"] not in UNITS
            or len(ids) != 4
            or len(set(ids)) != 4
            or q["answer"] not in ids
            or len(q["options"]) != 4
            or not q["stem"].strip()
            or not q["group"]
            or q["kind"] not in ("데모", "자체 제작", "정기 기출", "복원", "예상")
        ):
            raise ValueError(uid)
        pictures = q.get("pics", [[] for _ in range(5)])
        if len(pictures) != 5:
            raise ValueError(uid)
        variants = [
            (s.strip(), tuple(images)) for s, images in zip(q["options"], pictures[1:])
        ]
        if not q.get("pdf") and (
            len(set(variants)) != 4 or any(not s and not img for s, img in variants)
        ):
            raise ValueError(uid)
        if (q["kind"] in ("데모", "자체 제작", "예상") or "feedback" in q) and (
            len(q.get("feedback", [])) != 4 or not all(s.strip() for s in q["feedback"])
        ):
            raise ValueError(uid)
        if any(Path(x).name != x for g in q.get("pics", []) for x in g):
            raise ValueError(uid)
        if "pdf" in q and Path(q["pdf"]).name != q["pdf"]:
            raise ValueError(uid)
        q["subject"] = UNITS[q["unit"]]["subject_id"]
        if "number" in q and (q["number"] <= 20) != (q["subject"] == "computer"):
            raise ValueError(uid)
        bank[uid] = q
    return bank


# Ten exam years through 2026. Advance only after the next set is available.
FIRST_STUDY_YEAR = 2017


def archived(q):
    year = q.get("round", "")[:4]
    return (
        q["kind"] == "정기 기출" and year.isdecimal() and int(year) < FIRST_STUDY_YEAR
    )


def core_question(q):
    return (
        not archived(q)
        and not q.get("disputed")
        and q.get("compat") not in {"정답 주의", "범위 재확인", "구버전"}
    )


def pass_gap(scores):
    """Required gains by subject, followed by remaining gains in either subject."""
    counts = [s // 5 for s in scores]
    required = [max(0, 8 - n) for n in counts]
    return (*required, max(0, 24 - sum(counts) - sum(required)))


def quick_quota(scores):
    if scores is None:
        return (5, 5)
    comp, excel, _ = pass_gap(scores)
    if comp == excel:
        return (5, 5)
    return (7, 3) if comp > excel else (3, 7)


def quick_set(pool, latest, scores=None, preferred=()):
    """Ten distinct groups. Reserve extra slots for a subject below the cutoff."""
    quota = quick_quota(scores)
    candidates = [q for q in pool if core_question(q) and q["kind"] != "데모"]
    random.shuffle(candidates)
    first_choices = {k: i for i, k in enumerate(preferred)}
    # Repeated source rounds share one learning history for this short drill.
    groups = {}
    for e in latest.values():
        key = e["variant"]
        if key not in groups or e["sid"] > groups[key]["sid"]:
            groups[key] = e

    def priority(q):
        if q["id"] in first_choices:
            return (-1, first_choices[q["id"]])
        e = groups.get(q["group"])
        if not e:
            return (1, 0 if q["kind"] in ("복원", "예상") else 1)
        if e["flag"] or (e["choice"] and not e["ok"]):
            return (0, e["sid"], q["id"] != e["qid"])
        return (2 if not e["choice"] else 3, e["sid"])

    candidates.sort(key=priority)
    chosen = {}
    for sid, n in zip(SUB, quota, strict=True):
        part = [
            q for q in candidates if q["subject"] == sid and q["group"] not in chosen
        ]
        unique = {}
        for q in part:
            unique.setdefault(q["group"], q)
        if len(unique) < n:
            raise ValueError(f"{SUB[sid]}에서 서로 다른 유형 {n}개를 찾을 수 없습니다.")
        chosen.update(list(unique.items())[:n])
    return list(chosen.values())


MIX = {"예상": 1, "정기 기출": 4, "복원": 15}


def mixed_exam(pool, practiced=()):
    """Per subject counts are a study choice, not official exam weights."""
    pool = [q for q in pool if core_question(q) and q["kind"] in MIX]
    chosen = {}
    for sub, name in SUB.items():
        for kind, count in MIX.items():
            candidates = [q for q in pool if q["subject"] == sub and q["kind"] == kind]
            random.shuffle(candidates)
            candidates.sort(key=lambda q: q["group"] in practiced)
            needed = count
            for q in candidates:
                if q["group"] not in chosen:
                    chosen[q["group"]] = q
                    needed -= 1
                    if not needed:
                        break
            if needed:
                raise ValueError(f"{name}의 {kind} 문제가 {needed}개 부족합니다.")
    return assemble(list(chosen.values()))


def assemble(pool, practiced=()):
    pool = [q for q in pool if not archived(q)]
    result = []
    seen = set()
    for sub, subject_name in SUB.items():
        candidates = [x for x in pool if x["subject"] == sub]
        random.shuffle(candidates)
        if practiced:
            candidates.sort(key=lambda q: q["group"] in practiced)
        picked = []
        for q in candidates:
            # The legacy demonstration has 40 different questions but fewer than 40 concepts.
            fingerprint = q["id"] if q["kind"] == "데모" else q["group"]
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            if q["kind"] in ("데모", "자체 제작", "예상"):
                indices = random.sample(range(4), 4)
                q = {
                    **q,
                    **{
                        field: [q[field][i] for i in indices]
                        for field in ("ids", "options", "feedback")
                    },
                }
            picked.append(q)
            if len(picked) == 20:
                break
        if len(picked) < 20:
            raise ValueError(f"{subject_name} {len(picked)}개 / 20개 필요")
        result.extend(picked)
    return result


def grade(sheet, answers, flags):
    items = [
        {
            "id": q["id"],
            "subject_id": q["subject"],
            "primary_concept_id": q.get("cid", q["unit"]),
            "variant_group_id": q["group"],
            "correct_option_id": q["answer"],
            "disputed": q.get("disputed", False),
            "options": [{"id": x} for x in q["ids"]],
        }
        for q in sheet
    ]
    return dict(**score(items, answers), analysis=diagnose(items, answers, flags))


def summary(events):
    latest = {}
    wrong = set()
    seen = set()
    first = []
    for e in events:
        latest[e["qid"]] = e
        if e["choice"] and not e["ok"]:
            wrong.add(e["qid"])
        if e["variant"] not in seen:
            first.append(e)
        seen.add(e["variant"])
    return latest, wrong, seen, first


def review_calendar(events):
    """Rebuild from core attempts in session order. Dates use local study days."""
    pending = {}
    intervals = (1, 3, 7)
    for event in events:
        key = event["qid"]
        day = date.fromtimestamp(event["stamp"])
        if not event["ok"] or event["flag"]:
            pending[key] = (day, 0)
        elif key in pending:
            due, step = pending[key]
            if day < due:
                continue
            if step == len(intervals):
                del pending[key]
            else:
                pending[key] = (day + timedelta(days=intervals[step]), step + 1)
    return dict(sorted(pending.items(), key=lambda pair: pair[1][0]))


PLAN_SCHEMA = "CREATE TABLE study_plan(id INTEGER PRIMARY KEY CHECK(id=1), exam TEXT, goal INTEGER NOT NULL)"
GOALS = (5, 10, 20, 30, 40)


def read_plan(db):
    if db.execute("pragma user_version").fetchone()[0] == 1:
        return None, 10
    rows = db.execute("select id,exam,goal from study_plan").fetchall()
    if len(rows) != 1 or rows[0][0] != 1 or rows[0][2] not in GOALS:
        raise ValueError("하루 목표를 확인할 수 없습니다.")
    _, value, goal = rows[0]
    if value is not None:
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError("시험일을 확인할 수 없습니다.")
        return date.fromisoformat(value), goal
    return None, goal


def check_backup(src, live):
    schema = "select type,name,sql from sqlite_master where name not like 'sqlite_%' order by type,name"
    version = src.execute("pragma user_version").fetchone()[0]
    expected = [tuple(row) for row in live.execute(schema) if row[1] != "study_plan"]
    if version == 2:
        expected.append(("table", "study_plan", PLAN_SCHEMA))
    if (
        src.execute("pragma integrity_check").fetchone()[0] != "ok"
        or version not in (1, 2)
        or sorted(map(tuple, src.execute(schema))) != sorted(expected)
    ):
        raise ValueError("컴활 튜터 백업 형식과 맞지 않습니다.")
    read_plan(src)
    if any(u not in UNITS for (u,) in src.execute("select unit from reading")):
        raise ValueError("교재의 단원 기록을 확인할 수 없습니다.")
    if src.execute(
        "select 1 from attempt a left join session s on s.id=a.sid where s.id is null limit 1"
    ).fetchone():
        raise ValueError("풀이 기록이 빠진 백업입니다.")
    src.row_factory = sqlite3.Row
    for row in src.execute("select * from session"):
        try:
            _check_session(src, row)
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            AttributeError,
            OverflowError,
            OSError,
        ) as error:
            raise ValueError(
                f"{row['id']}번째 풀이 기록이 손상됐습니다. 다른 백업 파일을 선택하세요."
            ) from error


def _check_session(src, row):
    sheet, answers, flags, profile = (
        json.loads(row[k]) for k in ("sheet", "answers", "flags", "profile")
    )
    bank = validate(sheet)
    if (
        not isinstance(sheet, list)
        or not isinstance(profile, dict)
        or not isinstance(row["pos"], int)
        or not 0 <= row["pos"] < len(sheet)
        or not isinstance(answers, dict)
        or not isinstance(flags, list)
        or len(set(flags)) != len(flags)
        or not set(flags) <= bank.keys()
        or any(a not in bank[k]["ids"] for k, a in answers.items())
        or any((q["kind"] == "데모") != row["demo"] for q in sheet)
        or not isinstance(row["label"], str)
        or not isinstance(row["mode"], str)
    ):
        raise ValueError
    timed = row["mode"] != "연습"
    finished = row["finish"] is not None
    for stamp in (row["start"], row["finish"] if finished else row["start"]):
        date.fromtimestamp(stamp)
    if timed:
        if (
            not math.isfinite(row["deadline"])
            or not 0 <= row["remaining"] <= profile["seconds"]
        ):
            raise ValueError
        expected = grade(sheet, answers, flags)
        expected.pop("analysis")
    else:
        if row["deadline"] is not None or row["remaining"] is not None:
            raise ValueError
        expected = {
            "count": len(answers),
            "correct": sum(bank[k]["answer"] == a for k, a in answers.items()),
        }
    if finished:
        result = json.loads(row["result"])
        if any(result[k] != v for k, v in expected.items()):
            raise ValueError
    elif row["result"] is not None:
        raise ValueError
    pending = set(bank if finished else ()) if timed else set(answers)
    for attempt in src.execute("select * from attempt where sid=?", (row["id"],)):
        key = attempt["qid"]
        pending.remove(key)
        date.fromtimestamp(attempt["stamp"])
        if (
            attempt["choice"] != answers.get(key)
            or attempt["ok"] != (bank[key]["answer"] == answers.get(key))
            or attempt["flag"] != (key in flags)
            or attempt["variant"] != bank[key]["group"]
            or attempt["unit"] != bank[key]["unit"]
        ):
            raise ValueError
    if pending:
        raise ValueError


class Store:
    def __init__(self, path, now=time.time, mono=time.monotonic):
        self._archive_cache = {}
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.now, self.mono = now, mono
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        if self.db.execute("pragma quick_check").fetchone()[0] != "ok":
            raise ValueError("DB 손상")
        version = self.db.execute("pragma user_version").fetchone()[0]
        if version not in (0, 1, 2):
            raise ValueError("지원하지 않는 DB 버전")
        if version == 0:
            self.db.executescript("""
            BEGIN;
            CREATE TABLE reading(unit TEXT PRIMARY KEY, stamp REAL);
            CREATE TABLE session(id INTEGER PRIMARY KEY, label TEXT, mode TEXT, demo INTEGER, start REAL, deadline REAL,
              remaining REAL, sheet TEXT, profile TEXT, answers TEXT DEFAULT '{}', flags TEXT DEFAULT '[]', pos INTEGER DEFAULT 0,
              finish REAL, result TEXT);
            CREATE UNIQUE INDEX active ON session((1)) WHERE finish IS NULL;
            CREATE TABLE attempt(sid INTEGER,qid TEXT,unit TEXT,variant TEXT,choice TEXT,ok INTEGER,flag INTEGER,stamp REAL,PRIMARY KEY(sid,qid));
            PRAGMA user_version=1;
            COMMIT;""")
        self.resume()

    def save_plan(self, exam, goal):
        if (exam is not None and type(exam) is not date) or goal not in GOALS:
            raise ValueError("시험일과 하루 목표를 확인하세요.")
        with self.db:
            self.db.execute("begin immediate")
            if self.db.execute("pragma user_version").fetchone()[0] == 1:
                self.db.execute(PLAN_SCHEMA)
                self.db.execute("pragma user_version=2")
            self.db.execute(
                "insert or replace into study_plan values(1,?,?)",
                (exam.isoformat() if exam else None, goal),
            )

    def resume(self):
        self.active = self.db.execute(
            "select id from session where finish is null"
        ).fetchone()
        self.active = self.active[0] if self.active else None
        if self.active:
            r = self.get(self.active)
            self.limit = self.mono() + r["remaining"] if r["deadline"] else None

    def get(self, sid):
        row = dict(
            self.db.execute("select * from session where id=?", (sid,)).fetchone()
        )
        for name in ("sheet", "answers", "flags", "result", "profile"):
            if row[name]:
                row[name] = json.loads(row[name])
        return row

    def backup(self, path):
        target = Path(path).resolve()
        if target == self.path.resolve():
            raise ValueError("사용 중인 학습 파일에는 백업을 저장할 수 없습니다.")
        with NamedTemporaryFile(dir=target.parent, delete=False, suffix=".tmp") as temp:
            staging = Path(temp.name)
        try:
            with closing(sqlite3.connect(staging)) as out:
                self.db.backup(out)
                if out.execute("pragma quick_check").fetchone()[0] != "ok":
                    raise ValueError("백업 파일을 확인할 수 없습니다.")
            staging.replace(target)
        finally:
            staging.unlink(missing_ok=True)

    def restore(self, path):
        if self.active:
            raise ValueError("진행 중인 풀이가 있습니다.")
        if Path(path).resolve() == self.path.resolve():
            raise ValueError("사용 중인 파일입니다.")
        src = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            src.execute("begin")
            check_backup(src, self.db)
            previous = self.path.with_suffix(f".{time.time_ns()}.bak")
            self.backup(previous)
            src.backup(self.db)
            self._archive_cache.clear()
            self.resume()
            return previous
        finally:
            src.close()

    def start(self, sheet, label, mode="연습"):
        if not sheet:
            raise ValueError("문항이 없습니다.")
        validate(sheet)
        if len({q["kind"] == "데모" for q in sheet}) != 1:
            raise ValueError("데모 혼합 금지")
        timed = mode != "연습"
        if timed:
            grade(sheet, {}, [])
        start = self.now()
        duration = RULES["seconds"] if timed else None
        with self.db:
            self.db.execute(
                "insert into session(label,mode,demo,start,deadline,remaining,sheet,profile) values(?,?,?,?,?,?,?,?)",
                (
                    label,
                    mode,
                    sheet[0]["kind"] == "데모",
                    start,
                    start + duration if timed else None,
                    duration,
                    json.dumps(sheet, ensure_ascii=False),
                    json.dumps(RULES),
                ),
            )
        self.resume()
        return self.active

    def left(self, r):
        return max(
            0, min(r["remaining"], r["deadline"] - self.now(), self.limit - self.mono())
        )

    def change(self, sid, action, value=None):
        with self.db:
            self.db.execute("begin immediate")
            r = self.get(sid)
            if r["finish"] is not None:
                return r
            ans, flags, sheet, pos = r["answers"], r["flags"], r["sheet"], r["pos"]
            q = sheet[pos]
            uid = q["id"]
            timed = bool(r["deadline"])
            left = self.left(r) if timed else None
            if timed and left <= 0:
                action = "submit"
            if action == "mark":
                if uid in flags:
                    flags.remove(uid)
                else:
                    flags.append(uid)
                if not timed and uid in ans:
                    self.db.execute(
                        "update attempt set flag=? where sid=? and qid=?",
                        (uid in flags, sid, uid),
                    )
            if action == "choose":
                if value not in q["ids"]:
                    raise ValueError(value)
                if timed and ans.get(uid) == value:
                    ans.pop(uid)
                elif timed or uid not in ans:
                    ans[uid] = value
            if action == "move" and 0 <= value < len(sheet):
                pos = value
            self.db.execute(
                "update session set remaining=?,pos=?,answers=?,flags=? where id=?",
                (left, pos, json.dumps(ans), json.dumps(flags), sid),
            )

            def record(item):
                key = item["id"]
                self.db.execute(
                    "insert or ignore into attempt values(?,?,?,?,?,?,?,?)",
                    (
                        sid,
                        key,
                        item["unit"],
                        item["group"],
                        ans.get(key),
                        ans.get(key) == item["answer"],
                        key in flags,
                        self.now(),
                    ),
                )

            if not timed and action == "choose":
                record(q)
            if action == "submit":
                if timed:
                    result = grade(sheet, ans, flags)
                    for item in sheet:
                        record(item)
                else:
                    result = {
                        "correct": sum(ans.get(x["id"]) == x["answer"] for x in sheet),
                        "count": len(ans),
                    }
                self.db.execute(
                    "update session set finish=?,result=? where id=? and finish is null",
                    (self.now(), json.dumps(result), sid),
                )
                self.active = None
        return self.get(sid)

    def archive_sessions(self, history):
        # Finished sheets are immutable. Include unattempted questions in mixed sessions.
        result = set()
        for row in history:
            sid = row["id"]
            if sid not in self._archive_cache:
                sheet = self.db.execute(
                    "SELECT sheet FROM session WHERE id=?", (sid,)
                ).fetchone()[0]
                self._archive_cache[sid] = any(archived(q) for q in json.loads(sheet))
            if self._archive_cache[sid]:
                result.add(sid)
        return result

    def history(self, demo):
        return self.db.execute(
            "select id,label,mode,start,result from session where demo=? and finish is not null order by id desc",
            (demo,),
        ).fetchall()

    def events(self, demo):
        return self.db.execute(
            "select a.*,s.mode from attempt a join session s on a.sid=s.id where demo=? order by a.sid,a.rowid",
            (demo,),
        ).fetchall()
