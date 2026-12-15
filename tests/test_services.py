"""ProgramService / PlayerService 를 가짜 HTTP 로 검증한다 (네트워크·오디오 장치 불필요)."""
import json
import unittest
from datetime import date, datetime

from nadio.models import Channel, Program, Request
from nadio.providers import provider_for
from nadio.providers.arirang import PROGRAM_DETAIL_API
from nadio.providers.kbs import ONAIR_API
from nadio.services.player import PlayerService, PlayState
from nadio.services.programs import ProgramService
from nadio.ui.mini_player import status_text
from tests.support import FakeHttp, fixture, png_bytes, qapp

NOW = datetime(2026, 12, 15, 14, 30)
KBS = Channel("KBS 쿨FM", "kbs:25")
MBC_A = Channel("MBC 표준FM", "mbc:sfm")
MBC_B = Channel("MBC FM4U", "mbc:mfm")
EBS = Channel("EBS", "https://ebsonair.ebs.co.kr/x.m3u8")
ARIRANG = Channel("Arirang Radio", "https://amdlive.akamaized.net/arirang_3ch/x.m3u8")
PLAIN = Channel("기타", "https://other.example/live.m3u8")


def onair_routes() -> dict:
    sq = "https://img.arirang.com/sq.jpg"
    return {
        Request(ONAIR_API.format(code="25")): fixture("kbs_onair.json"),
        provider_for(MBC_A).onair_request(MBC_A, NOW): fixture("mbc_schedule.json"),
        provider_for(EBS).onair_request(EBS, NOW): fixture("ebs_onair.html"),
        provider_for(ARIRANG).onair_request(ARIRANG, NOW): fixture("arirang_schedule.json"),
        provider_for(ARIRANG).image_request(Program("", code="2024003R")): fixture("arirang_detail.json"),
        "https://programres.kbs.co.kr/r2026/gabi.jpg": png_bytes(),
        "https://img.imbc.com/fm4u.jpg": png_bytes(),
        "https://img.imbc.com/hd.jpg": png_bytes(),
        "https://static.ebs.co.kr/images//public/courses/2024/02/ba3b.jpg": png_bytes(),
        sq: png_bytes(),
    }


class ProgramServiceTest(unittest.TestCase):
    def setUp(self):
        qapp()
        self.http = FakeHttp(onair_routes())
        self.channels = [Channel(c.name, c.url) for c in (KBS, MBC_A, MBC_B, EBS, ARIRANG, PLAIN)]
        self.service = ProgramService(self.channels, self.http, clock=lambda: NOW)
        self.changed: list[str] = []
        self.service.changed.connect(lambda ch: self.changed.append(ch.name))

    def now_playing(self, name):
        return next(c for c in self.channels if c.name == name).now

    def test_titles_and_images_for_every_provider(self):
        self.service.refresh()
        expected = {
            "KBS 쿨FM": ("가비의 슈퍼라디오", "https://programres.kbs.co.kr/r2026/gabi.jpg"),
            "MBC 표준FM": ("손태진의 트로트라디오", "https://img.imbc.com/hd.jpg"),  # Picture 가 비면 HDPicture
            "MBC FM4U": ("두시의 데이트 안영미입니다", "https://img.imbc.com/fm4u.jpg"),
            "EBS": ("이승열의 세계 음악 기행(2부)", "https://static.ebs.co.kr/images//public/courses/2024/02/ba3b.jpg"),
            "Arirang Radio": ("HART ATTACK", "https://img.arirang.com/sq.jpg"),
        }
        for name, (title, image) in expected.items():
            now = self.now_playing(name)
            self.assertEqual(now.title, title, name)
            self.assertEqual(now.image_url, image, name)
            self.assertIsNotNone(now.pixmap, name)
        self.assertEqual(self.now_playing("기타").title, "")  # 방송사 없는 채널은 그대로

    def test_mbc_channels_share_one_schedule_request(self):
        self.service.refresh()
        mbc_url = provider_for(MBC_A).onair_request(MBC_A, NOW).url
        self.assertEqual(self.http.count(mbc_url), 1)

    def test_arirang_image_lookup_is_cached(self):
        self.service.refresh()
        self.service.refresh()
        self.assertEqual(self.http.count(PROGRAM_DETAIL_API), 1)

    def test_changed_signal_only_when_something_changes(self):
        self.service.refresh()
        first = len(self.changed)
        self.assertGreater(first, 0)
        self.service.refresh()  # 같은 응답 -> 변화 없음
        self.assertEqual(len(self.changed), first)

    def test_failed_image_is_retried_next_refresh(self):
        del self.http.routes["https://programres.kbs.co.kr/r2026/gabi.jpg"]
        self.service.refresh()
        kbs = self.now_playing("KBS 쿨FM")
        self.assertEqual((kbs.title, kbs.image_url, kbs.pixmap), ("가비의 슈퍼라디오", "", None))
        self.http.routes["https://programres.kbs.co.kr/r2026/gabi.jpg"] = png_bytes()
        self.service.refresh()
        self.assertIsNotNone(self.now_playing("KBS 쿨FM").pixmap)

    def test_empty_program_clears_image(self):
        self.service.refresh()
        self.http.routes[Request(ONAIR_API.format(code="25"))] = fixture("kbs_onair_empty.json")
        self.service.refresh()
        kbs = self.now_playing("KBS 쿨FM")
        self.assertEqual((kbs.title, kbs.image_url, kbs.pixmap), ("", "", None))

    def test_broken_response_keeps_previous_state(self):
        self.service.refresh()
        self.http.routes[Request(ONAIR_API.format(code="25"))] = b"<html>not json</html>"
        self.service.refresh()
        self.assertEqual(self.now_playing("KBS 쿨FM").title, "가비의 슈퍼라디오")


class PlayerServiceTest(unittest.TestCase):
    def setUp(self):
        qapp()
        self.played: list[str] = []

    def make(self, routes) -> PlayerService:
        service = PlayerService(FakeHttp(routes))
        service._play_url = self.played.append  # 실제 재생 대신 URL 만 기록
        return service

    def test_fixed_url_plays_immediately(self):
        service = self.make({})
        service.play(PLAIN)
        self.assertEqual(self.played, [PLAIN.url])
        self.assertIs(service.current, PLAIN)
        self.assertEqual(service.state, PlayState.CONNECTING)

    def test_tokenized_stream_is_resolved_before_playing(self):
        kbs_api = provider_for(KBS).stream_request(KBS)
        service = self.make({kbs_api: fixture("kbs_stream.json")})
        service.play(KBS)
        self.assertEqual(self.played, ["https://2fm-ad.gscdn.kbs.co.kr/2fm.m3u8?Policy=abc"])

    def test_network_error_becomes_error_state(self):
        service = self.make({})  # KBS API 응답 없음
        service.play(KBS)
        self.assertEqual(service.state, PlayState.ERROR)
        self.assertIn("404", service.error)
        self.assertEqual(self.played, [])

    def test_unparseable_stream_response_becomes_error_state(self):
        kbs_api = provider_for(KBS).stream_request(KBS)
        service = self.make({kbs_api: b"{}"})
        service.play(KBS)
        self.assertEqual(service.state, PlayState.ERROR)

    def test_late_response_for_previous_channel_is_ignored(self):
        kbs_api = provider_for(KBS).stream_request(KBS)
        pending = []
        service = PlayerService(type("Deferred", (), {"fetch": lambda s, req, ok, err=None: pending.append(ok)})())
        service._play_url = self.played.append
        service.play(KBS)
        service.play(PLAIN)  # 사용자가 다른 채널을 눌렀다
        pending[0](fixture("kbs_stream.json"))  # KBS 응답이 뒤늦게 도착
        self.assertEqual(self.played, [PLAIN.url])

    def test_channel_changed_signal(self):
        service = self.make({})
        seen = []
        service.channel_changed.connect(seen.append)
        service.play(PLAIN)
        self.assertEqual(seen, [PLAIN])


class StatusTextTest(unittest.TestCase):
    def test_texts(self):
        ch = Channel("EBS", "u")
        self.assertEqual(status_text(PlayState.CONNECTING, ch), "연결 중…")
        self.assertEqual(status_text(PlayState.BUFFERING, ch), "버퍼링…")
        self.assertEqual(status_text(PlayState.PLAYING, ch), "LIVE 재생 중")
        ch.now.title = "세계 음악 기행"
        self.assertEqual(status_text(PlayState.PLAYING, ch), "세계 음악 기행")
        self.assertEqual(status_text(PlayState.PAUSED, ch), "일시정지")
        self.assertEqual(status_text(PlayState.ERROR, ch, "timeout"), "오류: timeout")
        self.assertIsNone(status_text(PlayState.STOPPED, ch))


if __name__ == "__main__":
    unittest.main()
