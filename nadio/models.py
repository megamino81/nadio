"""순수 데이터 모델 (Qt 에 의존하지 않는다)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .timeutil import format_minutes


@dataclass(frozen=True)
class Request:
    """HTTP 요청. body 가 None 이면 GET, 있으면 JSON POST. (해시 가능 -> 같은 요청 묶기에 사용)"""
    url: str
    body: bytes | None = None


@dataclass
class Program:
    """방송사 API 가 알려준 '지금 방송 중인 프로그램'."""
    title: str
    image_url: str = ""
    code: str = ""  # 이미지를 따로 조회해야 하는 방송사(아리랑)용 프로그램 코드


@dataclass
class NowPlaying:
    """채널 카드에 표시할 현재 프로그램 상태. pixmap 은 UI 계층이 채운다."""
    title: str = ""
    image_url: str = ""
    pixmap: Any = None  # QPixmap | None


@dataclass
class Entry:
    """편성표 한 줄."""
    start: int  # 자정 기준 분. 24시 이후 편성(예: EBS 25:00)은 1440 이상
    title: str
    home: str = ""
    code: str = ""  # 방송사별 프로그램 코드 (아리랑: pgmCd)

    @property
    def time_text(self) -> str:
        return format_minutes(self.start)


@dataclass
class Channel:
    name: str
    url: str  # URLs.txt 의 값: 고정 스트림 URL 또는 'kbs:21' / 'mbc:mfm' 같은 지정자
    now: NowPlaying = field(default_factory=NowPlaying, compare=False, repr=False)

    @property
    def is_http(self) -> bool:
        return self.url.lower().startswith(("http://", "https://"))

    @property
    def scheme(self) -> str:
        """'kbs:21' -> 'kbs', 'https://...' -> 'https'."""
        return self.url.partition(":")[0].lower()

    @property
    def arg(self) -> str:
        """'kbs:21' -> '21'. 일반 URL 이면 ''."""
        return "" if self.is_http else self.url.partition(":")[2]


def current_index(entries: list[Entry], now_min: int) -> int | None:
    """시작 시각이 now_min 이하인 마지막 항목의 위치. 아직 첫 방송 전이면 None."""
    idx = None
    for i, e in enumerate(entries):
        if e.start <= now_min:
            idx = i
    return idx
