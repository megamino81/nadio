"""트레이: 창을 닫으면 숨기고 재생을 유지하며, 메뉴 문구가 재생 상태를 따라간다."""
import tempfile
import unittest
from pathlib import Path

from PySide6.QtGui import QCloseEvent

from nadio.app import build_window
from nadio.models import Channel
from nadio.services.player import PlayState
from nadio.store import FavoritesStore
from tests.support import FakeHttp, qapp

PLAIN = Channel("EBS", "https://other.example/live.m3u8")


class TrayTest(unittest.TestCase):
    def setUp(self):
        self.app = qapp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        channels = [Channel("EBS", "https://other.example/live.m3u8")]
        self.window = build_window(self.app, FakeHttp(), channels,
                                   FavoritesStore(Path(tmp.name) / "f.json"), use_tray=True)
        self.window.player._play_url = lambda url: None  # 실제 재생 금지
        self.window.show()
        self.addCleanup(lambda: setattr(self.window, "close_to_tray", False))
        self.addCleanup(lambda: self.app.setQuitOnLastWindowClosed(True))

    def test_tray_is_attached_and_app_stays_alive_without_windows(self):
        self.assertIsNotNone(self.window.tray)
        self.assertTrue(self.window.close_to_tray)
        self.assertFalse(self.app.quitOnLastWindowClosed())

    def test_close_hides_instead_of_closing(self):
        event = QCloseEvent()
        self.window.closeEvent(event)
        self.assertFalse(event.isAccepted())  # 닫기 취소
        self.assertFalse(self.window.isVisible())  # 대신 숨김

    def test_close_really_closes_without_tray(self):
        self.window.close_to_tray = False
        event = QCloseEvent()
        self.window.closeEvent(event)
        self.assertTrue(event.isAccepted())

    def test_quit_action_disables_hide_so_app_can_exit(self):
        self.window.tray.quit_action.trigger()
        self.assertFalse(self.window.close_to_tray)

    def test_menu_follows_playback(self):
        tray, player = self.window.tray, self.window.player
        self.assertEqual(tray.now_action.text(), "재생 중인 채널 없음")
        self.assertEqual(tray.play_action.text(), "재생")
        player.play(self.window.channels[0])  # 고정 URL: 즉시 '연결 중'
        self.assertIn("EBS", tray.now_action.text())
        self.assertIn("연결 중", tray.now_action.text())
        self.assertIn("EBS", tray.tray.toolTip())
        player.state = PlayState.PLAYING
        player.changed.emit()
        self.assertIn("LIVE 재생 중", tray.now_action.text())

    def test_show_hide_toggle(self):
        tray = self.window.tray
        tray.toggle_window()
        self.assertFalse(self.window.isVisible())
        tray.toggle_window()
        self.assertTrue(self.window.isVisible())

    def test_play_action_starts_first_channel_when_nothing_selected(self):
        self.window.tray.play_action.trigger()
        self.assertIs(self.window.player.current, self.window.channels[0])


if __name__ == "__main__":
    unittest.main()
