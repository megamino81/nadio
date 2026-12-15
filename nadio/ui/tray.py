"""시스템 트레이 아이콘: 창을 닫아도 재생을 이어가고, 트레이 메뉴로 제어한다."""
from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ..services.player import PlayerService
from .icons import app_icon
from .mini_player import status_text


class TrayController(QObject):
    def __init__(self, window, player: PlayerService, parent: QObject | None = None):
        super().__init__(parent)
        self._window = window
        self._player = player
        self._notified = False

        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip("Nadio")
        self.tray.activated.connect(self._on_activated)

        menu = QMenu()
        self.now_action = QAction("재생 중인 채널 없음")
        self.now_action.setEnabled(False)
        self.show_action = QAction("열기")
        self.play_action = QAction("재생")
        self.quit_action = QAction("종료")
        self.show_action.triggered.connect(self.toggle_window)
        self.play_action.triggered.connect(window.toggle_play)
        self.quit_action.triggered.connect(window.quit_app)
        for action in (self.now_action, self.show_action, self.play_action):
            menu.addAction(action)
        menu.addSeparator()
        menu.addAction(self.quit_action)
        self.tray.setContextMenu(menu)
        self._menu = menu  # 메뉴가 GC 되지 않게 보관

        player.changed.connect(self.refresh)
        self.refresh()
        self.tray.show()

    # ---------- 창 보이기/숨기기 ----------
    def toggle_window(self) -> None:
        if self._window.isVisible():
            self._window.hide()
        else:
            self.show_window()

    def show_window(self) -> None:
        self._window.showNormal()
        self._window.raise_()
        self._window.activateWindow()

    def notify_hidden(self) -> None:
        """창을 처음 숨길 때 한 번만 안내한다."""
        if not self._notified:
            self._notified = True
            self.tray.showMessage("Nadio", "트레이에서 계속 재생됩니다. 아이콘을 눌러 다시 열 수 있어요.",
                                  QSystemTrayIcon.Information, 4000)

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):  # 왼쪽 클릭
            self.toggle_window()

    # ---------- 상태 표시 ----------
    def refresh(self) -> None:
        channel = self._player.current
        playing = self._player.is_playing
        self.play_action.setText("일시정지" if playing else "재생")
        self.show_action.setText("숨기기" if self._window.isVisible() else "열기")
        if channel is None:
            self.now_action.setText("재생 중인 채널 없음")
            self.tray.setToolTip("Nadio")
            return
        detail = status_text(self._player.state, channel, self._player.error) or ""
        self.now_action.setText(f"{channel.name} · {detail}" if detail else channel.name)
        self.tray.setToolTip(f"Nadio — {channel.name}" + (f"\n{detail}" if detail else ""))
