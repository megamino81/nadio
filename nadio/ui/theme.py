"""색상과 공용 스타일 헬퍼."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QScrollArea, QWidget

BG = "#1b1d24"
ACCENT = "#4f6bff"
MUTED = "#8a8c96"  # 보조 텍스트/비활성 아이콘

# 채널 카드/아이콘 그라데이션 (채널 이름에 키워드가 포함되면 적용)
PALETTES = {
    "EBS": ("#1d2a4a", "#3b2f63"),
    "KBS": ("#3a5a9a", "#a58ad6"),
    "MBC": ("#d6279a", "#7a2fd6"),
    "SBS": ("#d65a27", "#d6a227"),
    "CBS": ("#6b4a2a", "#c79a5a"),
    "ARIRANG": ("#c4282d", "#e8793a"),
}
DEFAULT_PALETTE = ("#2b3550", "#5a4a80")


def channel_palette(name: str) -> tuple[str, str]:
    upper = name.upper()
    return next((pal for key, pal in PALETTES.items() if key in upper), DEFAULT_PALETTE)


def discard(widget: QWidget) -> None:
    """위젯을 즉시 화면과 부모에서 떼고 삭제를 예약한다.
    (deleteLater 만 쓰면 이벤트 루프가 돌 때까지 지운 위젯이 화면에 겹쳐 남는다)"""
    widget.hide()
    widget.setParent(None)
    widget.deleteLater()


def transparent_scroll_area(content: QWidget | None = None) -> QScrollArea:
    """테두리/배경 없는 세로 스크롤 영역."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setStyleSheet("background:transparent;")
    if content is not None:
        content.setStyleSheet("background:transparent;")
        area.setWidget(content)
    return area
