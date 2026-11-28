#!/usr/bin/env bash
# Django 개발 서버 실행 (Docker 미사용).
# 전제: scripts/setup_vm.sh 를 먼저 1회 수행(venv/DB/seed 준비).
set -euo pipefail
cd "$(dirname "$0")/.."

# .env 는 '기동 시점'에만 읽어 환경변수로 메모리에 적재한다.
# (이전 실행이 잠가놨을 수 있으니 먼저 읽기 권한을 돌려준 뒤 읽는다.)
if [[ -f .env ]]; then
  chmod u+rw .env 2>/dev/null || true
  set -a; source .env; set +a
fi
# shellcheck disable=SC1091
source .venv/bin/activate

: "${LAB_MODE:=vulnerable}"
export LAB_MODE
# 업로드는 프로젝트 내부 공유 디렉터리에 저장(실행 서비스와 공유)
export LAB_MEDIA_ROOT="$(pwd)/shared/uploads"

# 취약 모드에서는 업로드 실행(웹셸)이 활성화된다. 웹셸은 Django 와 같은 OS 계정으로
# 돌아가므로, .env 파일 자체를 잠가 `cat .env` 로 내용을 못 보게 한다.
# (기동된 서버는 이미 값을 환경변수로 들고 있어 .env 를 다시 읽지 않는다.)
if [[ -f .env && "${LAB_MODE}" == "vulnerable" ]]; then
  chmod 000 .env 2>/dev/null || true
fi

echo "[web] LAB_MODE=${LAB_MODE}  media=${LAB_MEDIA_ROOT}"
exec python manage.py runserver 0.0.0.0:8000 ${LAB_RUNSERVER_EXTRA:-}
