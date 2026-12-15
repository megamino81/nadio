# Nadio (나디오)

**나의 라디오.** 한국 라디오(KBS · MBC · EBS · Arirang) 라이브 스트리밍 앱. Python + PySide6.
채널 카드(현재 프로그램 이미지/제목), 편성표, 즐겨찾기, 트레이 재생을 지원한다.

## 실행

```bash
./run.sh            # 앱 실행 (처음이면 .venv 생성 + 의존성 설치를 자동으로)
./run.sh test       # 테스트
./run.sh setup      # 환경만 준비
```

## 바탕화면 아이콘 / 앱 메뉴

```bash
./run.sh install      # 앱 메뉴 + 바탕화면에 'Nadio' 아이콘 설치
./run.sh uninstall    # 제거
```

- 앱 메뉴(활동/시작 메뉴)에서 "Nadio"를 검색하면 나온다. 즐겨찾는 앱에 고정할 수 있다.
- 바탕화면 아이콘이 일반 파일처럼 보이면 **우클릭 → "실행 허용"** 을 한 번 선택한다 (GNOME).
- 프로젝트 폴더를 옮기면 `./run.sh install` 을 다시 실행한다 (아이콘이 절대 경로를 가리킨다).
- 아이콘은 `assets/nadio.png`. 다시 만들려면 `python -m nadio.ui.icons assets/nadio.png`.

## 트레이

창을 닫으면 트레이로 숨고 재생은 계속된다. 아이콘 왼쪽 클릭 = 창 열기/숨기기, 우클릭 = 재생/종료 메뉴.
(GNOME 은 AppIndicator 확장이 있어야 트레이 아이콘이 보인다. 트레이가 없으면 창을 닫을 때 종료된다.)

## 채널 추가 (`URLs.txt`)

```
채널이름
https://.../stream.m3u8     # 고정 스트림 URL
KBS 쿨FM
kbs:25                      # KBS: 21=1라디오 22=2라디오 23=3라디오 24=1FM 25=쿨FM 26=한민족방송
MBC FM4U
mbc:mfm                     # MBC: sfm=표준FM mfm=FM4U chm=채널M
```

KBS/MBC 스트림은 토큰이 붙어 만료되므로 재생할 때마다 새 주소를 받아온다.
EBS/Arirang 은 URL 에 `ebs.co.kr` / `arirang` 이 들어 있으면 현재 프로그램과 편성표를 자동으로 연결한다.

## 구조

```
main.py            진입점
nadio/
  models.py store.py config.py timeutil.py   데이터 (Qt 없음)
  providers/       방송사별 API 요청 + 응답 파서 (Qt 없음)
  http.py          비동기 HTTP 클라이언트
  services/        player(재생), programs(현재 프로그램 갱신)
  ui/              위젯, 편성 페이지, 메인 창, 트레이
tests/             파서(골든) / 서비스 / UI / 트레이 테스트
```

새 방송사는 `providers/base.py` 의 `Provider` 를 구현하고 `providers/__init__.py` 에 등록한다.

## Screenshot
![alt text](assets/image.png)
![alt text](assets/image2.png)