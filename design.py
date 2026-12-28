"""Shared PySide design primitives for the navigation shell and study home."""

from dataclasses import dataclass
from functools import lru_cache

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


@dataclass(frozen=True)
class Palette:
    canvas: str = "#F5F6F3"
    sidebar: str = "#FCFCFA"
    surface: str = "#FFFFFF"
    ink: str = "#242C28"
    muted: str = "#59665F"
    subtle: str = "#F8F9F6"
    border: str = "#E0E4DF"
    control: str = "#CBD3CC"
    accent: str = "#24654D"
    hover: str = "#1B503D"
    selected: str = "#E8F0E9"
    focus: str = "#58866E"
    track: str = "#E5E9E5"
    disabled: str = "#818B84"
    warning: str = "#884F18"
    warning_bg: str = "#FFF4DC"


FOREST = Palette()
VERSION = "0.12"
UNIT = 4
RADIUS = 6
TYPE = {
    "page": (29, 700),
    "heading": (23, 700),
    "section": (18, 700),
    "brand": (18, 800),
    "metric": (27, 700),
    "empty": (22, 600),
    "body": (15, 500),
    "subject": (15, 700),
    "small": (14, 500),
    "caption": (13, 600),
    "meta": (12, 600),
    "tag": (11, 600),
}

# All icons use the same 24-unit grid and stroke. No symbol fonts or online assets.
PATHS = {
    "home": "M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z",
    "book": "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
    "bank": "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    "calendar": "M4 5h16a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1ZM7 3v4M17 3v4M3 10h18M7 14h2m3 0h2m-7 3h2",
    "exam": "M9 5H5v16h14V5h-4M9 3h6v4H9zM8.5 14l2.5 2.5 5-6",
    "review": "M5 3h14v18l-7-4-7 4ZM9 10l2 2 4-4",
    "analysis": "M3 3v18h18M8 16v-5m5 5V5m5 11V8",
    "settings": "M3 6h6m4 0h8M3 12h12m4 0h2M3 18h3m4 0h11M9 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0M15 12a2 2 0 1 0 4 0 2 2 0 1 0-4 0M6 18a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
    "computer": "M3 4h18v13H3zM12 17v4m-4 0h8",
    "spreadsheet": "M3 4h18v16H3zM3 9h18M3 14.5h18M9 9v11M15 9v11",
    "arrow": "M4 12h16m-6-6 6 6-6 6",
    "chevron": "M9 6l6 6-6 6",
    "user": "M12 3a4 4 0 1 0 0 8 4 4 0 1 0 0-8ZM4 21v-2q0-5 8-5t8 5v2",
}


@lru_cache(maxsize=64)
def vector(name, size, color, p=FOREST, gap=0):
    if name == "brand":
        body = f'<rect width="24" height="24" rx="5" fill="{p.accent}"/>' + "".join(
            f'<rect x="{x}" y="{y}" width="5" height="5" rx="0.8" fill="{p.surface}" opacity="{opacity}"/>'
            for x, y, opacity in [(6, 6, 1), (13, 6, 1), (6, 13, 1), (13, 13, 0.5)]
        )
    elif name == "folder":
        body = f"""
        <g transform="translate(1 2)" stroke-linejoin="round">
        <g transform="rotate(-9 10 12)" stroke="{p.focus}" stroke-width=".32">
        <path d="M1 7V5.5Q1 5 2 5h6l2 2h8q1 0 1 1v10H1Z" fill="{p.selected}"/>
        <rect x="1" y="8" width="18" height="11" rx="1" fill="{p.selected}"/>
        </g>
        <g transform="rotate(8 15 10)">
        <rect x="9" y="1" width="12" height="16" rx="1" fill="{p.surface}" stroke="{p.focus}" stroke-width=".32"/>
        <path d="M11.5 4h4M11.5 6.6h7M11.5 9h7M11.5 11.4h4" stroke="{p.focus}" stroke-width=".55" stroke-linecap="round"/>
        <circle cx="19" cy="15" r="3" fill="{p.accent}"/>
        <path d="M17.7 15l.9.9 1.8-1.9" fill="none" stroke="{p.surface}" stroke-width=".52" stroke-linecap="round"/>
        </g></g>"""
    else:
        body = f'<path d="{PATHS[name]}" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
    svg = QSvgRenderer(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{body}</svg>'.encode()
    )
    pix = QPixmap((size + gap) * 3, size * 3)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    svg.render(painter, QRectF(0, 0, size * 3, size * 3))
    painter.end()
    pix.setDevicePixelRatio(3)
    return pix


def icon(name, size, color):
    w = QLabel()
    w.setPixmap(vector(name, size, color))
    w.setFixedSize(size, size)
    return w


def box(parent, horizontal=False, name="", pad=0, gap=0, stretch=0):
    w = QFrame()
    w.setObjectName(name)
    layout = (QHBoxLayout if horizontal else QVBoxLayout)(w)
    margins = (pad,) * 4 if isinstance(pad, int) else pad
    layout.setContentsMargins(*margins)
    layout.setSpacing(gap)
    parent.addWidget(w, stretch)
    return layout


def text(parent, value, role="body", color=None, wrap=False, stretch=0):
    label = QLabel(str(value))
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(wrap)
    size, weight = TYPE[role]
    label.setStyleSheet(
        f"font-size:{size}px;font-weight:{weight};color:{color or FOREST.ink};"
    )
    parent.addWidget(label, stretch)
    return label


def action(parent, caption, slot, kind="secondary", glyph=None):
    btn = QPushButton(caption)
    btn.setObjectName(kind)
    btn.setCursor(Qt.PointingHandCursor)
    if glyph:
        color = {
            "lead": FOREST.surface,
            "current": FOREST.accent,
            "link": FOREST.accent,
            "nav": FOREST.muted,
        }.get(kind, FOREST.ink)
        size = 18 if kind in ("nav", "current") else 16
        gap = 6 if kind in ("nav", "current") else 0
        btn.setIcon(QIcon(vector(glyph, size, color, gap=gap)))
        btn.setIconSize(QSize(size + gap, size))
    if slot is not None:
        btn.clicked.connect(lambda checked=False: slot())
    parent.addWidget(btn)
    return btn


def styles(p=FOREST):
    return f"""
    QWidget#side {{background:{p.sidebar}; border-right:1px solid {p.border};}}
    QWidget#studyHome, QScrollArea#homeScroll {{background:{p.canvas};border:0;}}
    QFrame#homeBar {{background:{p.surface};border-bottom:1px solid {p.border};}}
    QFrame#sheet {{background:{p.surface};border:1px solid {p.border};border-radius:{RADIUS + 1}px;}}
    QFrame#aside {{background:{p.subtle};border-left:1px solid {p.border};border-top-right-radius:{RADIUS}px;border-bottom-right-radius:{RADIUS}px;}}
    QFrame#tableHead {{background:{p.subtle};border-top-left-radius:{RADIUS}px;border-top-right-radius:{RADIUS}px;}}
    QFrame#rowLine {{border-top:1px solid {p.border};}}
    QFrame#divider {{background:{p.border};}}
    QFrame#subjectIcon {{background:{p.subtle};border:1px solid {p.border};border-radius:{RADIUS - 1}px;}}
    QFrame#stripe {{background:{p.accent};border-radius:1px;}}
    QFrame#online {{background:{p.accent};border-radius:3px;}}
    QPushButton#nav,QPushButton#current {{text-align:left;padding:{2 * UNIT}px {3 * UNIT}px;border-radius:{RADIUS - 1}px;border:1px solid transparent;background:transparent;color:{p.muted};font-weight:500;}}
    QPushButton#nav:hover {{background:{p.selected};color:{p.ink};}}
    QPushButton#current {{background:{p.selected};color:{p.accent};font-weight:700;border-left:3px solid {p.accent};padding-left:10px;border-top-left-radius:1px;border-bottom-left-radius:1px;}}
    QPushButton#lead,QPushButton#secondary,QPushButton#mode,QPushButton#link {{
       padding:9px 15px;font-size:14px;font-weight:600;color:{p.ink};background:{p.surface};border:1px solid {p.control};border-radius:{RADIUS - 1}px;}}
    QPushButton#lead {{background:{p.accent};color:{p.surface};border-color:{p.accent};font-weight:700;}}
    QPushButton#lead:hover {{background:{p.hover};}}
    QPushButton#mode {{padding:7px 12px;font-size:13px;}}
    QPushButton#mode::menu-indicator {{image:none;width:0px;}}
    QMenu#recordMenu {{background:{p.surface};color:{p.ink};border:1px solid {p.border};padding:4px;}}
    QMenu#recordMenu::item {{padding:8px 26px;}}
    QMenu#recordMenu::item:selected {{background:{p.selected};color:{p.accent};}}
    QMenu#recordMenu::item:disabled {{color:{p.muted};}}
    QPushButton#mode[demo="true"] {{background:{p.warning_bg};color:{p.warning};}}
    QPushButton#link {{color:{p.accent};padding:6px 5px;font-size:13px;border-color:transparent;}}
    QPushButton#link[inline="true"] {{background:transparent;padding:3px 4px;}}
    QPushButton#secondary:hover,QPushButton#mode:hover,QPushButton#link:hover {{background:{p.selected};border-color:{p.focus};}}
    QFrame#side QPushButton:focus,QWidget#studyHome QPushButton:focus,QFrame#homeBar QPushButton:focus {{border:2px solid {p.focus};}}
    QWidget#studyHome QPushButton:pressed,QFrame#side QPushButton:pressed,QFrame#homeBar QPushButton:pressed {{background:{p.hover};color:{p.surface};}}
    QWidget#studyHome QPushButton:disabled,QFrame#side QPushButton:disabled {{background:{p.subtle};color:{p.disabled};border-color:{p.border};}}
    QProgressBar#progress {{background:{p.track};border-radius:3px;border:0;}}
    QProgressBar#progress::chunk {{background:{p.accent};border-radius:3px;}}
    """
