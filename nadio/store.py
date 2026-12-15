"""URLs.txt, 즐겨찾기, 창 위치 파일의 읽기/쓰기."""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from .config import FAV_FILE, URLS_FILE, WINDOW_FILE
from .models import Channel

# 스트림 줄: 'https://...' 또는 'kbs:21' 같은 '지정자:값' (공백 없음). 그 외 줄은 채널 이름.
_STREAM_LINE = re.compile(r"^(?:https?://\S+|[A-Za-z][A-Za-z0-9]*:[^\s/]\S*)$")


def parse_channels(text: str) -> list[Channel]:
    """'채널이름' 줄 다음의 첫 스트림 줄을 그 채널의 URL 로 쓴다. '#' 로 시작하는 줄은 주석."""
    channels: list[Channel] = []
    name: str | None = None
    used_url = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if _STREAM_LINE.match(line):
            if name and not used_url:
                channels.append(Channel(name, line))
                used_url = True
        else:
            name, used_url = line, False
    return channels


def load_channels(path: Path = URLS_FILE) -> list[Channel]:
    return parse_channels(path.read_text(encoding="utf-8"))


class FavoritesStore:
    """즐겨찾기 채널 이름 집합. 변경할 때마다 파일에 저장한다."""

    def __init__(self, path: Path = FAV_FILE):
        self.path = path
        self.names: set[str] = self._load()

    def _load(self) -> set[str]:
        try:
            return set(json.loads(self.path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            return set()

    def __contains__(self, name: str) -> bool:
        return name in self.names

    def toggle(self, name: str) -> bool:
        """즐겨찾기를 뒤집고 저장한다. 변경 후 즐겨찾기 상태를 반환."""
        self.names.symmetric_difference_update({name})
        self.path.write_text(json.dumps(sorted(self.names), ensure_ascii=False), encoding="utf-8")
        return name in self.names


class WindowStateStore:
    """마지막 창 위치/크기 (Qt saveGeometry 바이트를 base64 로 저장). 읽기/쓰기에 실패하면 조용히 무시한다."""

    def __init__(self, path: Path = WINDOW_FILE):
        self.path = path

    def load(self) -> bytes | None:
        try:
            return base64.b64decode(json.loads(self.path.read_text(encoding="utf-8"))["geometry"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def save(self, geometry: bytes) -> None:
        try:
            self.path.write_text(json.dumps({"geometry": base64.b64encode(geometry).decode("ascii")}), encoding="utf-8")
        except OSError:
            pass
