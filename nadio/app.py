"""애플리케이션 조립(의존성 연결)과 실행."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from .http import HttpClient
from .services.player import PlayerService
from .services.programs import ProgramService
from .store import FavoritesStore, load_channels
from .ui.main_window import MainWindow
from .ui.tray import TrayController


def build_window(app: QApplication, http=None, channels=None, favorites=None,
                 use_tray: bool | None = None) -> MainWindow:
    """창과 서비스를 만들어 연결한다. 테스트에서는 http/channels/favorites 를 바꿔 끼운다.

    use_tray=None 이면 시스템 트레이가 있을 때만 쓴다. 트레이가 없으면 창을 닫을 때 앱이 종료된다.
    """
    http = http or HttpClient(app)
    channels = load_channels() if channels is None else channels
    favorites = favorites or FavoritesStore()
    player = PlayerService(http, app)
    programs = ProgramService(channels, http, app)
    window = MainWindow(channels, favorites, http, player, programs)
    programs.start()

    if use_tray is None:
        use_tray = QSystemTrayIcon.isSystemTrayAvailable()
    if use_tray:
        window.tray = TrayController(window, player, window)
        window.close_to_tray = True
        app.setQuitOnLastWindowClosed(False)  # 창이 숨겨져도 앱은 계속 실행
    return window


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Nadio")
    app.setDesktopFileName("nadio")  # run.sh install 이 만드는 nadio.desktop 과 같은 이름 -> 작업표시줄 아이콘 연결
    window = build_window(app)
    window.show()
    return app.exec()
