"""채널 카드를 2열로 보여주는 페이지. LIVE 탭과 즐겨찾기 탭이 함께 쓴다."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from ..models import Channel
from .channel_card import ChannelCard
from .theme import MUTED, discard, transparent_scroll_area


class ChannelGridPage(QWidget):
    COLS = 2

    channel_clicked = Signal(object)  # Channel
    favorite_clicked = Signal(object)  # Channel

    def __init__(self, empty_text: str = ""):
        super().__init__()
        self.cards: list[ChannelCard] = []
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._empty_text = empty_text

    def set_channels(self, channels: list[Channel], favorites: set[str] | frozenset[str],
                     playing: Channel | None = None) -> None:
        """카드 목록을 처음부터 다시 만든다."""
        while self._layout.count():
            widget = self._layout.takeAt(0).widget()
            if widget:
                discard(widget)
        self.cards = []

        if not channels and self._empty_text:
            label = QLabel(self._empty_text)
            label.setAlignment(Qt.AlignCenter)
            label.setStyleSheet(f"color:{MUTED};font-size:15px;")
            self._layout.addWidget(label)
            return

        host = QWidget()
        grid = QGridLayout(host)
        grid.setSpacing(12)
        grid.setContentsMargins(0, 0, 0, 0)
        for i, ch in enumerate(channels):
            card = ChannelCard(ch, ch.name in favorites, ch is playing)
            card.clicked.connect(self.channel_clicked)
            card.favorite_clicked.connect(self.favorite_clicked)
            self.cards.append(card)
            grid.addWidget(card, i // self.COLS, i % self.COLS)
        grid.setRowStretch(len(channels) // self.COLS + 1, 1)
        for c in range(self.COLS):
            grid.setColumnStretch(c, 1)
        self._layout.addWidget(transparent_scroll_area(host))

    # ---------- 카드 상태만 갱신 (다시 만들지 않음) ----------
    def set_playing(self, channel: Channel | None) -> None:
        for card in self.cards:
            card.set_playing(card.channel is channel)

    def sync_favorites(self, favorites: set[str] | frozenset[str]) -> None:
        for card in self.cards:
            card.set_favorite(card.channel.name in favorites)

    def repaint_channel(self, channel: Channel) -> None:
        for card in self.cards:
            if card.channel is channel:
                card.update()
