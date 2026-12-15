"""하단 탭 막대."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from .theme import ACCENT, MUTED


class TabBar(QWidget):
    tab_selected = Signal(int)

    def __init__(self, tabs: list[tuple[str, str]]):
        """tabs: [(아이콘, 라벨), ...]"""
        super().__init__()
        self.setStyleSheet("background:#2a2c35;border-radius:30px;")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        self._buttons: list[QPushButton] = []
        for i, (icon, label) in enumerate(tabs):
            button = QPushButton(f"{icon}\n{label}")
            button.setCheckable(True)
            button.setFixedHeight(56)
            button.setStyleSheet(
                f"QPushButton{{background:transparent;border:none;color:{MUTED};font-size:12px;"
                "border-radius:24px;}"
                f"QPushButton:checked{{background:#3a3d4a;color:{ACCENT};}}"
            )
            button.clicked.connect(lambda _=False, i=i: self.select(i))
            lay.addWidget(button, 1)
            self._buttons.append(button)
        self._buttons[0].setChecked(True)

    def select(self, index: int) -> None:
        for i, button in enumerate(self._buttons):
            button.setChecked(i == index)
        self.tab_selected.emit(index)
