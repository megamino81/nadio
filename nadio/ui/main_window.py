"""메인 창: 탭(LIVE / 편성 / 즐겨찾기) + 미니 플레이어를 조립하고 서비스와 연결한다."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QStackedWidget, QVBoxLayout, QWidget

from ..models import Channel
from ..services.player import PlayerService
from ..services.programs import ProgramService
from ..store import FavoritesStore
from .channel_grid import ChannelGridPage
from .icons import app_icon
from .mini_player import MiniPlayer, status_text
from .schedule_page import SchedulePage
from .tab_bar import TabBar
from .theme import BG

TAB_LIVE, TAB_SCHEDULE, TAB_FAVORITES = range(3)
TABS = [("📻", "LIVE"), ("📅", "편성"), ("⭐", "즐겨찾기")]
HEADERS = {TAB_LIVE: "모든 채널", TAB_FAVORITES: "즐겨찾기"}  # 편성 탭은 자체 헤더(년/월)를 쓴다


class MainWindow(QWidget):
    def __init__(self, channels: list[Channel], favorites: FavoritesStore, http,
                 player: PlayerService, programs: ProgramService, window_state=None):
        super().__init__()
        self.channels = channels
        self.favorites = favorites
        self.player = player
        self.programs = programs
        self.window_state = window_state  # WindowStateStore | None (None 이면 위치를 기억하지 않는다)
        self.close_to_tray = False  # True 면 창을 닫아도 숨기기만 하고 재생을 이어간다 (트레이가 있을 때)
        self.tray = None  # TrayController (app.py 가 연결)

        self.setWindowTitle("Nadio")
        self.setWindowIcon(app_icon())
        self.resize(460, 860)
        geometry = window_state.load() if window_state else None
        if geometry:
            self.restoreGeometry(geometry)  # 화면 구성이 바뀌어 범위를 벗어나면 Qt 가 알아서 보정한다
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"MainWindow{{background:{BG};}} QWidget{{color:white;}}")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        self.header = QLabel(HEADERS[TAB_LIVE])
        self.header.setStyleSheet("font-size:26px;font-weight:bold;padding:6px 4px;")
        root.addWidget(self.header)

        self.live_page = ChannelGridPage()
        self.schedule_page = SchedulePage(channels, http)
        self.favorites_page = ChannelGridPage("즐겨찾기한 채널이 없습니다.\nLIVE 탭에서 ★ 를 눌러 추가하세요.")
        self.stack = QStackedWidget()
        for page in (self.live_page, self.schedule_page, self.favorites_page):  # TAB_* 순서와 같아야 한다
            self.stack.addWidget(page)
        root.addWidget(self.stack, 1)

        self.mini = MiniPlayer()
        root.addWidget(self.mini)
        self.tabs = TabBar(TABS)
        root.addWidget(self.tabs)

        self._connect()
        self.live_page.set_channels(channels, self.favorites.names)
        self._rebuild_favorites()
        if not channels:
            self.mini.show_channel("URLs.txt 에 채널이 없습니다", "")

    # ---------- 배선 ----------
    def _connect(self) -> None:
        for page in (self.live_page, self.favorites_page):
            page.channel_clicked.connect(self.player.play)
            page.favorite_clicked.connect(self._toggle_favorite)
        self.schedule_page.play_requested.connect(self.player.play)

        self.mini.toggle_clicked.connect(self.toggle_play)
        self.mini.volume_changed.connect(self.player.set_volume)
        self.tabs.tab_selected.connect(self.select_tab)

        self.player.changed.connect(self._update_mini)
        self.player.channel_changed.connect(self._on_channel_changed)
        self.programs.changed.connect(self._on_program_changed)

    # ---------- 창 닫기 / 종료 ----------
    def save_state(self) -> None:
        if self.window_state:
            self.window_state.save(bytes(self.saveGeometry()))

    def closeEvent(self, event) -> None:
        self.save_state()
        if self.close_to_tray:
            event.ignore()
            self.hide()
            if self.tray:
                self.tray.notify_hidden()
                self.tray.refresh()
            return
        super().closeEvent(event)

    def quit_app(self) -> None:
        """트레이 메뉴의 '종료': 숨기기가 아니라 앱을 끝낸다."""
        self.save_state()
        self.close_to_tray = False
        if self.tray:
            self.tray.tray.hide()  # 종료 후 빈 아이콘이 트레이에 남지 않게
        self.player.shutdown()
        QApplication.quit()

    # ---------- 탭 ----------
    def select_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.header.setVisible(index != TAB_SCHEDULE)
        self.header.setText(HEADERS.get(index, ""))
        if index == TAB_SCHEDULE and self.player.current:
            self.schedule_page.show_channel(self.player.current)

    # ---------- 즐겨찾기 ----------
    def _toggle_favorite(self, channel: Channel) -> None:
        self.favorites.toggle(channel.name)
        self.live_page.sync_favorites(self.favorites.names)
        self._rebuild_favorites()

    def _rebuild_favorites(self) -> None:
        favorite_channels = [c for c in self.channels if c.name in self.favorites]
        self.favorites_page.set_channels(favorite_channels, self.favorites.names, self.player.current)

    # ---------- 재생 ----------
    def toggle_play(self) -> None:
        if self.player.current is None and self.channels:
            self.player.play(self.channels[0])
        else:
            self.player.toggle()

    def _on_channel_changed(self, channel: Channel) -> None:
        for page in (self.live_page, self.favorites_page):
            page.set_playing(channel)

    def _on_program_changed(self, channel: Channel) -> None:
        for page in (self.live_page, self.favorites_page):
            page.repaint_channel(channel)
        if self.player.current is channel:
            self._update_mini()

    def _update_mini(self) -> None:
        self.mini.set_playing(self.player.is_playing)
        channel = self.player.current
        if channel is None:
            return
        text = status_text(self.player.state, channel, self.player.error)
        if text is not None:
            self.mini.show_channel(channel.name, text)
