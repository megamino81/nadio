"""편성 탭을 이루는 작은 위젯들: 채널 줄, 날짜 줄, 현재 시각 선, 편성 한 줄."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Callable

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..models import Channel, Entry
from ..timeutil import WEEKDAYS
from .hscroll import HScrollArea
from .theme import ACCENT, MUTED, channel_palette, discard

_RED = "#ff5555"


class ChannelChip(QPushButton):
    """원형 채널 아이콘 (선택되면 파란 링)."""

    def __init__(self, channel: Channel, size: int = 74):
        super().__init__()
        self.channel = channel
        self.setFixedSize(size + 12, size + 12)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(True)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(7, 7, -7, -7)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(channel_palette(self.channel.name)[0]))
        p.drawEllipse(r)
        if self.isChecked():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(ACCENT), 3))
            p.drawEllipse(r.adjusted(-5, -5, 5, 5))
        f = QFont("sans", 10)
        f.setBold(True)
        p.setFont(f)
        p.setPen(Qt.white)
        p.drawText(r, Qt.AlignCenter, self.channel.name.replace(" ", "\n", 1))


class ChannelStrip(HScrollArea):
    """가로로 스크롤되는 채널 아이콘 줄."""
    channel_selected = Signal(object)  # Channel

    def __init__(self, channels: list[Channel]):
        super().__init__()
        self.setFixedHeight(108)
        strip = QWidget()
        strip.setStyleSheet("background:transparent;")
        lay = QHBoxLayout(strip)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self._chips: list[ChannelChip] = []
        for ch in channels:
            chip = ChannelChip(ch)
            chip.clicked.connect(lambda _=False, ch=ch: self.channel_selected.emit(ch))
            self.watch(chip)
            lay.addWidget(chip)
            self._chips.append(chip)
        lay.addStretch(1)
        self.watch(strip)
        self.setWidget(strip)

    def set_current(self, channel: Channel | None) -> None:
        for chip in self._chips:
            chip.setChecked(chip.channel is channel)
            chip.update()
            if chip.channel is channel:  # 화면 밖이면 보이는 위치로 (레이아웃 확정 후)
                QTimer.singleShot(0, self, lambda c=chip: self.ensureWidgetVisible(c, 40, 0))


class DayButton(QPushButton):
    def __init__(self, day: date, selected: bool):
        super().__init__(f"{WEEKDAYS[day.weekday()]}\n{day.day}")
        self.setFixedSize(64, 76)
        self.setCursor(Qt.PointingHandCursor)
        if selected:
            self.setStyleSheet(f"QPushButton{{background:{ACCENT};color:white;border:none;"
                               "border-radius:16px;font-size:18px;font-weight:bold;}")
        else:
            color = _RED if day.weekday() == 6 else "#aeb0ba"
            self.setStyleSheet(f"QPushButton{{background:transparent;color:{color};border:none;"
                               "font-size:18px;}")


class DateBar(QWidget):
    """선택일 기준 앞뒤 2일(총 5일)과 하루씩 넘기는 화살표."""
    day_selected = Signal(object)  # date

    def __init__(self, day: date):
        super().__init__()
        self._day = day
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(2)
        self._rebuild()

    @property
    def day(self) -> date:
        return self._day

    def set_day(self, day: date) -> None:
        self._day = day
        self._rebuild()

    def _arrow(self, text: str, delta: int) -> QPushButton:
        b = QPushButton(text)
        b.setFixedSize(30, 76)
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet(f"QPushButton{{background:transparent;color:{MUTED};border:none;font-size:26px;}}")
        b.clicked.connect(lambda: self.day_selected.emit(self._day + timedelta(days=delta)))
        return b

    def _rebuild(self) -> None:
        while self._row.count():
            w = self._row.takeAt(0).widget()
            if w:
                discard(w)
        self._row.addWidget(self._arrow("‹", -1))
        self._row.addStretch(1)
        for offset in range(-2, 3):
            day = self._day + timedelta(days=offset)
            btn = DayButton(day, offset == 0)
            btn.clicked.connect(lambda _=False, d=day: self.day_selected.emit(d))
            self._row.addWidget(btn)
        self._row.addStretch(1)
        self._row.addWidget(self._arrow("›", 1))


class NowLine(QWidget):
    """'현재 15:09 ────' 줄."""

    def __init__(self):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)
        self._label = QLabel()
        self._label.setStyleSheet(f"color:{_RED};font-size:17px;background:transparent;")
        line = QFrame()
        line.setFixedHeight(2)
        line.setStyleSheet(f"background:{_RED};")
        lay.addWidget(self._label)
        lay.addWidget(line, 1)

    def set_time(self, text: str) -> None:
        self._label.setText(f"현재 {text}")


class ScheduleRow(QWidget):
    """편성표 한 줄. current 이면 강조 + ▶ 버튼, 아니면 ⌂(프로그램 홈) 버튼."""

    def __init__(self, entry: Entry, current: bool, subtitle: str,
                 on_play: Callable[[], None], on_home: Callable[[Entry], None]):
        super().__init__()
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("ScheduleRow{background:#1c2559;}" if current else "")
        self.setMinimumHeight(88 if current else 72)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.addWidget(self._time_label(entry, current))
        lay.addLayout(self._title_column(entry, current, subtitle, on_home), 1)
        if current:
            lay.addWidget(self._play_button(on_play))
        elif entry.home:
            lay.addWidget(self._home_icon(entry, on_home))

    @staticmethod
    def _time_label(entry: Entry, current: bool) -> QLabel:
        label = QLabel(entry.time_text)
        label.setFixedWidth(62)
        label.setStyleSheet(f"font-size:17px;font-weight:{'bold' if current else 'normal'};"
                            f"color:{ACCENT if current else 'white'};background:transparent;")
        return label

    @staticmethod
    def _title_column(entry: Entry, current: bool, subtitle: str, on_home) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(2)
        title = QLabel(("<span style='color:#ff4b4b'>●</span> " if current else "") + entry.title)
        title.setWordWrap(True)
        title.setStyleSheet("font-size:16px;color:white;background:transparent;"
                            + ("font-weight:bold;" if current else ""))
        col.addWidget(title)
        if current and entry.home:
            home = QPushButton("⌂  프로그램 홈")
            home.setCursor(Qt.PointingHandCursor)
            home.setStyleSheet(f"QPushButton{{color:{ACCENT};background:transparent;border:none;"
                               "text-align:left;font-size:14px;}")
            home.clicked.connect(lambda: on_home(entry))
            col.addWidget(home, alignment=Qt.AlignLeft)
        elif subtitle:
            sub = QLabel(subtitle)
            sub.setStyleSheet(f"font-size:13px;color:{MUTED};background:transparent;")
            col.addWidget(sub)
        return col

    @staticmethod
    def _play_button(on_play) -> QPushButton:
        play = QPushButton("▶")
        play.setFixedSize(46, 46)
        play.setCursor(Qt.PointingHandCursor)
        play.setStyleSheet(f"QPushButton{{background:{ACCENT};color:white;border:none;"
                           "border-radius:23px;font-size:16px;}")
        play.clicked.connect(on_play)
        return play

    @staticmethod
    def _home_icon(entry: Entry, on_home) -> QPushButton:
        icon = QPushButton("⌂")
        icon.setFixedSize(40, 40)
        icon.setCursor(Qt.PointingHandCursor)
        icon.setStyleSheet(f"QPushButton{{background:transparent;color:{MUTED};border:none;font-size:22px;}}"
                           "QPushButton:hover{color:white;}")
        icon.clicked.connect(lambda: on_home(entry))
        return icon
