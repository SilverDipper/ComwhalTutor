"""Generate private Excel fixtures and verify an isolated Excel run."""

import hashlib
import json
import math
import re
import sys
from datetime import date

from depth import DEPTH
from engine import P, content, validate


def column(col, start, vals):
    return {f"{col}{i}": v for i, v in enumerate(vals, start) if v is not None}


def table(cols, start, rows):
    return {
        f"{col}{i}": v
        for i, row in enumerate(rows, start)
        for col, v in zip(cols, row, strict=True)
        if v is not None
    }


def fixtures(bank):
    cases = []

    def add(key, f, want, data=None, **kwargs):
        cases.append(dict(id=key, formula=f, data=data or {}, expected=want, **kwargs))

    def series(key, data, pairs, **kwargs):
        for i, (f, want) in enumerate(pairs, 1):
            add(f"{key}/{i}", "=" + f, want, data, **kwargs)

    def lesson(n):
        return DEPTH["U15"][n - 1].table[1:]

    def parsed(n, cols):
        return {
            c + row[0]: int(v) if v.isdigit() else v
            for row in lesson(n)
            for c, v in zip(cols, row[1:])
        }

    series(
        "교재/연산",
        {"A1": 2, "B1": 5},
        [("-2^2", 4), ("-(2^2)", -4), ("A1+B1*2^2", 22), ("(A1+B1)*2^2", 28)],
    )
    series(
        "교재/빈칸",
        {"A1": 0, "A2": 8, "A3": "4", "A5": '=""'},
        [
            (f"{fn}(A1:A5)", v)
            for fn, v in zip(["COUNT", "COUNTA", "COUNTBLANK", "AVERAGE"], [2, 4, 2])
        ]
        + [('COUNT("4",TRUE)', 2)],
    )
    series(
        "교재/논리값",
        {"A1": 8, "A2": "=TRUE()", "A3": "미정"},
        [("AVERAGE(A1:A4)", 8), ("AVERAGEA(A1:A4)", 3)],
    )
    series(
        "교재/조건",
        dict(parsed(3, "ABC"), E2=5),
        [
            ('SUMIFS(C2:C5,A2:A5,"서울",B2:B5,">="&E2)', 520),
            ('SUMIF(B2:B5,">=5",C2:C5)', 670),
            ('COUNTIF(B2:B5,">5")', 1),
        ],
    )
    db = dict(
        parsed(4, "ABC"),
        A1="지역",
        B1="수량",
        C1="금액",
        E1="지역",
        F1="수량",
        E2="서울",
        F3=">=5",
    )
    series("교재/조건행", db, [('DSUM(A1:C5,"금액",E1:F3)', 450)])
    series(
        "교재/조건열",
        dict(db, F2=">=5", E3="부산", F3="<4"),
        [('DSUM(A1:C5,"금액",E1:F3)', 240), ("DAVERAGE(A1:C5,3,E1:F3)", 120)],
    )
    series(
        "교재/판정",
        parsed(5, "BCD"),
        [
            (f'IF(AND(B{i}>=60,OR(C{i}>=80,D{i}="Y")),"통과","보류")', v)
            for i, v in enumerate(["통과", "보류", "보류", "통과"], 2)
        ]
        + [('IF(NOT(OR(B2<60,C2<80)),"통과","보류")', "보류")],
    )
    series(
        "교재/수학",
        parsed(7, "BC"),
        [
            ("INT(-2.7)+TRUNC(-2.7)+MOD(-7,3)", -3),
            ("ROUNDUP(-12.31,1)", -12.4),
            ("ROUNDDOWN(-12.31,1)", -12.3),
            ("ODD(-4)", -5),
            ("EVEN(-3)", -4),
            ("SUMPRODUCT(B2:B4,C2:C4)/SUM(B2:B4)", 510),
            ("ROUND(PI()*3^2,2)", 28.27),
        ],
    )
    series(
        "교재/순위",
        {r[0]: int(r[1]) for r in lesson(8)},
        [(f"RANK.EQ(B{i},$B$2:$B$5,0)", v) for i, v in enumerate([1, 2, 2, 4], 2)]
        + [
            ("LARGE(B2:B5,3)", 80),
            ("MAX(B2:B5)-MIN(B2:B5)", 20),
            ("RANK.EQ(70,B2:B5,1)", 1),
        ],
    )
    series(
        "교재/문자",
        {"A2": "Ab-731", "B2": 87},
        [
            ('MID(A2,FIND("-",A2)+1,2)&RIGHT(A2,1)', "731"),
            ("LEFT(RIGHT(A2,3),2)+1", 74),
            ('REPT("■",INT(B2/20))&REPT("□",5-INT(B2/20))', "■■■■□"),
            ('LOWER(LEFT(PROPER("seoul station"),5))', "seoul"),
        ],
    )
    for i, r in enumerate(lesson(9) + lesson(10)):
        add(
            f"교재/편집/{i}",
            "=" + r[1],
            int(r[2]) if r[1].startswith(("SEARCH", "FIND")) else r[2],
            {"A1": r[0], "A2": r[0]},
        )
    series(
        "교재/날짜",
        {},
        [
            ("DAY(DATE(2027,3,0))+WEEKDAY(DATE(2027,3,1),2)", 29),
            ("DAYS(DATE(2024,3,1),DATE(2024,2,28))", 2),
            ("DAYS(DATE(2027,3,1),DATE(2027,2,28))", 1),
        ]
        + [
            (f, (date.fromisoformat(v) - date(1899, 12, 30)).days)
            for f, v in lesson(11)
        ],
    )
    data = parsed(12, "BC")
    for c, (i, v) in zip("BCDE", enumerate([0, 0.05, 0.1, 0.2], 2)):
        data.update({f"D{i}": v, c + "8": data[f"B{i}"], c + "9": data[f"C{i}"]})
    series(
        "교재/찾기",
        data,
        [
            ("VLOOKUP(89,B2:D5,3,TRUE)", 0.1),
            ("VLOOKUP(89,B2:D5,2,FALSE)", "#N/A"),
            ("HLOOKUP(75,B8:E9,2,FALSE)", "B"),
            ("LOOKUP(89,B8:E8,B9:E9)", "B"),
        ],
    )
    series(
        "교재/위치",
        parsed(13, "ABC"),
        [
            ('INDEX(B3:C5,MATCH("K2",A3:A5,0),2)', 15),
            ("INDEX(B3:C5,ROW(A2),COLUMN(A1))", 900),
        ],
    )
    series(
        "교재/금융",
        {"A1": 0, "A2": 5},
        [
            ("-PMT(6%/12,2*12,2400000)", 12000 / (1 - 1.005**-24)),
            ("IFERROR(A2/A1,0)", 0),
            ("IFERROR(A1/A2,9)", 0),
        ],
    )
    for mode, vals in [
        ("manual", [100, 80, 25, 80 / 3]),
        ("only", [70, 70, 70 / 3, 70 / 3]),
        ("both", [50, 50, 25, 25]),
    ]:
        series(
            "교재/필터/" + mode,
            column("B", 1, ["값", 10, 20, 30, 40]),
            [("SUM(B2:B5)", 100)]
            + [(f"SUBTOTAL({fn},B2:B5)", v) for fn, v in zip([9, 109, 1, 101], vals)],
            filter=mode,
        )
    series(
        "교재/필드",
        dict(
            table(
                "ABC",
                1,
                [
                    ["사번", "담당", "실적"],
                    [11, "김", 80],
                    [12, "최", 65],
                    [13, "박", 90],
                    [14, None, 70],
                ],
            ),
            E1="실적",
            E2=">=70",
        ),
        [
            (f"{fn}(A1:C5,{j},E1:E2)", v)
            for fn, j, v in [
                ("DCOUNT", 2, 0),
                ("DCOUNTA", 2, 2),
                ("DCOUNT", 3, 3),
                ("DCOUNT", 1, 3),
            ]
        ],
    )
    series(
        "교재/집계",
        {"A1": 1, "A2": 3, "B1": 2, "B2": 4},
        [
            ("SUM(A1:A2,B1:B2)", 10),
            ("SUMPRODUCT(A1:A2,B1:B2)", 14),
            ("A1+B1", 3),
            ("A2+B2", 7),
        ],
    )
    series(
        "교재/공백",
        {"A2": "AB CD EF"},
        [
            ("MID(A2,3,3)", " CD"),
            ("LEN(MID(A2,3,3))", 3),
            ("LEN(TRIM(MID(A2,3,3)))", 2),
            ("RIGHT(LEFT(A2,6),3)", "CD "),
        ],
    )
    for n, vals in {
        26: [2, 4, 6],
        27: [2, 4, 6],
        28: [5, "사과", 7],
        29: [],
        30: [5, "사과", 7],
        46: [5, 10, 15, 20],
    }.items():
        q = bank[f"demo-q0{n}"]
        ans = q["options"][q["ids"].index(q["answer"])]
        add(
            q["id"],
            re.search(r"=[A-Z]+\(.*?\)", q["stem"])[0],
            int(ans) if ans.isdigit() else ans,
            {"B2": 70} if n == 29 else column("A", 1, vals),
        )
    for n, block in [(22, "C2:C3"), (24, "D4:E4"), (25, "B2:C3"), (45, "C3:E5")]:
        q = bank[f"demo-q0{n}"]
        add(
            q["id"],
            re.search(r"=[A-Z0-9$+*]+", q["stem"])[0],
            q["options"][q["ids"].index(q["answer"])],
            copy=block,
        )
    add("demo-q047/2", "=$B2>100", False, {"B2": 80})
    add("demo-q047/3", "=$B3>100", True, {"B3": 110})
    for q in bank.values():
        if (
            q["unit"] == "U15"
            and q["kind"] == "자체 제작"
            and q["difficulty"] != "기초"
        ):
            f = q["stem"].split("= ", 1)[0]
            f = (
                f[f.index("=") :]
                .split("을 E5")[0]
                .split("는 소수")[0]
                .split("의 값")[0]
                .split("의 결과")[0]
            )
            if f.startswith("=$"):
                add(q["id"], f, "=$A5*D$1", copy="C3:E5")
            elif f.startswith("=AVERAGE"):
                add(q["id"], f, 10 / 3, column("A", 1, [2, 0, None, "가", 8]))
            elif f.startswith("=SUMIF"):
                add(q["id"], f, 219, column("A", 1, [55, 60, 70, 90]))
            elif f.startswith("=IF"):
                add(q["id"], f, 8, {"A1": 75})
            else:
                add(q["id"], f, "MWH27")
    for i, (_, price, qty, profit) in enumerate(DEPTH["U17"][4].table[1:]):
        add(
            f"교재/시나리오/{i}",
            "=(B2-60)*C2",
            int(profit),
            {"B2": int(price), "C2": int(qty)},
        )
    for j, (price, qty, profit) in enumerate(
        [(5000, 50, 60000), (5000, 100, 160000), (7000, 50, 160000)]
    ):
        add(
            f"교재/목표/{j}",
            "=(B1-B2)*B3-B4",
            profit,
            {"B1": price, "B2": 3000, "B3": qty, "B4": 40000},
        )
    for row in DEPTH["U17"][1].table[2:]:
        add(
            "교재/한변수/" + row[0],
            "=B1*B2",
            int(row[2]),
            {"B1": 200, "B2": int(row[1])},
        )
    grid = DEPTH["U17"][2].table
    for row in grid[1:]:
        for price, v in zip(grid[0][1:], row[1:]):
            add(
                "교재/두변수/" + row[0] + "/" + price,
                "=B1*B2",
                int(v),
                {"B1": int(price), "B2": int(row[0])},
            )
    add("교재/시트", "=SUM(First:Last!B2)", 65, threeD=True)
    private = P / "excel_tables.json"
    if private.exists():
        for item in json.loads(private.read_text("utf-8-sig")):
            q = bank[item["id"]]
            from tools.review import signature

            if signature(q) != item["signature"]:
                raise ValueError(item["id"])
            cases.extend(item["cases"])
    if len({c["id"] for c in cases}) != len(cases):
        raise ValueError("duplicate id")
    return cases


def check(cases, run):
    if len(cases) != len(run["results"]):
        raise ValueError("count mismatch")
    failed = []
    for c, r in zip(cases, run["results"], strict=True):
        want = c["expected"]
        got = r["display"] if c.get("copy") or str(want).startswith("#") else r["value"]
        ok = (
            type(want) in (int, float)
            and type(got) in (int, float)
            and math.isclose(got, want, abs_tol=1e-10)
            or type(want) == type(got)
            and got == want
        )
        if r["error"] or r["id"] != c["id"] or not ok:
            failed.append((c["id"], want, got, r["error"]))
    return failed


def write_evidence(run):
    source = P / "excel_tables.json"
    if not source.exists():
        return
    evidence = {
        item["id"]: {
            "signature": item["signature"],
            "count": len(item["cases"]),
            "version": run["version"],
        }
        for item in json.loads(source.read_text("utf-8-sig"))
    }
    tmp = P / "excel_evidence.tmp"
    tmp.write_text(json.dumps(evidence, ensure_ascii=False, indent=1), "utf8")
    tmp.replace(P / "excel_evidence.json")


if __name__ == "__main__":
    cases = fixtures(validate(content()))
    payload = json.dumps(cases, ensure_ascii=False, indent=1).encode()
    if sys.argv[1:] == ["--check"]:
        run = json.loads((P / "excel_results.json").read_text("utf-8-sig"))
        if run["hash"].lower() != hashlib.sha256(payload).hexdigest():
            raise ValueError("stale run")
        errors = check(cases, run)
        print(run["version"], len(cases), "failed", len(errors))
        for e in errors:
            print(e)
        if not errors:
            write_evidence(run)
        sys.exit(bool(errors))
    P.mkdir(parents=True, exist_ok=True)
    (P / "cases.json").write_bytes(payload)
    print(len(cases))
