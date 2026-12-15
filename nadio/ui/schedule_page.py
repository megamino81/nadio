"""편성 탭: 채널 선택 + 날짜 선택 + 시간별 프로그램 목록."""
from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ..config import SCHEDULE_TICK_MS
from ..models import Channel, Entry, current_index
from ..providers import PARSE_ERRORS, provider_for
from ..timeutil import minutes_of
from .schedule_widgets import ChannelStrip, DateBar, NowLine, ScheduleRow
from .theme import MUTED, transparent_scroll_area


def _minutes_until_text(minutes: int) -> str:
    return f"{minutes}분 후 시작" if minutes < 60 else f"{minutes // 60}시간 {minutes % 60}분 후 시작"


class SchedulePage(QWidget):
    play_requested = Signal(object)  # Channel

    def __init__(self, channels: list[Channel], http):
        super().__init__()
        self._http = http
        self.channels = [c for c in channels if provider_for(c)]  # 편성표를 지원하는 채널만
        self.channel: Channel | None = self.channels[0] if self.channels else None
        self.day = date.today()
        self.entries: list[Entry] | None = None  # None = 불러오는 중
        self._cache: dict[tuple[str, date], list[Entry]] = {}
        self._token = 0  # 응답이 늦게 와도 최신 요청만 반영하기 위한 번호

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        self._month = QLabel()
        self._month.setStyleSheet("font-size:26px;font-weight:bold;padding:6px 4px;")
        root.addWidget(self._month)

        self._strip = ChannelStrip(self.channels)
        self._strip.channel_selected.connect(self.set_channel)
        root.addWidget(self._strip)

        self._dates = DateBar(self.day)
        self._dates.day_selected.connect(self.set_day)
        root.addWidget(self._dates)

        self._now_line = NowLine()
        root.addWidget(self._now_line)

        self._list = transparent_scroll_area()
        root.addWidget(self._list, 1)

        self._tick = QTimer(self)
        self._tick.setInterval(SCHEDULE_TICK_MS)
        self._tick.timeout.connect(self._render)
        self._tick.start()

        self._month.setText(f"{self.day.year}년 {self.day.month}월")
        self._strip.set_current(self.channel)
        self.reload()

    # ---------- 외부 인터페이스 ----------
    def show_channel(self, channel: Channel) -> None:
        """다른 탭에서 재생 중인 채널로 맞춘다."""
        if channel in self.channels and channel is not self.channel:
            self.set_channel(channel)

    def set_entries(self, entries: list[Entry]) -> None:
        """현재 채널/날짜의 편성을 직접 지정한다 (테스트·외부 주입용)."""
        self._cache[(self.channel.url, self.day)] = entries
        self.entries = entries
        self._render(scroll_to_current=True)

    # ---------- 상태 변경 ----------
    def set_channel(self, channel: Channel) -> None:
        self.channel = channel
        self._strip.set_current(channel)
        self.reload()

    def set_day(self, day: date) -> None:
        self.day = day
        self._dates.set_day(day)
        self._month.setText(f"{day.year}년 {day.month}월")
        self.reload()

    # ---------- 데이터 ----------
    def reload(self) -> None:
        if self.channel is None:
            return
        key = (self.channel.url, self.day)
        if key in self._cache:
            self.entries = self._cache[key]
            self._render()
            return
        self.entries = None
        self._render()
        provider = provider_for(self.channel)
        request = provider.schedule_request(self.channel, self.day) if provider else None
        if request is None:
            return
        self._token += 1
        token, channel, day = self._token, self.channel, self.day

        def on_done(body: bytes) -> None:
            try:
                entries = provider.parse_schedule(channel, body, day)
            except PARSE_ERRORS:
                entries = []
            self._cache[key] = entries
            if token == self._token:  # 그 사이 채널/날짜가 바뀌었으면 무시
                self.entries = entries
                self._render(scroll_to_current=True)

        def on_error(_message: str) -> None:
            if token == self._token:
                self.entries = []
                self._render("편성표를 불러오지 못했습니다.")

        self._http.fetch(request, on_done, on_error)

    # ---------- 렌더링 ----------
    def _render(self, message: str = "", scroll_to_current: bool = False) -> None:
        now = datetime.now()
        is_today = self.day == now.date()
        self._now_line.setVisible(is_today)
        self._now_line.set_time(f"{now:%H:%M}")

        host = QWidget()
        host.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 100)  # 하단 미니플레이어 가림 방지 여백
        lay.setSpacing(0)

        if self.entries is None:
            message = message or "불러오는 중…"
        elif not self.entries and not message:
            message = "편성 정보가 없습니다."
        if message:
            label = QLabel(message)
            label.setAlignment(Qt.AlignCenter)
            label.setStyleSheet(f"color:{MUTED};font-size:15px;padding:40px;")
            lay.addWidget(label)

        current_row = self._add_rows(lay, now, is_today)
        lay.addStretch(1)
        self._list.setWidget(host)
        if current_row is not None and scroll_to_current:
            self._scroll_to(current_row)

    def _add_rows(self, lay: QVBoxLayout, now: datetime, is_today: bool) -> ScheduleRow | None:
        if not self.entries:
            return None
        now_min = minutes_of(now)
        current = current_index(self.entries, now_min) if is_today else None
        current_row = None
        for i, entry in enumerate(self.entries):
            is_next = current is not None and i == current + 1
            subtitle = _minutes_until_text(entry.start - now_min) if is_next else ""
            row = ScheduleRow(entry, i == current, subtitle,
                              on_play=lambda: self.play_requested.emit(self.channel),
                              on_home=self._open_home)
            if i == current:
                current_row = row
            lay.addWidget(row)
        return current_row

    def _scroll_to(self, row: ScheduleRow) -> None:
        def scroll() -> None:
            try:
                self._list.verticalScrollBar().setValue(max(0, row.y() - 20))
            except RuntimeError:  # 그 사이 목록이 다시 그려져 행이 삭제됨
                pass
        QTimer.singleShot(0, self, scroll)

    @staticmethod
    def _open_home(entry: Entry) -> None:
        if entry.home:
            QDesktopServices.openUrl(QUrl(entry.home))
