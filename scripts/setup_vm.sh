#!/usr/bin/env bash
# 네이티브(Docker 미사용) 설치 스크립트.
# 수행: venv 생성 → 의존성 설치 → migrate(= db.sqlite3 생성) → seed_lab.
# 멱등적으로 동작한다. 전제: Python 3.12.
#
# DB 는 장고 내장 SQLite 파일 하나(db.sqlite3)다. 별도 DB 서버/역할/권한 설정이 없다.
#
# 사용:
#   cp .env.example .env     # 값 확인/수정
#   bash scripts/setup_vm.sh
set -euo pipefail

cd "$(dirname "$0")/.."
PROJ="$(pwd)"

# ── .env 로드 ────────────────────────────────────────────────
if [[ -f .env ]]; then
  set -a; source .env; set +a
else
  echo "[setup] .env 가 없습니다. 'cp .env.example .env' 후 다시 실행하세요." >&2
  exit 1
fi

# ── 1) venv + 의존성 ─────────────────────────────────────────
if [[ ! -d .venv ]]; then
  echo "[setup] venv 생성..."
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --quiet --upgrade pip
pip install -r requirements.txt

# ── 2) 마이그레이션 (db.sqlite3 가 없으면 여기서 생성된다) ────
echo "[setup] migrate..."
python manage.py migrate --noinput

# ── 3) seed ──────────────────────────────────────────────────
echo "[setup] seed_lab..."
python manage.py seed_lab

echo
echo "[setup] 완료. 아래 명령으로 서버를 실행하세요:"
echo "    bash scripts/run_web.sh       # Django  :8000 (업로드 파일 실행도 Django 가 담당)"
echo
echo "[보안] db.sqlite3 는 파일 하나로 DB 전체를 담는다. 상시 운영 시 실행 계정만 읽도록"
echo "       파일 권한을 최소화하세요: chmod 600 \"$PROJ/db.sqlite3\""
