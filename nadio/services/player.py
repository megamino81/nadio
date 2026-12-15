"""재생 서비스: QMediaPlayer 를 감싸고, 만료되는 스트림 주소를 재생 직전에 새로 받아온다."""
from __future__ import annotations

from enum import Enum, auto

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from ..config import DEFAULT_VOLUME
from ..models import Channel
from ..providers import provider_for


class PlayState(Enum):
    STOPPED = auto()
    CONNECTING = auto()  # 스트림 주소를 받는 중
    BUFFERING = auto()
    PLAYING = auto()
    PAUSED = auto()
    ERROR = auto()


class PlayerService(QObject):
    changed = Signal()  # state / is_playing / error 가 바뀜
    channel_changed = Signal(object)  # 재생할 채널이 바뀜 (Channel)

    def __init__(self, http, parent: QObject | None = None, volume: int = DEFAULT_VOLUME):
        super().__init__(parent)
        self._http = http
        self.current: Channel | None = None
        self.state = PlayState.STOPPED
        self.error = ""

        self._audio = QAudioOutput()
        self._audio.setVolume(volume / 100)
        self._player = QMediaPlayer()
        self._player.setAudioOutput(self._audio)
        self._player.playbackStateChanged.connect(self._on_playback_state)
        self._player.mediaStatusChanged.connect(self._on_media_status)
        self._player.errorOccurred.connect(lambda _err, msg: self._set_state(PlayState.ERROR, msg))

    @property
    def is_playing(self) -> bool:
        return self._player.playbackState() == QMediaPlayer.PlayingState

    def set_volume(self, percent: int) -> None:
        self._audio.setVolume(percent / 100)

    # ---------- 조작 ----------
    def play(self, channel: Channel) -> None:
        if self.current is channel and self.is_playing:
            return
        self.current = channel
        self.channel_changed.emit(channel)
        self._set_state(PlayState.CONNECTING)
        self._start(channel)

    def toggle(self) -> None:
        """재생 중이면 일시정지, 아니면 다시 재생. (라이브라서 재개할 때는 최신 지점으로 다시 연결)"""
        if self.current is None:
            return
        if self.is_playing:
            self._player.pause()
        else:
            self._start(self.current)

    def shutdown(self) -> None:
        """종료 직전 호출. 재생 중인 라이브 스트림 연결을 직접 끊어, 인터프리터 종료 중에
        미디어 백엔드가 네트워크를 기다리며 멈추는 일을 막는다."""
        self.current = None
        self._player.stop()
        self._player.setSource(QUrl())
        self._player.setAudioOutput(None)

    # ---------- 내부 ----------
    def _start(self, channel: Channel) -> None:
        provider = provider_for(channel)
        request = provider.stream_request(channel) if provider else None
        if request is None:  # 고정 URL
            self._play_url(channel.url)
            return

        def on_done(body: bytes) -> None:
            if self.current is not channel:  # 그 사이 다른 채널이 선택됨
                return
            try:
                url = provider.parse_stream(channel, body)
            except Exception as e:  # noqa: BLE001 - 어떤 파싱 오류든 사용자에게 보여준다
                self._set_state(PlayState.ERROR, str(e))
                return
            self._play_url(url)

        def on_error(message: str) -> None:
            if self.current is channel:
                self._set_state(PlayState.ERROR, message)

        self._http.fetch(request, on_done, on_error)

    def _play_url(self, url: str) -> None:
        self._player.setSource(QUrl(url))
        self._player.play()

    def _set_state(self, state: PlayState, error: str = "") -> None:
        self.state, self.error = state, error
        self.changed.emit()

    def _on_playback_state(self, state) -> None:
        if state == QMediaPlayer.PlayingState:
            self.state = PlayState.PLAYING
        elif state == QMediaPlayer.PausedState:
            self.state = PlayState.PAUSED
        self.changed.emit()

    def _on_media_status(self, status) -> None:
        if status in (QMediaPlayer.BufferingMedia, QMediaPlayer.LoadingMedia):
            self._set_state(PlayState.BUFFERING)
        elif status == QMediaPlayer.BufferedMedia:
            self._set_state(PlayState.PLAYING)
