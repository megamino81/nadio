"""LIVE 탭의 채널 카드 (현재 프로그램 이미지 + 채널명 + 프로그램명)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ..models import Channel
from .theme import ACCENT, channel_palette

STAR_RECT = QRectF(12, 12, 36, 36)


def _font(size: int, bold: bool = False) -> QFont:
    f = QFont("sans", size)
    f.setBold(bold)
    return f


class ChannelCard(QWidget):
    clicked = Signal(object)  # Channel: 카드 본문 클릭 -> 재생
    favorite_clicked = Signal(object)  # Channel: ★ 클릭 (상태 변경은 호출 쪽이 한다)

    def __init__(self, channel: Channel, favorite: bool = False, playing: bool = False):
        super().__init__()
        self.channel = channel
        self.favorite = favorite
        self.playing = playing
        self.setMinimumSize(160, 170)
        self.setCursor(Qt.PointingHandCursor)

    def set_playing(self, playing: bool) -> None:
        self.playing = playing
        self.update()

    def set_favorite(self, favorite: bool) -> None:
        self.favorite = favorite
        self.update()

    def mousePressEvent(self, e):
        if STAR_RECT.contains(e.position()):
            self.favorite_clicked.emit(self.channel)
        else:
            self.clicked.emit(self.channel)

    # ---------- 그리기 ----------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        shape = QPainterPath()
        shape.addRoundedRect(r, 18, 18)

        self._paint_background(p, r, shape)
        self._paint_image(p, r, shape)
        self._paint_bottom_shade(p, r, shape)
        self._paint_star(p)
        self._paint_labels(p, r)
        if self.playing:
            self._paint_playing(p, r, shape)

    def _paint_background(self, p: QPainter, r: QRectF, shape: QPainterPath) -> None:
        c1, c2 = channel_palette(self.channel.name)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(c1))
        g.setColorAt(1, QColor(c2))
        p.fillPath(shape, g)

    def _paint_image(self, p: QPainter, r: QRectF, shape: QPainterPath) -> None:
        pm = self.channel.now.pixmap
        if pm is None or pm.isNull():
            return
        p.setClipPath(shape)  # 카드를 꽉 채우도록 중앙 크롭
        scaled = pm.scaled(r.size().toSize(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        p.drawPixmap(int(r.left() + (r.width() - scaled.width()) / 2),
                     int(r.top() + (r.height() - scaled.height()) / 2), scaled)
        p.setClipping(False)

    @staticmethod
    def _paint_bottom_shade(p: QPainter, r: QRectF, shape: QPainterPath) -> None:
        p.setClipPath(shape)
        shade = QLinearGradient(0, r.bottom() - 100, 0, r.bottom())
        shade.setColorAt(0, QColor(0, 0, 0, 0))
        shade.setColorAt(1, QColor(0, 0, 0, 200))
        p.fillRect(r, shade)
        p.setClipping(False)

    def _paint_star(self, p: QPainter) -> None:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 225))
        p.drawEllipse(STAR_RECT)
        p.setFont(QFont("sans", 15))
        p.setPen(QColor(ACCENT) if self.favorite else QColor("#9a9aa5"))
        p.drawText(STAR_RECT, Qt.AlignCenter, "★")

    def _paint_labels(self, p: QPainter, r: QRectF) -> None:
        p.setPen(Qt.white)
        p.setFont(_font(15, bold=True))
        p.drawText(QRectF(r.left() + 16, r.bottom() - 62, r.width() - 32, 28),
                   Qt.AlignLeft | Qt.AlignVCenter, self.channel.name)

        p.setPen(QColor(255, 255, 255, 220))
        p.setFont(_font(11))
        p.setBrush(Qt.NoBrush)
        sub = QRectF(r.left() + 34, r.bottom() - 32, r.width() - 50, 22)
        label = self.channel.now.title or "LIVE"
        p.drawText(sub, Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(label, Qt.ElideRight, int(sub.width())))

        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ff3b3b"))
        p.drawEllipse(QRectF(r.left() + 16, r.bottom() - 25, 10, 10))

    @staticmethod
    def _paint_playing(p: QPainter, r: QRectF, shape: QPainterPath) -> None:
        p.setPen(QPen(QColor(ACCENT), 4))
        p.setBrush(Qt.NoBrush)
        p.drawPath(shape)
        badge = QRectF(r.right() - 44, r.bottom() - 44, 34, 34)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ACCENT))
        p.drawEllipse(badge)
        p.setPen(Qt.white)
        p.setFont(QFont("sans", 12))
        p.drawText(badge, Qt.AlignCenter, "▮▮")
