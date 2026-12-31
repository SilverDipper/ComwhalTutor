"""Reconcile imported rows, snapshots, alternative orderings and authored examples."""

import json
import sqlite3
from collections import Counter, defaultdict

from engine import BOOK, TERM_NOTES, UNITS, P, archived, content, validate
from tools.review import compact, signature


def check():
    assert set(TERM_NOTES) == {key for _, _, terms in BOOK.values() for key in terms}
    all_rows = validate(content())
    personal = [q for q in all_rows.values() if q["kind"] != "데모"]
    external = {q["id"]: q for q in personal if q.get("round")}
    groups = defaultdict(list)
    notes = json.loads((P / "review.json").read_text("utf8"))
    codes = Counter()
    examples = {
        "비트 조합": str(2**8),
        "이미지 용량": str(1024 * 1024 * 24 // 8 // 2**20),
        "일반화": "별도 검증 자료에서 여러 모델을 비교한다",
        "사실 검증": "논문 원문에서 저자·발행 정보와 실제 결론을 확인한다",
        "혼합 참조": "=$A5*D$1",
        "평균과 빈 셀": f"{(2 + 0 + 8) / 3:.2f}",
        "조건부 합계와 개수": str(60 + 70 + 90 - 1),
        "논리 함수와 반올림": "8",
        "문자열 추출": "COMWHAL"[2:5] + "2027"[-2:],
        "조건부 서식": "=$C2<60",
        "고급 필터": "같은 행에 서울과 >=70",
        "목표값 찾기": "수식 셀 B3, 변경 셀 B2",
    }
    for k, q in all_rows.items():
        assert (
            q["detail"].strip()
            and q["detail"] != "분류 확인 필요"
            and not q.get("unclassified")
        ), k
        assert q.get("feedback") or q.get("comment", "").strip(), k
        if q.get("feedback"):
            assert len(set(q["feedback"])) == 4, k
        answer = q["options"][q["ids"].index(q["answer"])]
        if k in external:
            groups[q["group"]].append(q)
            assert q["compat"] and q["caution"], k
            if k in notes:
                assert (
                    notes[k]["signature"] == signature(q)
                    and notes[k]["feedback"] == q["feedback"]
                ), k
            if q.get("disputed"):
                assert q.get("feedback"), k
        elif q["kind"] == "자체 제작":
            if q["difficulty"] == "기초":
                assert (
                    answer == q["detail"] and BOOK[q["unit"]][2][answer] in q["stem"]
                ), k
                assert all(
                    TERM_NOTES[opt] == note
                    for opt, note in zip(q["options"], q["feedback"])
                ), k
            else:
                assert examples.pop(q["detail"]) == answer, k
        codes[q["kind"]] += 1
    assert not examples and set(UNITS) == {q["unit"] for q in personal}
    reordered = 0
    for rows in groups.values():
        assert len({(q["unit"], q["detail"]) for q in rows}) == 1, rows[0]["id"]
        if len({q["answer"] for q in rows}) > 1:
            reordered += 1
            answers = {compact(q["options"][int(q["answer"]) - 1]) for q in rows}
            assert (
                len(answers) == 1
                and "" not in answers
                and not any(q.get("pdf") or any(q.get("pics", [])) for q in rows)
            ), rows[0]["id"]
    study = [q for q in personal if not archived(q)]
    queue = {
        label: [q["id"] for q in study if q.get("compat") == label]
        for label in ("정답 주의", "범위 재확인", "구버전", "버전 주의")
    }
    missing = [q["id"] for q in study if not q.get("feedback")]
    (P / "study_review.json").write_text(
        json.dumps(
            {"보기별 해설 누락": missing, **queue}, ensure_ascii=False, indent=1
        ),
        "utf8",
    )
    report = {
        "study": len(study),
        "archive": len(personal) - len(study),
        "study_missing": len(missing),
        "study_review": {k: len(v) for k, v in queue.items()},
        "counts": codes,
        "personal": len(personal),
        "groups": len(groups),
        "reordered": reordered,
        "topics": len({(q["unit"], q["detail"]) for q in personal}),
        "compatibility": Counter(q["compat"] for q in external.values()),
        "option_notes": sum("feedback" in q for q in personal),
        "reference_only": sum("feedback" not in q for q in personal),
    }
    path = P / "v04.sqlite3"
    if path.exists():
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        old = {
            k: json.loads(data) for k, data in db.execute("select id,payload from bank")
        }
        db.close()
        for k, q in old.items():
            assert signature(q) == signature(external[k]), k
        report.update(
            matched=len(old),
            filled=sum(
                not q.get("comment")
                and not q.get("feedback")
                and "feedback" in external[k]
                for k, q in old.items()
            ),
            additional=sum(
                bool(q.get("comment")) and "feedback" in external[k]
                for k, q in old.items()
            ),
        )
    print(report)
    (P / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), "utf8"
    )


if __name__ == "__main__":
    check()
