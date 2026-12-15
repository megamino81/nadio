"""시간/요일 헬퍼. 라디오 편성은 24시를 넘는 시각(25:00 등)을 쓰므로 분 단위 정수로 다룬다."""
from __future__ import annotations

from datetime import date, datetime

WEEKDAYS = "월화수목금토일"


def weekday_char(day: date) -> str:
    return WEEKDAYS[day.weekday()]


def hhmm_to_minutes(text: str) -> int:
    """'0500', '05000000', '2530' -> 자정 기준 분. 앞 4자리(HHMM)만 쓴다."""
    return int(text[:2]) * 60 + int(text[2:4])


def minutes_of(moment: datetime) -> int:
    return moment.hour * 60 + moment.minute


def format_minutes(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"
