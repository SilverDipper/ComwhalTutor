"""Two-state visual lessons. All coordinates use a 720 × 210 design surface."""

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class Lesson:
    title: str
    intro: str
    scenes: tuple
    extension: str
    question: str
    choices: tuple
    answer: int
    reasons: tuple
    heading: str
    example: str
    prompt: str
    steps: tuple
    points: tuple


def load_lessons():
    base = Path(__file__).with_name("content")
    lines = (base / "workshop.txt").read_text("utf-8-sig").splitlines()
    cases = (base / "worked.txt").read_text("utf-8-sig").splitlines()
    if len(cases) != 22:
        raise ValueError("예제 수 오류")
    points = {}
    for row in (base / "points.txt").read_text("utf-8-sig").splitlines():
        unit, topic, description = row.split("|")
        if not topic or not description:
            raise ValueError(unit)
        points.setdefault("U" + unit, []).append((topic, description))
    data = {}
    for i in range(0, len(lines), 6):
        head, intro, a, b, extra, quiz = lines[i : i + 6]
        key, title = head.split("|")
        number, heading, example, prompt, first, second = cases[i // 6].split("|")
        if number != key[1:] or not all(
            (title, intro, extra, heading, example, prompt, first, second, quiz)
        ):
            raise ValueError(key)
        name = "U" + key[1:]
        question, correct, *pairs = quiz.split("|")
        choices, reasons = zip(*(part.rsplit("~", 1) for part in pairs), strict=True)
        scenes = tuple(tuple(s.split("|")) for s in (a, b))
        if (
            key != f"#{i // 6 + 1:02}"
            or any(len(s) != 2 or not all(s) for s in scenes)
            or len(choices) != 4
            or len(set(choices)) != 4
            or not all(choices + reasons)
            or correct not in ("1", "2", "3", "4")
        ):
            raise ValueError(key)
        data[name] = Lesson(
            title,
            intro,
            scenes,
            extra,
            question,
            choices,
            int(correct) - 1,
            reasons,
            heading,
            example,
            prompt,
            (first, second),
            tuple(points[name]),
        )
    if len(data) != 22 or set(points) != set(data):
        raise ValueError("교재 단원 누락")
    return data


LESSONS = load_lessons()
ink = "#18364b"
teal = "#087965"
blue = "#3866bf"
gold = "#985215"
mint = "#d4f3e9"
sky = "#dfeafd"
sand = "#ffedcc"
muted = "#536b80"
line = "#cedde6"
white = "#ffffff"
bg = "#f2f7fa"


class Drawing:
    def __init__(self, p):
        self.p = p
        self.small = []

    def rect(self, x, y, w, h, color, rad=8, border=None):
        p = self.p
        p.setPen(QPen(QColor(border), 1.4) if border else Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(x, y, w, h), rad, rad)

    def text(self, x, y, w, h, s, size=17, color=ink, bold=True):
        p = self.p
        from reading import reading_font

        f = reading_font(size, bold)
        p.setFont(f)
        while p.fontMetrics().horizontalAdvance(str(s)) > w - 4 and size > 11:
            size -= 1
            f.setPixelSize(size)
            p.setFont(f)
        if size < 14:
            self.small.append(s)
        p.setPen(QColor(color))
        p.drawText(QRectF(x, y, w, h), Qt.AlignCenter, str(s))

    def stroke(self, x, y, a, b, color=muted, width=2):
        self.p.setPen(QPen(QColor(color), width))
        self.p.drawLine(QPointF(x, y), QPointF(a, b))

    def dot(self, x, y, r, color):
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(QColor(color))
        self.p.drawEllipse(QPointF(x, y), r, r)

    def arrow(self, x, y, w, reverse=False):
        end = x if reverse else x + w
        self.stroke(x, y, x + w, y, teal, 3)
        for sign in (-1, 1):
            self.stroke(end, y, end + (9 if reverse else -9), y + sign * 8, teal, 3)

    def table(self, x, y, w, rows, marks=None, h=36, header=True):
        marks = marks or {}
        for r, values in enumerate(rows):
            cw = w / len(values)
            for c, s in enumerate(values):
                fill, color = marks.get(
                    (r, c), (ink, white) if header and not r else (white, ink)
                )
                self.rect(x + c * cw, y + r * h, cw, h, fill, 1, line)
                self.text(
                    x + c * cw + 2,
                    y + r * h,
                    cw - 4,
                    h,
                    s,
                    16,
                    color,
                    not r or (r, c) in marks,
                )

    def badge(self, x, y, w, s, fill=mint, color=teal):
        self.rect(x, y, w, 36, fill)
        self.text(x, y, w, 36, s, 16, color)

    def pair(self, left, right, verb, reverse=False, icon="file"):
        for i, (title, value) in enumerate((left, right)):
            x = 34 + 404 * i
            self.rect(x, 16, 248, 178, white, 12, line)
            self.text(x, 22, 248, 30, title, 17, muted)
            a = x + 124
            color = blue if not i else teal
            if icon == "pc":
                self.rect(a - 44, 59, 88, 53, color, 5)
                self.rect(a - 38, 65, 76, 41, sky if not i else mint, 2)
                self.stroke(a, 112, a, 124, color, 5)
                self.stroke(a - 24, 125, a + 24, 125, color, 4)
            elif icon == "drive" or icon == "web" and i:
                for j in range(3):
                    self.rect(a - 42, 58 + j * 24, 84, 20, color, 5)
                    self.dot(a + 28, 68 + j * 24, 3, white)
                    self.stroke(a - 33, 68 + j * 24, a + 9, 68 + j * 24, white)
            else:
                self.rect(a - 29, 56, 58, 74, color, 5)
                for k in range(3):
                    self.stroke(
                        a - 17, 75 + k * 15, a + 17 - 6 * k, 75 + k * 15, white, 3
                    )
                if reverse and not i:
                    self.badge(a - 62, 100, 50, "↗", sand, gold)
            self.text(x + 5, 140, 238, 42, value, 18, color)
        self.arrow(300, 110, 120, not reverse if icon == "file" else reverse)
        self.text(285, 57, 150, 43, verb, 16)

    def draw(self, n, b):
        t = self.text
        box = self.rect
        grid = self.table
        tag = self.badge
        yes = (mint, teal)
        alt = (sky, blue)
        warm = (sand, gold)
        if n == 1:
            self.pair(
                ("바탕 화면", "과제.xlsx" if b else "과제 바로 가기"),
                ("공부 폴더", "과제.xlsx"),
                "사본 생성" if b else "원본 열기",
                not b,
            )

        elif n == 2:
            box(35, 15, 650, 180, white, 12, line)
            tag(55, 32, 232, "Windows 11  ·  설정", bg, ink)
            for j, s in enumerate(["Bluetooth 및 장치", "네트워크 및 인터넷"]):
                tag(55, 81 + j * 48, 232, s, *(yes if j == b else (white, muted)))
            self.stroke(309, 30, 309, 179, line)
            if b:
                for r in (27, 46, 65):
                    self.p.setPen(QPen(QColor(teal), 6))
                    self.p.drawArc(
                        QRectF(494 - r, 107 - r, 2 * r, 2 * r), 45 * 16, 90 * 16
                    )
                self.dot(494, 104, 6, teal)
            else:
                self.p.setPen(QPen(QColor(teal), 7))
                self.p.drawArc(QRectF(449, 37, 90, 90), 0, 180 * 16)
                for x in (443, 524):
                    box(x, 76, 21, 40, teal)
            t(
                328,
                131,
                330,
                38,
                "Wi-Fi   ›   네트워크 선택" if b else "장치 추가   ›   이어폰",
            )
        elif n == 3:
            self.pair(
                ("RAM   ·   작업 중", "초안 + 결론"),
                ("SSD   ·   저장된 파일", "초안 + 결론" if b else "초안"),
                "저장 완료" if b else "저장 전",
                icon="drive",
            )
            if not b:
                box(287, 103, 146, 26, bg)
                for x in range(305, 412, 19):
                    self.stroke(x, 110, x + 8, 110, line, 3)
        elif n == 4:
            self.pair(
                ("내 브라우저", "example.com"),
                ("웹 서버" if b else "DNS 서버", "웹 문서" if b else "192.0.2.10"),
                "HTTPS 요청" if b else "주소 조회",
                icon="web",
            )
            self.arrow(300, 142, 120, True)
            t(287, 149, 146, 27, "문서 응답" if b else "IP 주소", 15, teal)
        elif n == 5:
            for j, x in enumerate((188, 532)):
                box(x - 158, 10, 316, 190, white)
                t(
                    x - 150,
                    158,
                    300,
                    35,
                    "벡터   ·   곡선" if j else "비트맵   ·   16 × 16",
                    17,
                )
                scale = 9 if b else 3
                if j:
                    self.dot(x, 86, 8 * scale, teal)
                else:
                    for i in range(16):
                        for k in range(16):
                            if (i - 7.5) ** 2 + (k - 7.5) ** 2 < 64:
                                box(
                                    x + (i - 8) * scale,
                                    86 + (k - 8) * scale,
                                    scale,
                                    scale,
                                    blue,
                                    0,
                                )
        elif n == 6:
            for i, (name, score) in enumerate(
                zip(["훈련 메일", "새 메일"], [91, 87] if b else [99, 61])
            ):
                y = 35 + 71 * i
                t(15, y, 127, 42, name)
                box(150, y, 450, 42, white)
                box(150, y, 4.5 * score, 42, teal if i else blue)
                t(603, y, 94, 42, f"{score}%", 22)
            t(
                150,
                158,
                450,
                38,
                "두 점수의 차이    4%p" if b else "두 점수의 차이    38%p",
                16,
                muted,
            )
        elif n == 7:
            for i in range(50 if b else 10):
                self.dot(
                    52 + i % 10 * 35,
                    42 + i // 10 * 32 if b else 102,
                    12,
                    teal if i < 8 else "#edb152" if i < 10 else line,
                )
            for i, (s, color) in enumerate(
                [
                    ("찬성   8명", teal),
                    ("반대   2명", "#edb152"),
                    ("미응답   40명", line),
                ]
            ):
                if i == 2 and not b:
                    break
                self.dot(460, 48 + i * 39, 9, color)
                t(473, 32 + i * 39, 175, 32, s)
            t(405, 151, 282, 38, "신청자   50명" if b else "응답자   10명", 20, teal)
        elif n == 8:
            self.pair(
                ("노트북", "오늘 삭제"),
                (
                    "분리한 저장장치" if b else "온라인 폴더",
                    "어제 파일 보관" if b else "삭제 반영",
                ),
                "복구 가능" if b else "동기화",
                b,
                "drive",
            )
        elif n == 9:
            tag(49, 18, 100, "D2" if b else "B2")
            tag(160, 18, 510, "fx     =B2*C2" if b else "fx     2", white, ink)
            grid(
                49,
                70,
                621,
                [
                    ["", "A", "B", "C", "D"],
                    ["1", "품목", "수량", "단가", "금액"],
                    ["2", "라테", "2", "3,000", "6,000"],
                ],
                {(2, 4 if b else 2): yes},
                41,
            )
        elif n == 10:
            tag(36, 14, 648, "매출.csv" if b else "매출.xlsx")
            if b:
                box(36, 59, 648, 137, white)
                for i, s in enumerate(
                    ["품목,수량,단가,금액", "라테,2,3000,6000", "차,1,2000,2000"]
                ):
                    t(40, 66 + 38 * i, 640, 36, s)
            else:
                grid(
                    36,
                    60,
                    648,
                    [
                        ["품목", "수량", "단가", "금액"],
                        ["라테", "2", "3000", "6000"],
                        ["차", "1", "2000", "2000"],
                    ],
                    h=32,
                )
                tag(36, 162, 86, "1월")
                tag(126, 162, 86, "2월", white, muted)
                t(233, 162, 442, 36, "D2    =B2*C2", 16)
        elif n == 11:
            for j in range(2):
                x = 28 + j * 342
                on = b or j == 0
                grid(
                    x,
                    22,
                    322,
                    [
                        ["", "A", "B"],
                        ["1", "월별 매출" if on else "", ""],
                        ["2", "", ""],
                    ],
                    {(1, 1): yes} if on else {},
                    39,
                )
                tag(
                    x,
                    149,
                    322,
                    f"{j + 1}월    " + ("선택됨" if on else "선택 안 함"),
                    *(yes if on else (white, muted)),
                )
        elif n in (12, 13, 14, 17):
            if n == 12:
                tag(
                    52,
                    21,
                    616,
                    "키보드 입력      '0012" if b else "키보드 입력      0012",
                )
                grid(
                    52,
                    78,
                    616,
                    [
                        ["셀에 보이는 내용", "자료 종류", "글자 수  LEN"],
                        ["0012", "텍스트", "4"] if b else ["12", "숫자", "2"],
                    ],
                    {(1, 0): yes},
                    53,
                )
            if n == 13:
                tag(
                    42,
                    19,
                    636,
                    "B2   단가      3,500원" if b else "B2   단가      3,000원",
                )
                grid(
                    42,
                    70,
                    636,
                    [
                        ["붙여넣은 항목", "셀에 담긴 내용", "보이는 금액"],
                        ["수식", "=$B$2*2", "7,000" if b else "6,000"],
                        ["값", "6000", "6,000"],
                    ],
                    {(1, 2): yes, (2, 2): alt},
                    41,
                )
            if n == 14:
                grid(
                    36,
                    22,
                    648,
                    [
                        ["A2   전체 인원", "B2   신청 비율", "C2   신청 인원"],
                        ["400", "25%" if b else "0.25", "100"],
                    ],
                    {(1, 1): yes},
                    49,
                )
                tag(36, 139, 648, "=A2*B2          400  ×  0.25   =   100", sky, blue)
            if n == 17:
                grid(
                    40,
                    20,
                    390,
                    [
                        ["", "A", "B"],
                        ["1", "단가", "3,000"],
                        ["2", "잔 수", "100" if b else "60"],
                        ["3", "매출", "300,000" if b else "180,000"],
                    ],
                    {(2, 2): alt, (3, 2): yes},
                    42,
                )
                tag(455, 38, 223, "B2    변경할 셀", sky, blue)
                t(455, 83, 223, 39, "B3   =B1*B2")
                tag(455, 135, 223, "목표 달성" if b else "목표    300,000원")
        elif n == 15:
            grid(
                19,
                20,
                418,
                [
                    ["", "B", "C", "D"],
                    ["1", "수량", "100", "150"],
                    ["2", "2", "200", "300" if b else ""],
                    ["3", "3", "" if b else "300", ""],
                ],
                {
                    (2, 2): warm,
                    (2 if b else 3, 1): alt,
                    (1, 3 if b else 2): alt,
                    (2, 3) if b else (3, 2): yes,
                },
                42,
            )
            tag(453, 24, 248, "C2    =$B2*C$1", sand, gold)
            t(453, 64, 248, 38, "오른쪽으로 복사  →" if b else "아래로 복사  ↓", 16)
            tag(453, 105, 248, "D2    =$B2*D$1" if b else "C3    =$B3*C$1")
            t(
                453,
                150,
                248,
                40,
                "2  ×  150  =  300" if b else "3  ×  100  =  300",
                18,
                blue,
            )
        elif n == 16:
            t(21, 17, 265, 32, "고급 필터 조건")
            grid(
                21,
                52,
                265,
                [
                    ["지역", "점수"],
                    ["서울", "" if b else ">=70"],
                    *([["", ">=70"]] if b else []),
                ],
                {(1, 0): alt, (2 if b else 1, 1): alt},
                38,
            )
            self.arrow(299, 106, 45)
            rows = [
                ["민지", "서울", "80"],
                ["준호", "서울", "60"],
                ["수아", "부산", "90"],
                ["지우", "부산", "50"],
            ]
            grid(
                360,
                14,
                340,
                [["이름", "지역", "점수"], *rows],
                {
                    (i, j): yes if i <= (3 if b else 1) else (white, muted)
                    for i in range(1, 5)
                    for j in range(3)
                },
                36,
            )
            t(21, 170, 265, 30, "조건 통과   3명" if b else "조건 통과   1명", 16, teal)
        elif n == 18 and b:
            start = 90 * 16
            for i, (value, color) in enumerate(
                zip([20, 40, 10, 30], [blue, teal, "#e69640", "#8667ba"])
            ):
                angle = round(value * 57.6)
                self.p.setBrush(QColor(color))
                self.p.setPen(QPen(QColor(white), 2))
                self.p.drawPie(QRectF(117, 12, 186, 186), start, -angle)
                start -= angle
                if i == 2:
                    box(392, 106, 254, 38, sand, 7)
                self.dot(425, 41 + 42 * i, 8, color)
                t(445, 21 + i * 42, 180, 40, f"{i + 1}월      {value}%")
            t(391, 177, 260, 30, "3월   10 ÷ 100 = 10%", 16, gold)
        elif n in (18, 19):
            unit = "개" if n == 18 else "만 원"
            t(5, 2, 63, 25, unit, 14, muted)
            for i in range(6):
                y = 169 - i * 27
                self.stroke(65, y, 532, y, line, 1)
                t(14, y - 14, 46, 28, i * 10, 14, muted)
            if n == 18:
                px, py = 0, 0
                for i, v in enumerate([20, 40, 10, 30]):
                    x = 104 + i * 130
                    y = 169 - 2.7 * v
                    if i:
                        self.stroke(px, py, x, y, teal, 4)
                    self.dot(x, y, 7, teal)
                    t(x - 35, y - 31, 70, 25, v, 16, teal)
                    t(x - 35, 175, 70, 30, f"{i + 1}월", 15)
                    px, py = x, y
                tag(553, 48, 145, "2월 → 3월")
                t(553, 98, 145, 28, "40개 → 10개", 16, ink)
                t(553, 128, 145, 28, "75% 감소", 18, gold)
            else:
                for i, values in enumerate([(20, 30), (35, 25), (45, 35)]):
                    x = 98 + i * 159
                    t(x, 174, 100, 28, f"{i + 1}월", 15)
                    for j, v in enumerate(values):
                        color = (teal, blue)[j]
                        y = 169 - 2.7 * v
                        box(x + 52 * j, y, 45, 169 - y, color, 3)
                        if b:
                            t(x + 52 * j, y - 29, 45, 28, v, 16, color)
                tag(555, 55, 145, "서울점", teal, white)
                tag(555, 110, 145, "부산점", blue, white)
                if b:
                    t(545, 161, 165, 32, "3월 차이 10만 원", 15, ink)
        elif n == 20:
            for i in range(2):
                x = 137 + 263 * i
                box(x, 9, 182, 192, white, 4, line)
                t(
                    x,
                    15,
                    182,
                    28,
                    f"{i + 1}쪽" if b else ("오른쪽" if i else "왼쪽"),
                    15,
                    muted,
                )
                cols = list("ABCDE" if b else "E" if i else "ABCD")
                w = 151 if b else 37 * len(cols)
                grid(
                    x + 15,
                    50,
                    w,
                    [cols],
                    {(0, j): yes if v == "E" else alt for j, v in enumerate(cols)},
                    29,
                )
                for k in range(5):
                    box(x + 15, 84 + k * 18, w, 14, bg, 1)
                    if b:
                        t(
                            x + 15,
                            84 + k * 18,
                            w,
                            14,
                            f"{k + 1 + 5 * i}행",
                            14,
                            muted,
                            False,
                        )
                if not b and i:
                    t(x + 60, 97, 110, 40, "합계 열만", 15, gold)
        elif n == 21:
            rows = [
                ["메뉴", "수량", "금액"],
                ["라테", "2", "6,000"],
                ["차", "1", "2,000"],
                ["합계", "3", "8,000"],
            ]
            for j, col in enumerate("ABC"):
                t(35 + 100 * j, 2, 100, 26, col, 14, muted)
            for i in range(4):
                t(3, 31 + 37 * i, 28, 37, i + 1, 14, muted)
            grid(35, 31, 300, rows, {(i, j): yes for i in [1, 2] for j in [1, 2]}, 37)
            t(35, 181, 300, 27, "선택 범위   B2:C3", 15, teal)
            self.arrow(352, 107, 45)
            box(414, 9, 290, 192, white, 4, line)
            t(425, 17, 268, 32, "인쇄 미리 보기", 16, muted)
            grid(
                429,
                56,
                260,
                [r[1:] for r in rows[1:3]] if b else rows,
                h=32,
                header=not b,
            )
        elif n == 22:
            tag(
                27,
                18,
                280,
                "다음 주   ·   실행" if b else "이번 주   ·   기록",
                *(yes if b else warm),
            )
            grid(
                27,
                70,
                280,
                [
                    ["메뉴", "매출"],
                    ["라테", "9,000" if b else "6,000"],
                    ["차", "4,000" if b else "2,000"],
                ],
                {(0, 0): yes, (0, 1): yes},
                40,
            )
            for i, s in enumerate(
                ["단추 클릭", "첫 행 선택", "배경색과 굵기 적용"]
                if b
                else ["기록 시작", "첫 행 선택 후 서식 적용", "기록 중지"]
            ):
                y = 38 + i * 66
                if i != 2:
                    self.stroke(400, y, 400, y + 66, line, 3)
                self.dot(400, y, 17, teal)
                t(383, y - 17, 34, 34, i + 1, 16, white)
                t(428, y - 23, 251, 46, s, 16)


class Diagram(QWidget):
    def __init__(self, u):
        super().__init__()
        self.number = int(u[1:])
        self.setMinimumHeight(226)
        self.setMaximumHeight(242)
        self.setAccessibleName(LESSONS[u].title)
        self.scene = 0

    def paintEvent(self, event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.TextAntialiasing)
            scale = min(self.width() / 720, self.height() / 210)
            p.translate(
                (self.width() - 720 * scale) / 2, (self.height() - 210 * scale) / 2
            )
            p.scale(scale, scale)
            d = Drawing(p)
            d.rect(0, 0, 720, 210, bg, 12)
            d.draw(self.number, self.scene)
            self.small = d.small
        finally:
            p.end()
