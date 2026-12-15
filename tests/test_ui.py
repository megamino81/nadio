"""UI 스모크 테스트: 화면 없이(offscreen) 창을 조립하고 주요 동작을 확인한다."""
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import qInstallMessageHandler

from nadio.app import build_window
from nadio.models import Channel
from nadio.providers import provider_for
from nadio.providers.kbs import ONAIR_API
from nadio.models import Request
from nadio.store import FavoritesStore, WindowStateStore
from nadio.ui.main_window import TAB_FAVORITES, TAB_LIVE, TAB_SCHEDULE
from tests.support import FakeHttp, fixture, png_bytes, qapp

KBS = Channel("KBS 쿨FM", "kbs:25")
EBS = Channel("EBS", "https://ebsonair.ebs.co.kr/x.m3u8")
PLAIN = Channel("기타", "https://other.example/live.m3u8")


class MainWindowTest(unittest.TestCase):
    def setUp(self):
        self.qt_warnings: list[str] = []
        qInstallMessageHandler(lambda _type, _ctx, msg: self.qt_warnings.append(msg))
        self.addCleanup(qInstallMessageHandler, None)
        self.app = qapp()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        today = date.today()
        kbs, ebs = provider_for(KBS), provider_for(EBS)
        routes = {
            Request(ONAIR_API.format(code="25")): fixture("kbs_onair.json"),
            kbs.stream_request(KBS): fixture("kbs_stream.json"),
            "https://programres.kbs.co.kr/r2026/gabi.jpg": png_bytes(),
            kbs.schedule_request(KBS, today): fixture("kbs_weekly.json"),
            ebs.schedule_request(EBS, today): fixture("ebs_schedule.html"),
        }
        self.http = FakeHttp(routes)
        channels = [Channel(c.name, c.url) for c in (KBS, EBS, PLAIN)]
        self.fav_path = Path(self.tmp.name) / "fav.json"
        self.window = build_window(self.app, self.http, channels, FavoritesStore(self.fav_path))
        self.window.player._play_url = lambda url: None  # 실제 재생 금지
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()

    def test_no_qt_stylesheet_warnings(self):
        """스타일시트 문법 오류(예: f-string 빠뜨려 '}}' 가 남음)는 Qt 가 경고만 하고 무시하므로 따로 잡는다."""
        w = self.window
        w.live_page.channel_clicked.emit(w.channels[0])
        for tab in (TAB_SCHEDULE, TAB_FAVORITES, TAB_LIVE):
            w.select_tab(tab)
            self.app.processEvents()
        bad = [m for m in self.qt_warnings if "stylesheet" in m.lower()]
        self.assertEqual(bad, [])

    def test_live_tab_shows_all_channels_with_current_program(self):
        cards = self.window.live_page.cards
        self.assertEqual([c.channel.name for c in cards], ["KBS 쿨FM", "EBS", "기타"])
        self.assertEqual(cards[0].channel.now.title, "가비의 슈퍼라디오")
        self.assertIsNotNone(cards[0].channel.now.pixmap)
        self.assertTrue(cards[0].grab().toImage().width() > 0)  # 실제로 그려진다

    def test_favorite_toggle_updates_both_tabs_and_file(self):
        w = self.window
        self.assertEqual(w.favorites_page.cards, [])  # 비어 있음 -> 안내 문구만
        w.live_page.favorite_clicked.emit(w.channels[1])
        self.assertTrue(self.fav_path.exists())
        self.assertEqual([c.channel.name for c in w.favorites_page.cards], ["EBS"])
        self.assertTrue(w.live_page.cards[1].favorite)
        w.live_page.favorite_clicked.emit(w.channels[1])
        self.assertEqual(w.favorites_page.cards, [])
        self.assertFalse(w.live_page.cards[1].favorite)

    def test_replaced_widgets_disappear_immediately(self):
        """즐겨찾기 탭: 빈 안내문 -> 카드로 바뀔 때 안내문이 카드 위에 겹쳐 남으면 안 된다."""
        from PySide6.QtWidgets import QLabel
        w = self.window
        w.select_tab(TAB_FAVORITES)
        shown = lambda: [l.text() for l in w.favorites_page.findChildren(QLabel) if l.isVisibleTo(w.favorites_page)]
        self.assertEqual(len(shown()), 1)  # 안내문
        w.live_page.favorite_clicked.emit(w.channels[1])
        self.assertEqual([t for t in shown() if "즐겨찾기한 채널이 없습니다" in t], [])  # 이벤트 루프 없이도 사라져야 함

    def test_clicking_a_card_selects_channel_and_marks_playing(self):
        w = self.window
        w.live_page.channel_clicked.emit(w.channels[0])
        self.assertIs(w.player.current, w.channels[0])
        self.assertEqual([c.playing for c in w.live_page.cards], [True, False, False])
        self.assertIn("KBS 쿨FM", w.mini.channel_label.text())
        self.assertEqual(w.mini.status_label.text(), "연결 중…")

    def test_mini_player_button_starts_first_channel(self):
        self.window.mini.toggle_clicked.emit()
        self.assertIs(self.window.player.current, self.window.channels[0])

    def test_tab_switching_and_header(self):
        w = self.window
        w.select_tab(TAB_SCHEDULE)
        self.assertEqual(w.stack.currentIndex(), TAB_SCHEDULE)
        self.assertTrue(w.header.isHidden())  # 편성 탭은 자체 헤더
        w.select_tab(TAB_FAVORITES)
        self.assertEqual(w.header.text(), "즐겨찾기")
        w.select_tab(TAB_LIVE)
        self.assertEqual(w.header.text(), "모든 채널")

    def test_schedule_tab_lists_entries_and_follows_playing_channel(self):
        w = self.window
        w.select_tab(TAB_SCHEDULE)
        page = w.schedule_page
        self.assertEqual([c.name for c in page.channels], ["KBS 쿨FM", "EBS"])  # 방송사 없는 채널 제외
        self.assertEqual(len(page.entries), 3)  # KBS 픽스처
        w.player.play(w.channels[1])
        w.select_tab(TAB_LIVE)
        w.select_tab(TAB_SCHEDULE)
        self.assertIs(page.channel, w.channels[1])
        self.assertEqual([e.title for e in page.entries][:2], ["야사시이 초급 일본어", "초급 중국어"])

    def test_schedule_failure_shows_message(self):
        page = self.window.schedule_page
        page.set_day(date(2030, 1, 1))  # 응답이 없는 날짜 (FakeHttp -> 오류)
        self.assertEqual(page.entries, [])
        labels = [lbl.text() for lbl in page._list.widget().findChildren(type(self.window.header))]
        self.assertIn("편성표를 불러오지 못했습니다.", labels)

    def test_stale_schedule_response_is_ignored(self):
        """채널을 빠르게 바꾸면 늦게 도착한 이전 채널 응답이 화면을 덮어쓰지 않는다."""
        page = self.window.schedule_page
        pending = []
        page._http = type("Deferred", (), {"fetch": lambda s, req, ok, err=None: pending.append(ok)})()
        page._cache.clear()
        page.set_channel(page.channels[0])  # KBS 요청 (보류)
        page.set_channel(page.channels[1])  # EBS 요청 (보류)
        pending[0](fixture("kbs_weekly.json"))  # KBS 응답이 먼저/늦게 도착
        self.assertIsNone(page.entries)  # EBS 응답을 기다리는 중이므로 반영되지 않음
        pending[1](fixture("ebs_schedule.html"))
        self.assertEqual(page.entries[0].title, "야사시이 초급 일본어")


if __name__ == "__main__":
    unittest.main()


class WindowStateTest(unittest.TestCase):
    def test_geometry_saved_on_close_and_restored(self):
        app = qapp()
        with tempfile.TemporaryDirectory() as tmp:
            state = WindowStateStore(Path(tmp) / "window.json")
            first = build_window(app, FakeHttp(), [], FavoritesStore(Path(tmp) / "fav.json"), window_state=state)
            first.resize(500, 700)
            first.show()
            app.processEvents()
            first.close()
            self.assertIsNotNone(state.load())

            second = build_window(app, FakeHttp(), [], FavoritesStore(Path(tmp) / "fav.json"), window_state=state)
            self.addCleanup(second.close)
            self.assertEqual((second.width(), second.height()), (500, 700))


class QuitTest(unittest.TestCase):
    def test_quit_app_stops_playback_and_hides_tray(self):
        app = qapp()
        with tempfile.TemporaryDirectory() as tmp:
            w = build_window(app, FakeHttp(), [], FavoritesStore(Path(tmp) / "fav.json"), use_tray=True)
            w.player._play_url = lambda url: None
            w.player.current = PLAIN
            w.show()
            w.quit_app()
            self.assertIsNone(w.player.current)
            self.assertFalse(w.tray.tray.isVisible())
            self.assertFalse(w.close_to_tray)
