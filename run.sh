#!/usr/bin/env bash
# Nadio 실행 스크립트.
#   ./run.sh              앱 실행 (처음이면 가상환경을 만들고 의존성을 설치한다)
#   ./run.sh test [옵션]  테스트 실행
#   ./run.sh setup        가상환경/의존성만 준비하고 종료
#   ./run.sh install      앱 메뉴 + 바탕화면에 아이콘 설치
#   ./run.sh uninstall    설치한 아이콘 제거
set -euo pipefail

cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
APP_DIR="$PWD"
VENV=".venv"
PY="$VENV/bin/python"
ICON="$APP_DIR/assets/nadio.png"
DESKTOP_NAME="nadio.desktop"

ensure_env() {
    if [[ ! -x "$PY" ]]; then
        command -v python3 >/dev/null || { echo "python3 가 필요합니다." >&2; exit 1; }
        echo "가상환경을 만듭니다: $VENV"
        python3 -m venv "$VENV"
    fi
    # 의존성(PySide6 + 멀티미디어)이 없으면 설치한다.
    if ! "$PY" -c "import PySide6.QtMultimedia" 2>/dev/null; then
        echo "의존성을 설치합니다 (requirements.txt)..."
        "$VENV/bin/pip" install -q -r requirements.txt
    fi
}

applications_dir() { echo "${XDG_DATA_HOME:-$HOME/.local/share}/applications"; }

desktop_dir() {  # 한국어 환경이면 '바탕화면' 폴더 이름이 다를 수 있어 xdg-user-dir 를 우선 사용
    if [[ -n "${XDG_DESKTOP_DIR:-}" ]]; then echo "$XDG_DESKTOP_DIR"; return; fi
    xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop"
}

write_desktop_entry() {  # $1 = 저장할 경로
    cat > "$1" <<EOF
[Desktop Entry]
Type=Application
Name=Nadio
GenericName=Radio Player
GenericName[ko]=라디오
Comment=나의 라디오 - 한국 라디오 라이브 스트리밍 (KBS · MBC · EBS · Arirang)
Comment[ko]=나의 라디오 - 한국 라디오 라이브 스트리밍 (KBS · MBC · EBS · Arirang)
Exec="$APP_DIR/run.sh"
Icon=$ICON
Terminal=false
Categories=AudioVideo;Audio;Player;
Keywords=radio;라디오;nadio;나디오;
StartupWMClass=Nadio
EOF
}

install_desktop() {
    ensure_env
    if [[ ! -f "$ICON" ]]; then  # 아이콘 파일이 없으면 코드로 다시 만든다
        mkdir -p "$APP_DIR/assets"
        QT_QPA_PLATFORM=offscreen "$PY" -m nadio.ui.icons "$ICON"
    fi

    local apps; apps="$(applications_dir)"
    mkdir -p "$apps"
    write_desktop_entry "$apps/$DESKTOP_NAME"
    chmod 644 "$apps/$DESKTOP_NAME"
    command -v update-desktop-database >/dev/null && update-desktop-database "$apps" 2>/dev/null || true
    echo "앱 메뉴에 설치했습니다:  $apps/$DESKTOP_NAME"

    local desk; desk="$(desktop_dir)"
    if [[ -d "$desk" ]]; then
        write_desktop_entry "$desk/$DESKTOP_NAME"
        chmod +x "$desk/$DESKTOP_NAME"
        # GNOME/Nautilus 는 '신뢰함' 표시가 있어야 더블클릭으로 실행된다.
        command -v gio >/dev/null && gio set "$desk/$DESKTOP_NAME" metadata::trusted true 2>/dev/null || true
        echo "바탕화면에 설치했습니다: $desk/$DESKTOP_NAME"
        echo "※ 아이콘이 '파일'처럼 보이면 우클릭 → '실행 허용'(Allow Launching)을 한 번 선택하세요."
    else
        echo "바탕화면 폴더($desk)가 없어 바탕화면 설치는 건너뜁니다."
    fi
}

uninstall_desktop() {
    rm -fv "$(applications_dir)/$DESKTOP_NAME" "$(desktop_dir)/$DESKTOP_NAME"
    command -v update-desktop-database >/dev/null && update-desktop-database "$(applications_dir)" 2>/dev/null || true
}

case "${1:-}" in
    install)   install_desktop ;;
    uninstall) uninstall_desktop ;;
    setup)     ensure_env; echo "준비 완료." ;;
    test)      ensure_env; shift; exec "$PY" -m unittest discover -s tests -t . "$@" ;;
    *)         ensure_env; exec "$PY" main.py "$@" ;;
esac
