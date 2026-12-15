"""CBS FM (표준FM 98.1 / 음악FM 93.9). 공식 API 가 없어 홈페이지가 쓰는 데이터를 읽는다 (구조가 바뀌면 깨질 수 있다).

- 현재 프로그램 + 이미지: /schedule/all/ajax (오늘 편성 JSON)
- 편성표: /schedule HTML (요청한 날짜가 포함된 한 주치)
스트림 주소에 'cbs939' 가 들어 있으면 음악FM, 아니면 표준FM 으로 본다.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from html import unescape

from ..models import Channel, Entry, Program, Request
from ..timeutil import hhmm_to_minutes
from .base import Provider

BASE = "https://www.cbs.co.kr"
ONAIR_API = BASE + "/schedule/all/ajax"
SCHEDULE_PAGE = BASE + "/schedule?type={t}&date={d}"

_DAY = re.compile(r'data-fulldate="(\d{8})">\s*<ul class="time-table">')
_ROW = re.compile(r'<li class="slide[^"]*">(.*?)</li>', re.S)
_TIME = re.compile(r'<div class="time">(\d\d):(\d\d)</div>')
_PROGRAM = re.compile(r'<div class="program[^"]*">(.*?)</div>', re.S)
_LINK = re.compile(r'<a href="([^"]*)"[^>]*>(.*?)</a>', re.S)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_TAG = re.compile(r"<[^>]+>")


def _absolute(path: str) -> str:
    return BASE + path if path.startswith("/") else path


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(_TAG.sub("", _COMMENT.sub("", html)))).strip()


class CbsProvider(Provider):
    name = "cbs"

    def matches(self, channel: Channel) -> bool:
        return "cbs.co.kr" in channel.url.lower()

    @staticmethod
    def _kind(channel: Channel) -> str:
        return "musicfm" if "cbs939" in channel.url.lower() else "fm"

    def onair_request(self, channel, now: datetime):
        return Request(ONAIR_API)

    def parse_onair(self, channel, body, now):
        hhmm = now.strftime("%H:%M")
        for x in json.loads(body)[self._kind(channel)]:
            if x["startTime"] <= hhmm < x["endTime"]:
                prog = x.get("program") or {}
                image = prog.get("image") or {}
                path = image.get("vod") or image.get("radioProfil") or ""
                return Program((prog.get("name") or x.get("name") or "").strip(), _absolute(path) if path else "")
        return Program("")

    def schedule_request(self, channel, day: date):
        return Request(SCHEDULE_PAGE.format(t=self._kind(channel), d=day.strftime("%Y%m%d")))

    def parse_schedule(self, channel, body, day) -> list[Entry]:
        html, want = body.decode("utf-8", "replace"), day.strftime("%Y%m%d")
        marks = list(_DAY.finditer(html))
        out = []
        for i, m in enumerate(marks):
            if m.group(1) != want:
                continue
            block = html[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(html)]
            for row in _ROW.findall(block):
                t, p = _TIME.search(row), _PROGRAM.search(row)
                if not (t and p):
                    continue
                link = _LINK.search(p.group(1))
                title = _text(link.group(2) if link else p.group(1).split('<div class="mc">')[0])
                if title:
                    out.append(Entry(hhmm_to_minutes(t.group(1) + t.group(2)), title, _absolute(link.group(1)) if link else ""))
        return sorted(out, key=lambda e: e.start)
