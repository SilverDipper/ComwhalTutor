import unittest
from datetime import date
from ipaddress import ip_network
from math import prod

from depth import DEPTH


class WorkedAnswers(unittest.TestCase):
    def check_value(self, unit, n, expected):
        self.assertIn(str(expected), DEPTH[unit][n - 1].solution)

    def test_representation(self):
        self.check_value("U03", 1, int("11110110", 2))
        self.check_value("U03", 2, int("101101", 2) + 3 / 4)
        self.check_value("U03", 5, f"{44100 * 16 * 2 * 60 // 8:,}")
        self.check_value("U04", 1, 6 * 5 // 2)
        self.check_value(
            "U04", 4, len(list(ip_network("192.168.1.130/26", False).hosts()))
        )

    def test_excel_examples(self):
        tables = DEPTH["U15"]
        rows = tables[2].table[1:]
        self.check_value(
            "U15",
            3,
            sum(int(v) for _, city, n, v in rows if city == "서울" and int(n) >= 5),
        )
        self.check_value(
            "U15",
            4,
            sum(
                int(v)
                for _, city, n, v in tables[3].table[1:]
                if (city == "서울" and int(n) >= 5) or (city == "부산" and int(n) < 4)
            ),
        )
        data = [[int(a), int(b)] for _, a, b, _ in tables[6].table[1:]]
        self.check_value("U15", 7, sum(map(prod, data)) // sum(a for a, _ in data))
        self.check_value(
            "U15",
            11,
            (date(2027, 3, 1) - date(2027, 2, 1)).days + date(2027, 3, 1).isoweekday(),
        )
        self.check_value(
            "U15",
            12,
            max(
                (row for row in tables[11].table[1:] if int(row[1]) <= 89),
                key=lambda row: int(row[1]),
            )[3],
        )
        rows = DEPTH["U17"][6].table[1:]
        for col, exclude in [(2, []), (2, ["수동 숨김"]), (3, ["필터 제외"])]:
            self.check_value(
                "U17", 7, sum(int(row[1]) for row in rows if row[col] not in exclude)
            )
        rows = DEPTH["U17"][7].table[1:]
        self.check_value(
            "U17",
            8,
            f"{sum(int(v) for city, item, v in rows if city == '서울' and item == 'A') / sum(int(v) for _, _, v in rows):.0%}",
        )
