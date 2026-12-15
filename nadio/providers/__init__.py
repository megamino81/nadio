"""방송사 레지스트리. 새 방송사는 Provider 를 구현해 PROVIDERS 에 추가한다."""
from __future__ import annotations

from ..models import Channel
from .arirang import ArirangProvider
from .base import PARSE_ERRORS, Provider
from .cbs import CbsProvider
from .ebs import EbsProvider
from .kbs import KbsProvider
from .mbc import MbcProvider
from .ytn import YtnProvider

PROVIDERS: tuple[Provider, ...] = (KbsProvider(), MbcProvider(), EbsProvider(), ArirangProvider(), CbsProvider(), YtnProvider())

__all__ = ["PARSE_ERRORS", "PROVIDERS", "Provider", "provider_for"]


def provider_for(channel: Channel) -> Provider | None:
    """채널을 담당하는 방송사. 지원하지 않는 채널이면 None (스트림만 재생)."""
    return next((p for p in PROVIDERS if p.matches(channel)), None)
