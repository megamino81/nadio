"""현재 방송 프로그램(제목/이미지) 주기 갱신 서비스."""
from __future__ import annotations

from datetime import datetime
from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QPixmap

from ..config import PROGRAM_REFRESH_MS
from ..models import Channel, Program, Request
from ..providers import PARSE_ERRORS, Provider, provider_for


class ProgramService(QObject):
    """각 채널의 Channel.now(제목/이미지/pixmap)를 채우고, 바뀌면 changed(channel) 를 보낸다."""
    changed = Signal(object)  # Channel

    def __init__(self, channels: list[Channel], http, parent: QObject | None = None,
                 interval_ms: int = PROGRAM_REFRESH_MS, clock: Callable[[], datetime] = datetime.now):
        super().__init__(parent)
        self._channels = channels
        self._http = http
        self._clock = clock
        self._image_urls: dict[tuple[str, str], str] = {}  # (방송사, 프로그램 코드) -> 이미지 URL 캐시
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.refresh)

    def start(self) -> None:
        self.refresh()
        self._timer.start()

    def refresh(self) -> None:
        now = self._clock()
        # 같은 요청(예: MBC 는 모든 채널이 한 편성표를 공유)은 한 번만 보낸다.
        groups: dict[Request, list[tuple[Channel, Provider]]] = {}
        for ch in self._channels:
            provider = provider_for(ch)
            request = provider.onair_request(ch, now) if provider else None
            if request is not None:
                groups.setdefault(request, []).append((ch, provider))
        for request, members in groups.items():
            self._http.fetch(request, lambda body, members=members: self._on_onair(members, body, now))

    # ---------- 응답 처리 ----------
    def _on_onair(self, members: list[tuple[Channel, Provider]], body: bytes, now: datetime) -> None:
        for ch, provider in members:
            try:
                program = provider.parse_onair(ch, body, now)
            except PARSE_ERRORS:
                continue
            if program is not None:
                self._apply(ch, provider, program)

    def _apply(self, ch: Channel, provider: Provider, program: Program) -> None:
        image = program.image_url
        lookup = None if image else provider.image_request(program)
        if lookup is not None:
            cached = self._image_urls.get((provider.name, program.code))
            if cached is not None:
                image, lookup = cached, None
        if lookup is None:
            self._set(ch, program.title, image)
            return
        # 이미지는 별도 조회가 필요: 제목을 먼저 반영하고 이미지는 조회 후 갱신
        self._set(ch, program.title, ch.now.image_url)

        def on_detail(body: bytes) -> None:
            try:
                url = provider.parse_image(body)
            except PARSE_ERRORS:
                url = ""
            self._image_urls[(provider.name, program.code)] = url
            self._set(ch, program.title, url)

        self._http.fetch(lookup, on_detail)

    def _set(self, ch: Channel, title: str, image_url: str) -> None:
        now, changed = ch.now, title != ch.now.title
        now.title = title
        if image_url and image_url != now.image_url:
            now.image_url = image_url
            self._http.fetch(Request(image_url),
                             lambda body: self._on_image(ch, image_url, body),
                             lambda _msg: self._on_image_failed(ch, image_url))
        elif not image_url and now.pixmap is not None:
            now.image_url, now.pixmap, changed = "", None, True
        if changed:
            self.changed.emit(ch)

    def _on_image(self, ch: Channel, url: str, body: bytes) -> None:
        if ch.now.image_url != url:  # 그 사이 다른 이미지로 바뀜
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(body):
            ch.now.pixmap = pixmap
            self.changed.emit(ch)

    @staticmethod
    def _on_image_failed(ch: Channel, url: str) -> None:
        if ch.now.image_url == url:
            ch.now.image_url = ""  # 다음 갱신 때 다시 시도
