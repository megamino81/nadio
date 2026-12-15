import json
import tempfile
import unittest
from pathlib import Path

from nadio.models import Channel
from nadio.store import FavoritesStore, WindowStateStore, load_channels, parse_channels
from nadio.config import URLS_FILE


class ParseChannelsTest(unittest.TestCase):
    def test_name_then_url(self):
        text = """# 주석
EBS
https://ebsonair.ebs.co.kr/a.m3u8

KBS 쿨FM
kbs:25
MBC FM4U
mbc:mfm
"""
        self.assertEqual(parse_channels(text), [
            Channel("EBS", "https://ebsonair.ebs.co.kr/a.m3u8"),
            Channel("KBS 쿨FM", "kbs:25"),
            Channel("MBC FM4U", "mbc:mfm"),
        ])

    def test_only_first_url_per_name_and_comments_inside(self):
        text = "Arirang Radio\n# 대체 주소\n# https://x/master.m3u8\nhttps://x/chunk.m3u8\nhttps://x/second.m3u8\n"
        self.assertEqual(parse_channels(text), [Channel("Arirang Radio", "https://x/chunk.m3u8")])

    def test_url_without_name_is_ignored(self):
        self.assertEqual(parse_channels("https://x/y.m3u8\n"), [])

    def test_name_with_colon_and_space_is_still_a_name(self):
        self.assertEqual(parse_channels("KBS: 1라디오\nkbs:21\n"), [Channel("KBS: 1라디오", "kbs:21")])

    def test_project_urls_file_loads(self):
        names = [c.name for c in load_channels(URLS_FILE)]
        self.assertIn("EBS", names)
        self.assertIn("Arirang Radio", names)


class ChannelTest(unittest.TestCase):
    def test_scheme_and_arg(self):
        self.assertEqual((Channel("a", "kbs:21").scheme, Channel("a", "kbs:21").arg), ("kbs", "21"))
        http = Channel("a", "https://x/y?z=1:2")
        self.assertEqual((http.scheme, http.arg, http.is_http), ("https", "", True))


class FavoritesStoreTest(unittest.TestCase):
    def test_toggle_persists(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "fav.json"
            store = FavoritesStore(path)
            self.assertEqual(store.names, set())
            self.assertTrue(store.toggle("EBS"))
            self.assertIn("EBS", store)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), ["EBS"])
            self.assertEqual(FavoritesStore(path).names, {"EBS"})  # 다시 열어도 유지
            self.assertFalse(store.toggle("EBS"))
            self.assertEqual(FavoritesStore(path).names, set())

    def test_broken_file_means_empty(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "fav.json"
            for broken in ("not json", "123", '{"a": 1}'):
                path.write_text(broken, encoding="utf-8")
                self.assertEqual(FavoritesStore(path).names, set() if broken != '{"a": 1}' else {"a"})


if __name__ == "__main__":
    unittest.main()


class WindowStateStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "window.json"

    def test_round_trip(self):
        WindowStateStore(self.path).save(b"\x01\x02geometry")
        self.assertEqual(WindowStateStore(self.path).load(), b"\x01\x02geometry")

    def test_missing_or_broken_file_is_none(self):
        self.assertIsNone(WindowStateStore(self.path).load())
        self.path.write_text("not json", encoding="utf-8")
        self.assertIsNone(WindowStateStore(self.path).load())
        self.path.write_text('{"geometry": 3}', encoding="utf-8")
        self.assertIsNone(WindowStateStore(self.path).load())

    def test_unwritable_path_is_ignored(self):
        WindowStateStore(Path(self.tmp.name) / "no" / "dir" / "window.json").save(b"x")
