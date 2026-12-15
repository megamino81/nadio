"""앱 아이콘 (이미지 파일 없이 코드로 그린다)."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication

from .theme import ACCENT


def app_icon(size: int = 128) -> QIcon:
    """파란 원 안에 흰색 'N' 과 라디오 신호(호) 두 줄."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(ACCENT))
    p.drawEllipse(QRectF(2, 2, size - 4, size - 4))

    # N: 굵은 둥근 선 하나로 그린다 (폰트에 의존하지 않아 어디서나 같게 보인다)
    stroke = size * 0.105
    left, right = size * 0.30, size * 0.58
    top, bottom = size * 0.34, size * 0.70
    pen = QPen(Qt.white, stroke, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPolyline([QPointF(left, bottom), QPointF(left, top), QPointF(right, bottom), QPointF(right, top)])

    # 오른쪽 위로 퍼지는 신호 호 두 줄
    cx, cy = right + size * 0.05, top
    for radius, alpha in ((size * 0.14, 255), (size * 0.25, 170)):
        p.setPen(QPen(QColor(255, 255, 255, alpha), stroke * 0.55, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(cx - radius, cy - radius, 2 * radius, 2 * radius), 25 * 16, 40 * 16)
    p.end()
    return QIcon(pm)


def save_png(path: str | Path, size: int = 256) -> None:
    """바탕화면/앱 메뉴용 아이콘 파일(PNG)을 만든다.  python -m nadio.ui.icons assets/nadio.png"""
    app = QApplication.instance() or QApplication([])  # QPixmap 에 필요
    ok = app_icon(size).pixmap(size, size).save(str(path), "PNG")
    if not ok:
        raise OSError(f"아이콘을 저장하지 못했습니다: {path}")


if __name__ == "__main__":
    save_png(sys.argv[1] if len(sys.argv) > 1 else "nadio.png")
