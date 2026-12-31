"""Small, bounded exam experiments. No general-purpose formula evaluation."""

from decimal import ROUND_HALF_UP, Decimal
from ipaddress import ip_network

VALUES = (0, 7.5, 12, 44398, 314826)
FORMATS = ("0.00", "#.##", "#,##0,", "0.00%", "000000", "???,???")
SCORES = ((84, 86), (92, 83), (76, 81), (88, 97))
RULES = (
    "=$B2+$C2<=170",
    "=B$2+C$2<=170",
    "=$B$2+$C$2<=170",
    "=B2+C2<=170",
    "=MOD(ROW(),2)=0",
    "=MOD(COLUMN(),2)=0",
)
CHART = ((18, 22), (25, 15), (30, 19), (17, 24), (90, 80))
GAPS = (0, 150, 500)
OVERLAPS = (-100, 0, 100)


def formatted(value, index):
    x = Decimal(str(value))
    integer = int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if index == 0:
        return f"{x:.2f}"
    if index == 1:
        return f"{x:.2f}".rstrip("0").lstrip("0")
    if index == 2:
        return str(int((x / 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP)))
    if index == 3:
        return f"{x * 100:.2f}%"
    if index == 4:
        return f"{integer:06d}"
    return (f"{integer:,}" if integer else "").rjust(7)


def masks(scores, rule, limit=170):
    rows = []
    for i, (b, c) in enumerate(scores):
        ok = b + c <= limit
        first = sum(scores[0]) <= limit

        def relative(x, y):
            return "".join("1" if n <= limit else "0" for n in (x + y, y, 0))

        rows.append(
            (
                "111" if ok else "000",
                relative(*scores[0]),
                "111" if first else "000",
                relative(b, c),
                "111" if i % 2 == 0 else "000",
                "010",
            )[rule]
        )
    return rows


def network(prefix):
    return ip_network(f"192.168.1.130/{prefix}", strict=False)


def chart_data(by_rows):
    return list(zip(*CHART)) if by_rows else CHART


def series_layout(gap, overlap, count):
    step = 1 - overlap / 100
    width = 1 / (1 + (count - 1) * step + gap / 100)
    return width, step * width


def subtotal(code, mode):
    values = [10, 20, 30, 40]
    if mode == 1 and code == 109:
        values.remove(20)
    if mode == 2 and code:
        values.remove(30)
    return sum(values)


# Unit, title, task, control captions, available settings, initial positions.
LABS = {
    "bits": (
        "U03",
        "부호 비트와 2의 보수",
        "8비트로 246을 나타내세요. 같은 비트열을 2의 보수로 읽으면 −10이 됩니다.",
        ("상위 4비트", "하위 4비트"),
        ([f"{i:04b}" for i in range(16)], [f"{i:04b}" for i in range(16)]),
        (8, 1),
    ),
    "net": (
        "U04",
        "서브넷 경계 찾기",
        "주소 192.168.1.130을 포함하면서 60대의 PC에 주소를 줄 수 있는 가장 작은 서브넷을 찾으세요.",
        ("접두사 길이",),
        ([f"/{i}" for i in range(24, 31)],),
        (0,),
    ),
    "format": (
        "U14",
        "숫자와 표시 형식",
        "44398에 천 단위 구분 기호를 넣고 숫자 앞에 공백 한 칸을 남기세요.",
        ("입력값", "표시 형식"),
        ([str(x) for x in VALUES], FORMATS),
        (3, 4),
    ),
    "rule": (
        "U14",
        "조건부 서식의 적용 범위",
        "두 과목의 합이 170점 이하인 학생을 찾으세요. 이름과 두 점수에 모두 색이 들어가야 합니다.",
        ("첫 학생의 B열 점수", "A2 기준 수식"),
        (["84", "85", "90", "70"], RULES),
        (0, 3),
    ),
    "rank": (
        "U15",
        "RANK.EQ와 동점",
        "내림차순에서 80점인 두 명을 공동 2위로 만들고 마지막 학생의 순위를 확인하세요.",
        ("두 번째 학생", "순서 인수"),
        (["85", "80", "75", "70"], ["0  내림차순", "1  오름차순"]),
        (0, 1),
    ),
    "subtotal": (
        "U17",
        "SUBTOTAL과 행 숨김",
        "3행을 직접 숨기고 화면에 남은 세 값만 더해 80을 만드세요.",
        ("행 상태", "집계 방식"),
        (
            ["모두 표시", "3행 수동 숨김", "30을 필터로 제외"],
            ["SUM", "SUBTOTAL  9", "SUBTOTAL  109"],
        ),
        (0, 0),
    ),
    "axis": (
        "U18",
        "차트의 행과 열 바꾸기",
        "가로축에 1반부터 합계까지 다섯 항목을 놓고 남·여 두 계열로 비교하세요.",
        ("계열 기준",),
        (["열을 계열로", "행을 계열로"],),
        (1,),
    ),
    "gap": (
        "U19",
        "막대 간격과 계열 겹치기",
        "항목 사이 간격을 가장 넓히고 같은 항목 안의 막대는 서로 맞닿게 하세요.",
        ("간격 너비", "계열 겹치기"),
        (["0%", "150%", "500%"], ["−100%", "0%", "100%"]),
        (1, 0),
    ),
}


def evaluate(key, a, b=0):
    if key == "bits":
        n = 16 * a + b
        signed = n - 256 if n >= 128 else n
        return (
            [list("76543210"), list(f"{n:08b}")],
            {},
            f"부호 없음   {n}      /      2의 보수   {signed}",
            (
                "최상위 비트가 1입니다. 부호 없는 값에서 256을 빼면 됩니다."
                if n >= 128
                else "맨 앞이 0이면 부호 없이 읽어도, 2의 보수로 읽어도 같은 값입니다."
            ),
            n == 246,
        )
    if key == "net":
        n = network(24 + a)
        return (
            [
                ["네트워크", "첫 호스트", "마지막 호스트", "브로드캐스트"],
                [str(n[0]), str(n[1]), str(n[-2]), str(n[-1])],
            ],
            {},
            f"서브넷 마스크   {n.netmask}      /      사용 가능   {n.num_addresses - 2}개",
            f"호스트 비트가 {8 - a}개이므로 주소는 총 {n.num_addresses}개입니다. 양 끝 주소 두 개를 제외합니다.",
            a == 2,
        )
    if key == "format":
        v = VALUES[a]
        text = formatted(v, b)
        return (
            [
                ["저장값", "표시 형식", "화면 표시", "이 값에 1을 더하면"],
                [str(v), FORMATS[b], text.replace(" ", "□"), str(v + 1)],
            ],
            {(1, 2)},
            f"표시 결과   {text.replace(' ', '□')}   ·   □는 공백 한 칸입니다.",
            (
                "소수 둘째 자리까지 0을 채웁니다.",
                "불필요한 0은 생략합니다. 소수점 기호는 남습니다.",
                "맨 끝에 쉼표를 붙이면 원래 값을 1,000으로 나눠 표시합니다. 반올림은 화면에만 적용됩니다.",
                "화면에서는 100배 한 값에 %가 붙습니다.",
                "비어 있는 정수 자리에 0을 채웁니다.",
                "물음표는 부족한 숫자 자리를 공백으로 남깁니다. 천 단위 구분 기호 자리도 확인하세요.",
            )[b],
            (a, b) == (3, 5),
        )
    if key == "rule":
        scores = [(int(LABS[key][4][0][a]), 86), *SCORES[1:]]
        mask = masks(scores, b)
        marks = {
            (i + 1, j + 1)
            for i, line in enumerate(mask)
            for j, x in enumerate(line)
            if x == "1"
        }
        return (
            [["행", "A  이름", "B  필기", "C  실기"]]
            + [
                [str(i + 2), name, str(x), str(y)]
                for i, ((x, y), name) in enumerate(zip(scores, "가나다라"))
            ],
            marks,
            f"행별 합계    {'   ·   '.join(str(x + y) for x, y in scores)}       /       강조 {len(marks)}칸",
            (
                "B열과 C열을 고정하면 이름 칸에서도 점수 칸에서도 같은 두 점수를 더합니다.",
                "2행을 고정한 탓에 아래로 내려가도 첫 학생의 점수를 봅니다. 옆으로 가면 더하는 열까지 달라집니다.",
                "행과 열을 모두 고정해서 첫 학생의 합계에 따라 표 전체가 한꺼번에 바뀝니다.",
                "B열에서는 C열과 빈 D열을 더합니다. C열에서는 빈칸 두 개를 더해 0이 되므로 점수와 상관없이 색이 들어갑니다.",
                "합계와 관계없이 짝수 행이 선택됩니다.",
                "열 번호가 짝수인 B열만 선택됩니다.",
            )[b],
            b == 0,
        )
    if key == "rank":
        values = [90, int(LABS[key][4][0][a]), 80, 70]
        ranks = [sorted(values, reverse=not b).index(x) + 1 for x in values]
        return (
            [["행", "B  점수", "C  순위"]]
            + [[str(i + 2), str(x), str(ranks[i])] for i, x in enumerate(values)],
            {(i + 1, 2) for i, x in enumerate(values) if values.count(x) > 1},
            f"=RANK.EQ(B2, $B$2:$B$5, {b})",
            f"마지막 학생은 {ranks[-1]}위입니다. 공동 2위가 두 명이면 그다음 학생은 4위입니다.",
            (a, b) == (1, 0),
        )
    if key == "subtotal":
        code = [0, 9, 109][b]
        hidden = [-1, 3, 4][a]
        skip = hidden if code == 109 or (a == 2 and code) else -1
        form = f"SUBTOTAL({code},B2:B5)" if code else "SUM(B2:B5)"
        return (
            [["행", "B  값", "화면 상태", "계산"]]
            + [
                [
                    str(i),
                    str(10 * (i - 1)),
                    "숨김" if i == hidden else "표시",
                    "제외" if i == skip else "포함",
                ]
                for i in range(2, 6)
            ],
            {(i - 1, 3) for i in range(2, 6) if i != skip},
            f"={form}    →    {subtotal(code, a)}",
            (
                "SUM은 숨긴 값도 더합니다.",
                "9를 쓰면 직접 숨긴 행은 더하고 필터로 걸러 낸 행만 뺍니다.",
                "109는 직접 숨긴 행과 필터에서 빠진 행을 모두 제외합니다.",
            )[b],
            (a, b) == (1, 2),
        )
    by_rows = key == "axis" and a == 1
    data = chart_data(by_rows)
    return (
        [],
        set(),
        f"계열 {len(data[0])}개     /     가로축 항목 {len(data)}개",
        (
            "행과 열을 바꾸면 범례와 가로축의 역할이 서로 바뀝니다. 맨 끝 합계도 원본 범위에 포함했습니다."
            if key == "axis"
            else "간격 너비는 항목 사이의 여백입니다. 계열 겹치기가 100%이면 앞 막대가 뒤 막대를 가릴 수 있습니다."
        ),
        a == 0 if key == "axis" else (a, b) == (2, 1),
    )
