"""가로 스크롤 영역: 마우스 휠, 드래그, 얇은 스크롤바로 이동할 수 있다."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QFrame, QPushButton, QScrollArea


class HScrollArea(QScrollArea):
    DRAG_THRESHOLD = 6  # 이 거리(px)보다 많이 움직여야 클릭이 아니라 드래그로 본다

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(
            "QScrollArea{background:transparent;}"
            "QScrollBar:horizontal{background:transparent;height:6px;margin:0 8px;}"
            "QScrollBar::handle:horizontal{background:#4a4d5c;border-radius:3px;min-width:30px;}"
            "QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal{width:0;}"
            "QScrollBar::add-page:horizontal,QScrollBar::sub-page:horizontal{background:transparent;}"
        )
        self._press_x: float | None = None
        self._press_value = 0
        self._dragging = False

    def watch(self, widget: QObject) -> None:
        """드래그를 받을 자식 위젯(채널 버튼 등)을 등록."""
        widget.installEventFilter(self)

    def wheelEvent(self, e):
        bar = self.horizontalScrollBar()
        bar.setValue(bar.value() - (e.angleDelta().x() or e.angleDelta().y()))
        e.accept()

    def eventFilter(self, obj, e):
        t, bar = e.type(), self.horizontalScrollBar()
        if t == QEvent.MouseButtonPress and e.button() == Qt.LeftButton:
            self._press_x, self._press_value, self._dragging = e.globalPosition().x(), bar.value(), False
        elif t == QEvent.MouseMove and self._press_x is not None and e.buttons() & Qt.LeftButton:
            dx = e.globalPosition().x() - self._press_x
            if self._dragging or abs(dx) > self.DRAG_THRESHOLD:
                self._dragging = True
                bar.setValue(int(self._press_value - dx))
                return True
        elif t == QEvent.MouseButtonRelease and self._press_x is not None:
            self._press_x = None
            if self._dragging:  # 드래그였으면 버튼 클릭으로 처리하지 않는다
                self._dragging = False
                if isinstance(obj, QPushButton):
                    obj.setDown(False)
                return True
        return super().eventFilter(obj, e)

    # 버튼 사이 빈 곳을 잡고 드래그
    def mousePressEvent(self, e):
        self.eventFilter(self.viewport(), e)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not self.eventFilter(self.viewport(), e):
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if not self.eventFilter(self.viewport(), e):
            super().mouseReleaseEvent(e)
