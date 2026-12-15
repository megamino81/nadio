"""EBS FM. 공식 API 가 없어 웹페이지 HTML 을 읽는다 (페이지 구조가 바뀌면 깨질 수 있다)."""
from __future__ import annotations

import re
from datetime import date, datetime

from ..models import Channel, Entry, Program, Request
from .base import Provider

ONAIR_PAGE = "https://www.ebs.co.kr/radio/home/mainOnair"
SCHEDULE_PAGE = "https://www.ebs.co.kr/schedule?channelCd=RADIO&date={d}&onor=RADIO"

_ONAIR_IMAGE = re.compile(r'class="img_area[^"]*"[^>]*>.*?<img\s+src="([^"]+)"\s+alt="([^"]*)"', re.S)
_ONAIR_TITLE = re.compile(r'class="info_broad".*?<strong>(.*?)</strong>', re.S)
_TIME = re.compile(r"<span>(\d\d):(\d\d)</span>")
_TITLE = re.compile(r"<strong>(.*?)</strong>", re.S)
_HOME = re.compile(r'<a href="([^"]+)"\s+class="homepage"')


class EbsProvider(Provider):
    name = "ebs"

    def matches(self, channel: Channel) -> bool:
        return "ebs.co.kr" in channel.url.lower()

    def onair_request(self, channel, now: datetime):
        return Request(ONAIR_PAGE)

    def parse_onair(self, channel, body, now):
        """첫 img_area 블록이 현재 방송 중인 프로그램이다."""
        html = body.decode("utf-8", "replace")
        m = _ONAIR_IMAGE.search(html)
        if m:
            return Program(m.group(2).strip(), m.group(1))
        t = _ONAIR_TITLE.search(html)
        return Program(t.group(1).strip() if t else "")

    def schedule_request(self, channel, day: date):
        return Request(SCHEDULE_PAGE.format(d=day.strftime("%Y%m%d")))

    def parse_schedule(self, channel, body, day) -> list[Entry]:
        out = []
        for seg in body.decode("utf-8", "replace").split('<div class="time">')[1:]:
            t, n = _TIME.search(seg), _TITLE.search(seg)
            if not (t and n):
                continue
            title = re.sub(r"\s+", " ", n.group(1)).strip()
            if title.startswith("정파"):  # 방송 종료 구간
                continue
            hp = _HOME.search(seg)
            home = hp.group(1) if hp else ""
            if home.startswith("//"):
                home = "https:" + home
            out.append(Entry(int(t.group(1)) * 60 + int(t.group(2)), title, home))
        return sorted(out, key=lambda e: e.start)
