"""애플리케이션 조립(의존성 연결)과 실행."""
from __future__ import annotations

import os
import sys

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from .http import HttpClient
from .services.player import PlayerService
from .services.programs import ProgramService
from .store import FavoritesStore, WindowStateStore, load_channels
from .ui.main_window import MainWindow
from .ui.tray import TrayController


def build_window(app: QApplication, http=None, channels=None, favorites=None,
                 use_tray: bool | None = None, window_state=None) -> MainWindow:
    """창과 서비스를 만들어 연결한다. 테스트에서는 http/channels/favorites 를 바꿔 끼운다.

    use_tray=None 이면 시스템 트레이가 있을 때만 쓴다. 트레이가 없으면 창을 닫을 때 앱이 종료된다.
    """
    http = http or HttpClient(app)
    channels = load_channels() if channels is None else channels
    favorites = favorites or FavoritesStore()
    player = PlayerService(http, app)
    programs = ProgramService(channels, http, app)
    window = MainWindow(channels, favorites, http, player, programs, window_state)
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
    window = build_window(app, window_state=WindowStateStore())
    window.show()
    app.aboutToQuit.connect(window.player.shutdown)  # 트레이 종료 외의 경로(로그아웃 등)도 같은 정리
    code = app.exec()
    # 이벤트 루프가 끝났으면 정리는 끝난 것이다. 파이썬 소멸자가 Qt 객체를 임의 순서로 해제하다
    # 멈추는 것을 피하려고 바로 프로세스를 끝낸다 (위치/즐겨찾기는 이미 저장됨).
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
