"""KBS 라디오. URLs.txt 에는 'kbs:<채널코드>' 로 적는다.

코드: 21=1라디오 22=2라디오 23=3라디오 24=1FM 25=쿨FM 26=한민족방송
"""
from __future__ import annotations

import json
from datetime import date, datetime

from ..models import Channel, Entry, Program, Request
from ..timeutil import hhmm_to_minutes
from .base import Provider

STREAM_API = "https://cfpwwwapi.kbs.co.kr/api/v1/landing/live/channel_code/{code}"
ONAIR_API = ("https://static.api.kbs.co.kr/mediafactory/v1/schedule/onair_now"
             "?rtype=json&local_station_code=00&channel_code={code}")
WEEKLY_API = ("https://static.api.kbs.co.kr/mediafactory/v1/schedule/weekly?rtype=json"
              "&local_station_code=00&channel_code={code}"
              "&program_planned_date_from={d}&program_planned_date_to={d}")


class KbsProvider(Provider):
    name = "kbs"

    def matches(self, channel: Channel) -> bool:
        return channel.scheme == "kbs"

    def stream_request(self, channel):
        return Request(STREAM_API.format(code=channel.arg))

    def parse_stream(self, channel, body):
        return json.loads(body)["channel_item"][0]["service_url"]

    def onair_request(self, channel, now: datetime):
        return Request(ONAIR_API.format(code=channel.arg))

    def parse_onair(self, channel, body, now):
        schedules = json.loads(body)[0]["schedules"]
        if not schedules:
            return Program("")
        sc = schedules[0]
        return Program(sc.get("program_title") or "", sc.get("image_w") or "")

    def schedule_request(self, channel, day: date):
        return Request(WEEKLY_API.format(code=channel.arg, d=day.strftime("%Y%m%d")))

    def parse_schedule(self, channel, body, day) -> list[Entry]:
        out = []
        for one_day in json.loads(body):
            for sc in one_day.get("schedules", []):
                out.append(Entry(hhmm_to_minutes(sc["program_planned_start_time"]),
                                 sc.get("program_title") or "", sc.get("homepage_url") or ""))
        return sorted(out, key=lambda e: e.start)
