"""하단 미니 플레이어와 재생 상태 문구."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from ..config import DEFAULT_VOLUME
from ..models import Channel
from ..services.player import PlayState


def status_text(state: PlayState, channel: Channel, error: str = "") -> str | None:
    """미니 플레이어에 보여줄 상태 문구. None 이면 기존 문구를 유지한다."""
    if state == PlayState.CONNECTING:
        return "연결 중…"
    if state == PlayState.BUFFERING:
        return "버퍼링…"
    if state == PlayState.PLAYING:
        return channel.now.title or "LIVE 재생 중"
    if state == PlayState.PAUSED:
        return "일시정지"
    if state == PlayState.ERROR:
        return f"오류: {error}"
    return None


class MiniPlayer(QWidget):
    toggle_clicked = Signal()
    volume_changed = Signal(int)  # 0~100

    def __init__(self):
        super().__init__()
        self.setFixedHeight(72)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            "MiniPlayer{background:#6b6d76;border-radius:36px;}"
            "QLabel{background:transparent;color:white;}"
            "QPushButton{background:rgba(255,255,255,40);color:white;border:2px solid #ccc;"
            "border-radius:26px;font-size:20px;}"
            "QPushButton:hover{background:rgba(255,255,255,80);}"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 22, 8)

        self.button = QPushButton("▶")
        self.button.setFixedSize(52, 52)
        self.button.clicked.connect(self.toggle_clicked)
        lay.addWidget(self.button)

        col = QVBoxLayout()
        col.setSpacing(0)
        self.channel_label = QLabel("● 채널을 선택하세요")
        self.channel_label.setStyleSheet("font-size:12px;color:#ddd;")
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("font-size:17px;font-weight:bold;")
        col.addWidget(self.channel_label)
        col.addWidget(self.status_label)
        lay.addLayout(col, 1)

        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(DEFAULT_VOLUME)
        self.volume.setFixedWidth(100)
        self.volume.valueChanged.connect(self.volume_changed)
        lay.addWidget(QLabel("🔊"))
        lay.addWidget(self.volume)

    def show_channel(self, name: str, status: str) -> None:
        self.channel_label.setText(f"<span style='color:#ff4b4b'>●</span> {name}")
        self.status_label.setText(status)

    def set_playing(self, playing: bool) -> None:
        self.button.setText("❚❚" if playing else "▶")
