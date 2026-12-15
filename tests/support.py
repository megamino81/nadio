"""테스트 공용 도구: 픽스처 읽기, 가짜 HTTP, Qt 앱."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from nadio.models import Request

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def golden() -> dict:
    return json.loads((FIXTURES / "golden.json").read_text(encoding="utf-8"))


def qapp() -> QApplication:
    return QApplication.instance() or QApplication([])


def png_bytes(size: int = 8) -> bytes:
    image = QImage(size, size, QImage.Format_RGB32)
    image.fill(0x3366CC)
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    image.save(buf, "PNG")
    return bytes(data)


class FakeHttp:
    """HttpClient 대신 쓰는 가짜. routes 에 없는 요청은 오류(on_error)로 응답한다."""

    def __init__(self, routes: dict[Request | str, bytes] | None = None):
        self.routes = routes or {}
        self.calls: list[Request] = []

    def fetch(self, request: Request, on_done, on_error=None) -> None:
        self.calls.append(request)
        body = self.routes.get(request, self.routes.get(request.url))
        if body is None:
            if on_error:
                on_error("404 (fake)")
            return
        on_done(body)

    def count(self, url: str) -> int:
        return sum(1 for r in self.calls if r.url == url)
