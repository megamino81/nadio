"""YTN 라디오 (FM 94.5). 공식 API 가 없어 웹페이지 HTML 을 읽는다 (페이지 구조가 바뀌면 깨질 수 있다).

- 현재 프로그램 / 편성표: 일일 편성표 페이지 (같은 날의 두 요청이 같아 한 번만 보낸다)
- 이미지: 프로그램 페이지의 og:image (프로그램 코드 s_mcd 로 조회). 코드가 없는 프로그램(YTN24 등)은 이미지가 없다.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from html import unescape

from ..models import Channel, Entry, Program, Request, current_index
from ..timeutil import minutes_of
from .base import Provider

BASE = "https://radio.ytn.co.kr"
SCHEDULE_PAGE = BASE + "/schedule/daily.php?ymd={d}"
PROGRAM_PAGE = BASE + "/program/program_main.php?s_mcd={code}"

_ROW = re.compile(r'<div class="time">(\d\d):(\d\d) -</div>\s*<div class="name">(.*?)</div>', re.S)
_LINK = re.compile(r"<a href=['\"]([^'\"]*s_mcd=(\w+)[^'\"]*)['\"][^>]*>(.*?)</a>", re.S)
_OG_IMAGE = re.compile(r"og:image['\"]\s+content=['\"]([^'\"]*)['\"]")
_TAG = re.compile(r"<[^>]+>")


def _clean(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(_TAG.sub("", html))).strip()


class YtnProvider(Provider):
    name = "ytn"

    def matches(self, channel: Channel) -> bool:
        return "ytn.co.kr" in channel.url.lower()

    def schedule_request(self, channel, day: date):
        return Request(SCHEDULE_PAGE.format(d=day.strftime("%Y%m%d")))

    def onair_request(self, channel, now: datetime):
        return self.schedule_request(channel, now.date())

    def parse_schedule(self, channel, body, day) -> list[Entry]:
        out = []
        for h, m, name in _ROW.findall(body.decode("utf-8", "replace")):
            link = _LINK.search(name)
            if link:
                out.append(Entry(int(h) * 60 + int(m), _clean(link.group(3)), BASE + link.group(1), link.group(2)))
            elif _clean(name):
                out.append(Entry(int(h) * 60 + int(m), _clean(name)))
        return sorted(out, key=lambda e: e.start)

    def parse_onair(self, channel, body, now):
        entries = self.parse_schedule(channel, body, now.date())
        idx = current_index(entries, minutes_of(now))
        if idx is None:
            return Program("")
        return Program(entries[idx].title, code=entries[idx].code)

    def image_request(self, program: Program):
        return Request(PROGRAM_PAGE.format(code=program.code)) if program.code else None

    def parse_image(self, body: bytes) -> str:
        m = _OG_IMAGE.search(body.decode("utf-8", "replace"))
        url = m.group(1) if m else ""
        return "" if not url or url.endswith("/") else url  # 이미지가 없는 프로그램은 폴더 주소만 온다
