"""방송사 파서 테스트. 기대값(golden.json)은 리팩토링 전 코드의 출력을 그대로 저장한 것이다."""
import json
import unittest
from datetime import date, datetime

from nadio.models import Channel, Program, current_index
from nadio.providers import provider_for
from nadio.providers.arirang import PROGRAM_DETAIL_API, PROXY_API
from nadio.ui.theme import channel_palette
from tests.support import fixture, golden

G = golden()
TUE = date(2026, 12, 15)  # 화요일
NOW = datetime(2026, 12, 15, 14, 30)

KBS = Channel("KBS 쿨FM", "kbs:25")
MBC_FM4U = Channel("MBC FM4U", "mbc:mfm")
MBC_SFM = Channel("MBC 표준FM", "mbc:sfm")
MBC_CHM = Channel("MBC 채널M", "mbc:chm")
EBS = Channel("EBS", "https://ebsonair.ebs.co.kr/fmradiofamilypc/x.m3u8")
ARIRANG = Channel("Arirang Radio", "https://amdlive.akamaized.net/arirang_3ch/x.m3u8")
YTN = Channel("YTN 라디오", "https://radiolive.ytn.co.kr/radio/_definst_/20211118_fmlive/playlist.m3u8")
CBS_FM = Channel("CBS 표준FM", "https://m-aac.cbs.co.kr/mweb_cbs981/_definst_/cbs981.stream/playlist.m3u8")
CBS_MUSIC = Channel("CBS 음악FM", "https://m-aac.cbs.co.kr/mweb_cbs939/_definst_/cbs939.stream/playlist.m3u8")


def entries(provider, ch, body, day=TUE):
    return [[e.start, e.title, e.home, e.code] for e in provider.parse_schedule(ch, body, day)]


class ProviderLookupTest(unittest.TestCase):
    def test_provider_per_channel(self):
        self.assertEqual(provider_for(KBS).name, "kbs")
        self.assertEqual(provider_for(MBC_SFM).name, "mbc")
        self.assertEqual(provider_for(EBS).name, "ebs")
        self.assertEqual(provider_for(ARIRANG).name, "arirang")
        self.assertEqual(provider_for(CBS_FM).name, "cbs")
        self.assertEqual(provider_for(YTN).name, "ytn")
        self.assertIsNone(provider_for(Channel("기타", "https://other.example/x.m3u8")))

    def test_urls_match_before_refactor(self):
        for url, (expected,) in G["urls"].items():
            ch = Channel("x", url)
            provider = provider_for(ch)
            request = provider.schedule_request(ch, TUE) if provider else None
            self.assertEqual(request.url if request else None, expected, url)

    def test_stream_requests(self):
        for url, expected in G["resolver"].items():
            ch = Channel("x", url)
            provider = provider_for(ch)
            request = provider.stream_request(ch) if provider else None
            self.assertEqual(request.url if request else None, expected and expected[0], url)

    def test_channel_palette(self):
        for name, expected in G["palette"].items():
            self.assertEqual(list(channel_palette(name)), expected, name)


class KbsTest(unittest.TestCase):
    p = provider_for(KBS)

    def test_stream(self):
        self.assertEqual(self.p.parse_stream(KBS, fixture("kbs_stream.json")), G["kbs_stream"])

    def test_onair(self):
        prog = self.p.parse_onair(KBS, fixture("kbs_onair.json"), NOW)
        self.assertEqual([prog.title, prog.image_url], G["kbs_onair"])

    def test_onair_empty(self):
        prog = self.p.parse_onair(KBS, fixture("kbs_onair_empty.json"), NOW)
        self.assertEqual([prog.title, prog.image_url], G["kbs_onair_empty"])

    def test_schedule_sorted_with_28h_time(self):
        self.assertEqual(entries(self.p, KBS, fixture("kbs_weekly.json")), G["kbs_schedule"])


class MbcTest(unittest.TestCase):
    p = provider_for(MBC_SFM)
    body = fixture("mbc_schedule.json")

    def test_stream(self):
        self.assertEqual(self.p.parse_stream(MBC_FM4U, fixture("mbc_stream.txt")), G["mbc_stream"])

    def onair(self, ch, now):
        prog = self.p.parse_onair(ch, self.body, now)
        return [prog.title, prog.image_url]

    def test_onair_cases(self):
        cases = {
            "fm4u": (MBC_FM4U, NOW),
            "stfm_1425": (MBC_SFM, datetime(2026, 12, 15, 14, 25)),  # 화요일은 14:20 시작
            "stfm_2330": (MBC_SFM, datetime(2026, 12, 15, 23, 30)),  # EndTime '0000' = 자정
            "stfm_sat": (MBC_SFM, datetime(2026, 12, 19, 14, 15)),  # 토요일은 14:10 시작
            "none": (MBC_SFM, datetime(2026, 12, 15, 4, 0)),  # 방송 없는 시간대
            "cham": (MBC_CHM, NOW),
        }
        for key, (ch, now) in cases.items():
            self.assertEqual(self.onair(ch, now), G["mbc_onair_" + key], key)

    def test_schedule_filters_channel_and_weekday(self):
        self.assertEqual(entries(self.p, MBC_SFM, self.body), G["mbc_schedule_stfm_tue"])
        self.assertEqual(entries(self.p, MBC_SFM, self.body, date(2026, 12, 19)), G["mbc_schedule_stfm_sat"])
        self.assertEqual(entries(self.p, MBC_FM4U, self.body), G["mbc_schedule_fm4u_tue"])

    def test_onair_and_schedule_share_one_request(self):
        """같은 날의 '지금' 요청과 '편성표' 요청이 같아야 ProgramService 가 한 번만 보낸다."""
        self.assertEqual(self.p.onair_request(MBC_SFM, NOW), self.p.schedule_request(MBC_FM4U, TUE))


class EbsTest(unittest.TestCase):
    p = provider_for(EBS)

    def test_onair_with_image(self):
        prog = self.p.parse_onair(EBS, fixture("ebs_onair.html"), NOW)
        self.assertEqual([prog.title, prog.image_url], G["ebs_onair"])

    def test_onair_title_only(self):
        prog = self.p.parse_onair(EBS, fixture("ebs_onair_noimg.html"), NOW)
        self.assertEqual([prog.title, prog.image_url], G["ebs_onair_noimg"])

    def test_schedule_skips_off_air_and_fixes_protocol_relative_home(self):
        self.assertEqual(entries(self.p, EBS, fixture("ebs_schedule.html")), G["ebs_schedule"])


class CbsTest(unittest.TestCase):
    p = provider_for(CBS_FM)
    onair = fixture("cbs_onair.json")
    schedule = fixture("cbs_schedule.html")

    def test_onair_per_channel_with_absolute_image(self):
        fm = self.p.parse_onair(CBS_FM, self.onair, NOW)
        music = self.p.parse_onair(CBS_MUSIC, self.onair, NOW)
        self.assertEqual(fm.title, "송인찬의 어떤가요")
        self.assertEqual(music.title, "한동준의 FM POPS")
        self.assertTrue(fm.image_url.startswith("https://www.cbs.co.kr/data/cbs/"))

    def test_onair_rerun_without_program_info_has_no_image(self):
        prog = self.p.parse_onair(CBS_FM, self.onair, datetime(2026, 12, 15, 1, 0))
        self.assertEqual((prog.title, prog.image_url), ("최정원의 당신을 향한 노래 (재)", ""))

    def test_onair_boundary_belongs_to_next_program(self):
        prog = self.p.parse_onair(CBS_FM, self.onair, datetime(2026, 12, 15, 14, 5))
        self.assertEqual(prog.title, "송인찬의 어떤가요")

    def test_schedule_requests_per_channel_and_day(self):
        self.assertEqual(self.p.schedule_request(CBS_FM, TUE).url, "https://www.cbs.co.kr/schedule?type=fm&date=20261215")
        self.assertEqual(self.p.schedule_request(CBS_MUSIC, TUE).url, "https://www.cbs.co.kr/schedule?type=musicfm&date=20261215")

    def test_schedule_picks_requested_day_sorted_with_absolute_links(self):
        got = self.p.parse_schedule(CBS_FM, self.schedule, TUE)
        self.assertEqual(len(got), 38)
        self.assertEqual([got[0].start, got[0].title, got[0].home], [0, "최정원의 당신을 향한 노래 (재)", ""])
        self.assertEqual([got[3].start, got[3].title, got[3].home],
                         [240, "새아침입니다", "https://www.cbs.co.kr/program/home/cbs_P000225"])
        self.assertEqual([e.start for e in got], sorted(e.start for e in got))

    def test_schedule_other_day_and_missing_day(self):
        self.assertTrue(self.p.parse_schedule(CBS_FM, self.schedule, date(2026, 12, 16)))
        self.assertEqual(self.p.parse_schedule(CBS_FM, self.schedule, date(2026, 12, 20)), [])


class YtnTest(unittest.TestCase):
    p = provider_for(YTN)
    schedule = fixture("ytn_schedule.html")

    def test_schedule_with_and_without_program_codes(self):
        got = self.p.parse_schedule(YTN, self.schedule, TUE)
        self.assertEqual(len(got), 66)
        self.assertEqual([got[0].start, got[0].title, got[0].code], [0, "YTN24", ""])
        self.assertEqual([got[1].start, got[1].title, got[1].code], [20, "한밤의 BGM 여행 1부", "0240"])
        self.assertEqual(got[1].home, "https://radio.ytn.co.kr/program/program_main.php?s_mcd=0240")
        self.assertEqual([e.start for e in got], sorted(e.start for e in got))

    def test_onair_and_schedule_share_one_request(self):
        self.assertEqual(self.p.onair_request(YTN, NOW), self.p.schedule_request(YTN, TUE))
        self.assertTrue(self.p.schedule_request(YTN, TUE).url.endswith("ymd=20261215"))

    def test_onair_keeps_code_for_image_lookup(self):
        prog = self.p.parse_onair(YTN, self.schedule, datetime(2026, 12, 15, 23, 39))
        self.assertEqual((prog.title, prog.code), ("톡톡! 뉴스와 상식", "0245"))
        self.assertEqual(self.p.image_request(prog).url, "https://radio.ytn.co.kr/program/program_main.php?s_mcd=0245")

    def test_onair_without_code_has_no_image_request(self):
        prog = self.p.parse_onair(YTN, self.schedule, datetime(2026, 12, 15, 0, 5))
        self.assertEqual((prog.title, prog.code), ("YTN24", ""))
        self.assertIsNone(self.p.image_request(prog))

    def test_parse_image(self):
        self.assertEqual(self.p.parse_image(fixture("ytn_program.html")),
                         "https://imgradio.ytn.co.kr/program_info/pro_img6_0245.jpg")
        self.assertEqual(self.p.parse_image(fixture("ytn_program_noimg.html")), "")


class ArirangTest(unittest.TestCase):
    p = provider_for(ARIRANG)

    def test_schedule_request_body(self):
        req = self.p.schedule_request(ARIRANG, TUE)
        self.assertEqual(req.url, PROXY_API)
        self.assertEqual(json.loads(req.body), G["arirang_body"])

    def test_schedule(self):
        self.assertEqual(entries(self.p, ARIRANG, fixture("arirang_schedule.json")), G["arirang_schedule"])

    def test_onair_picks_current_entry_and_keeps_code(self):
        prog = self.p.parse_onair(ARIRANG, fixture("arirang_schedule.json"), NOW)
        self.assertEqual((prog.title, prog.code, prog.image_url), ("HART ATTACK", "2024003R", ""))

    def test_onair_before_first_program_is_unknown(self):
        """첫 방송(14:00) 이전이면 현재 프로그램을 알 수 없다 -> None (기존 표시 유지)."""
        data = json.loads(fixture("arirang_schedule.json"))
        data["responseBody"]["dsSchWeek"] = [x for x in data["responseBody"]["dsSchWeek"] if x["broadHm"] >= "1400"]
        body = json.dumps(data).encode()
        self.assertIsNone(self.p.parse_onair(ARIRANG, body, datetime(2026, 12, 15, 9, 0)))
        self.assertEqual(self.p.parse_onair(ARIRANG, body, datetime(2026, 12, 15, 14, 0)).title, "HART ATTACK")

    def test_image_lookup(self):
        req = self.p.image_request(Program("HART ATTACK", code="2024003R"))
        self.assertEqual(req.url, PROGRAM_DETAIL_API)
        self.assertEqual(json.loads(req.body), {"bis_program_code": "2024003R"})
        self.assertIsNone(self.p.image_request(Program("뉴스")))  # 코드 없으면 조회 안 함
        self.assertEqual(self.p.parse_image(fixture("arirang_detail.json")), G["arirang_image"])
        self.assertEqual(self.p.parse_image(fixture("arirang_detail_noimg.json")), G["arirang_image_none"])


class CurrentIndexTest(unittest.TestCase):
    def test_matches_before_refactor(self):
        es = provider_for(ARIRANG).parse_schedule(ARIRANG, fixture("arirang_schedule.json"), TUE)
        for minute, expected in G["current_index"].items():
            self.assertEqual(current_index(es, int(minute)), expected, minute)

    def test_none_before_first_entry(self):
        es = provider_for(KBS).parse_schedule(KBS, fixture("kbs_weekly.json"), TUE)  # 첫 방송 05:00
        self.assertIsNone(current_index(es, 4 * 60))
        self.assertEqual(current_index(es, 5 * 60), 0)


if __name__ == "__main__":
    unittest.main()
