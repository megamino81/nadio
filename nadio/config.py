"""경로와 동작 상수."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URLS_FILE = ROOT / "URLs.txt"
FAV_FILE = ROOT / "favorites.json"
WINDOW_FILE = ROOT / "window.json"  # 마지막 창 위치/크기

PROGRAM_REFRESH_MS = 5 * 60 * 1000  # 현재 프로그램(제목/이미지) 갱신 주기
SCHEDULE_TICK_MS = 30_000  # 편성 탭의 "현재 시각/현재 프로그램" 갱신 주기
DEFAULT_VOLUME = 70  # 0~100
