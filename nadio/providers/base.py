"""방송사(Provider) 공통 인터페이스.

Provider 는 '어떤 요청을 보낼지' 와 '응답을 어떻게 읽을지' 만 안다. 실제 네트워크 호출과 Qt 는 모른다.
지원하지 않는 기능은 *_request 가 None 을 돌려준다.
"""
from __future__ import annotations

from datetime import date, datetime

from ..models import Channel, Entry, Program, Request

# 응답 형식이 바뀌어 파싱에 실패했을 때 나오는 예외들 (호출 쪽에서 '정보 없음'으로 처리)
PARSE_ERRORS = (ValueError, KeyError, IndexError, TypeError)


class Provider:
    name = ""

    def matches(self, channel: Channel) -> bool:
        raise NotImplementedError

    # --- 스트림 주소 (토큰이 붙어 만료되는 방송사만 구현) ---
    def stream_request(self, channel: Channel) -> Request | None:
        return None

    def parse_stream(self, channel: Channel, body: bytes) -> str:
        raise NotImplementedError

    # --- 지금 방송 중인 프로그램 ---
    def onair_request(self, channel: Channel, now: datetime) -> Request | None:
        return None

    def parse_onair(self, channel: Channel, body: bytes, now: datetime) -> Program | None:
        """None 이면 '알 수 없음'(기존 표시 유지), Program('') 이면 '현재 방송 정보 없음'."""
        raise NotImplementedError

    # --- 편성표 ---
    def schedule_request(self, channel: Channel, day: date) -> Request | None:
        return None

    def parse_schedule(self, channel: Channel, body: bytes, day: date) -> list[Entry]:
        raise NotImplementedError

    # --- 프로그램 이미지를 별도 API 로 조회해야 하는 방송사 ---
    def image_request(self, program: Program) -> Request | None:
        return None

    def parse_image(self, body: bytes) -> str:
        return ""
