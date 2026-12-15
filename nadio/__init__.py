"""Nadio - 한국 라디오 라이브 스트리밍 앱 (PySide6).

계층 (위 -> 아래로만 의존):
    ui/         위젯. 네트워크를 직접 부르지 않고 services 를 쓴다.
    services/   재생(player), 현재 프로그램 갱신(programs). Qt 객체를 다룬다.
    http.py     QNetworkAccessManager 얇은 래퍼 (테스트에서는 가짜로 교체).
    providers/  방송사별 요청 생성 + 응답 파서. Qt 에 의존하지 않는다.
    models.py   Channel / Entry / Program 등 순수 데이터.
"""
