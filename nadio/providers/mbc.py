"""MBC 라디오. URLs.txt 에는 'mbc:<코드>' 로 적는다. 코드: sfm=표준FM mfm=FM4U chm=채널M"""
from __future__ import annotations

import json
from datetime import date, datetime

from ..models import Channel, Entry, Program, Request
from ..timeutil import hhmm_to_minutes, weekday_char
from .base import Provider

STREAM_API = "https://sminiplay.imbc.com/aacplay.ashx?channel={code}&agent=webapp"
SCHEDULE_API = "https://miniapi.imbc.com/Schedule/schedulelist?rtype=json&sdate={d}&edate={d}"
CHANNEL_NAMES = {"sfm": "STFM", "mfm": "FM4U", "chm": "CHAM"}  # URLs.txt 코드 -> 편성 API 의 Channel 값


class MbcProvider(Provider):
    name = "mbc"

    def matches(self, channel: Channel) -> bool:
        return channel.scheme == "mbc"

    @staticmethod
    def _channel_name(channel: Channel) -> str:
        return CHANNEL_NAMES.get(channel.arg.lower(), channel.arg)

    def stream_request(self, channel):
        return Request(STREAM_API.format(code=channel.arg))

    def parse_stream(self, channel, body):
        return body.decode("utf-8").strip()

    # 편성 API 는 한 주치(요일별 LiveDays)를 한꺼번에 주므로 '지금'과 '편성표' 가 같은 요청을 쓴다.
    def onair_request(self, channel, now: datetime):
        return Request(SCHEDULE_API.format(d=now.strftime("%Y%m%d")))

    def schedule_request(self, channel, day: date):
        return Request(SCHEDULE_API.format(d=day.strftime("%Y%m%d")))

    def parse_onair(self, channel, body, now):
        name, hhmm, day = self._channel_name(channel), now.strftime("%H%M"), weekday_char(now.date())
        for x in json.loads(body):
            end = "2400" if x["EndTime"] == "0000" else x["EndTime"]
            if x["Channel"] == name and x["LiveDays"] == day and x["StartTime"] <= hhmm < end:
                return Program(x["ProgramTitle"] or "", x.get("Picture") or x.get("HDPicture") or "")
        return Program("")

    def parse_schedule(self, channel, body, day) -> list[Entry]:
        name, wd = self._channel_name(channel), weekday_char(day)
        out = [Entry(hhmm_to_minutes(x["StartTime"]), x["ProgramTitle"] or "",
                     x.get("PCHomePageURL") or x.get("HomePageUrl") or "")
               for x in json.loads(body) if x["Channel"] == name and x["LiveDays"] == wd]
        return sorted(out, key=lambda e: e.start)
