"""QNetworkAccessManager 를 감싼 비동기 HTTP 클라이언트.

모든 네트워크 호출은 여기를 거친다 (에러 확인 / deleteLater / 본문 읽기를 한 곳에서 처리).
테스트에서는 같은 fetch() 시그니처를 가진 가짜 객체로 바꿔 끼운다.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from .models import Request


class HttpClient:
    def __init__(self, parent: QObject | None = None):
        self._manager = QNetworkAccessManager(parent)
        self._manager.setRedirectPolicy(QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)

    def fetch(self, request: Request, on_done: Callable[[bytes], None],
              on_error: Callable[[str], None] | None = None) -> None:
        """요청을 보내고 성공하면 on_done(본문), 실패하면 on_error(메시지)를 부른다."""
        qreq = QNetworkRequest(QUrl(request.url))
        if request.body is None:
            reply = self._manager.get(qreq)
        else:
            qreq.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
            reply = self._manager.post(qreq, request.body)
        reply.finished.connect(lambda: self._finish(reply, on_done, on_error))

    @staticmethod
    def _finish(reply: QNetworkReply, on_done, on_error) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            if on_error:
                on_error(reply.errorString())
            return
        on_done(bytes(reply.readAll()))
