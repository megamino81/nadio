"""아리랑 라디오.

사이트 프런트엔드가 쓰는 방식 그대로, 아리랑 자체 백엔드(/v1.0/open/...)에 요청한다.
편성은 백엔드가 내부 BIS API 를 대신 호출해 준다. 비공식 경로라 구조가 바뀌면 깨질 수 있다.
"""
from __future__ import annotations

import json
from datetime import date, datetime

from ..models import Channel, Entry, Program, Request, current_index
from ..timeutil import hhmm_to_minutes, minutes_of
from .base import Provider

PROXY_API = "https://www.arirang.com/v1.0/open/external/proxy"
PROGRAM_DETAIL_API = "https://www.arirang.com/v1.0/open/program/detail"
BIS_SCHEDULE_URL = "https://script.arirang.com/api/v1/bis/listScheduleV3.do"
RADIO_CHANNEL_ID = "CH_R"
IMAGE_PREFERENCE = ("square", "mobile", "horizontal", "pc", "vertical")  # 카드에 어울리는 순서


class ArirangProvider(Provider):
    name = "arirang"

    def matches(self, channel: Channel) -> bool:
        return "arirang" in channel.url.lower()

    def schedule_request(self, channel, day: date):
        body = {"address": BIS_SCHEDULE_URL, "method": "POST", "headers": {},
                "body": {"data": {"dmParam": {"chanId": RADIO_CHANNEL_ID,
                                              "broadYmd": day.strftime("%Y%m%d"), "planNo": "1"}}}}
        return Request(PROXY_API, json.dumps(body).encode())

    def parse_schedule(self, channel, body, day) -> list[Entry]:
        items = json.loads(body)["responseBody"]["dsSchWeek"]
        out = [Entry(hhmm_to_minutes(x["broadHm"]), (x.get("displayNm") or x.get("pgmOnm") or "").strip(),
                     code=x.get("pgmCd") or "") for x in items]
        return sorted(out, key=lambda e: e.start)

    # 현재 프로그램은 오늘 편성표에서 고른다.
    def onair_request(self, channel, now: datetime):
        return self.schedule_request(channel, now.date())

    def parse_onair(self, channel, body, now):
        entries = self.parse_schedule(channel, body, now.date())
        idx = current_index(entries, minutes_of(now))
        if idx is None:
            return None
        return Program(entries[idx].title, code=entries[idx].code)

    # 이미지는 프로그램 상세 API 로 따로 받는다.
    def image_request(self, program: Program):
        if not program.code:
            return None
        return Request(PROGRAM_DETAIL_API, json.dumps({"bis_program_code": program.code}).encode())

    def parse_image(self, body: bytes) -> str:
        images = {i.get("type"): i.get("url") for i in json.loads(body).get("image", []) if i.get("url")}
        for kind in IMAGE_PREFERENCE:
            if kind in images:
                return images[kind]
        return next(iter(images.values()), "")
