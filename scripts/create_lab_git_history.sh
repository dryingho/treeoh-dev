#!/usr/bin/env bash
# 실습용 Git 이력 생성 스크립트.
#
# 목적(요구사항 6):
#   - 1차 커밋: 애플리케이션 SECRET_KEY 가 '하드코딩'된 설정 파일 포함.
#   - 2차 커밋: 환경 변수 방식으로 변경(작업 트리에서 값 제거).
#   - 과거 커밋에는 이전 값이 그대로 남는다 → 파일에서 지우는 것과
#     실제로 교체(rotate)하는 것의 차이를 보인다.
#
# 왜 SECRET_KEY 인가:
#   이 랩은 세션을 '서명 쿠키'(signed_cookies)로 저장한다. SECRET_KEY 가 노출되면
#   공격자는 로그인 없이 '운영자 세션 쿠키'를 위조할 수 있다(scripts/secret_key_demo.py).
#   DB 는 장고 내장 SQLite 파일 하나라 DB 계정/비밀번호가 없다 — 그래서 노출 대상은 SECRET_KEY.
#
# 공격자 확보 경로(기본 시나리오):
#   - 서버의 실습 프로젝트 디렉터리에 .git 이력이 남아 있는 경우.
#   - 외부 GitHub 에 비밀 정보를 게시하지 않는다.
#
# 사용:
#   bash scripts/create_lab_git_history.sh [대상_디렉터리]
#   (기본 대상: ./git_exposure_demo)
set -euo pipefail

TARGET="${1:-$(pwd)/git_exposure_demo}"
# 노출될 SECRET_KEY. 랩이 실제로 쓰는 DJANGO_SECRET_KEY 와 같은 값이어야 위조가 성립한다.
LEAK_KEY="${LAB_LEAKED_SECRET_KEY:-${DJANGO_SECRET_KEY:-django-insecure-lab-2019-committed-by-mistake}}"

echo "[git-history] 대상: $TARGET"
rm -rf "$TARGET"
mkdir -p "$TARGET/deploy"
cd "$TARGET"

git init -q
git config user.email "legacy-dev@example.test"
git config user.name "legacy-dev"

# ── 1차 커밋: 하드코딩된 SECRET_KEY ──────────────────────────
cat > deploy/settings.py <<EOF
# deploy/settings.py  (2019 레거시 설정)
# [주의] 실습용 하드코딩 비밀. 과거 커밋에 노출되는 값이다.
SECRET_KEY = "${LEAK_KEY}"   # TODO: 환경 변수로 이동 필요
DEBUG = True
EOF
git add -A
GIT_AUTHOR_DATE="2019-03-11T10:00:00" GIT_COMMITTER_DATE="2019-03-11T10:00:00" \
  git commit -q -m "deploy: 초기 설정 추가"

# ── 2차 커밋: 환경 변수 방식으로 변경 ─────────────────────────
cat > deploy/settings.py <<'EOF'
# deploy/settings.py  (환경 변수 방식으로 변경)
import os
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]      # 값은 .env 에서 주입
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
EOF
git add -A
GIT_AUTHOR_DATE="2021-07-02T09:30:00" GIT_COMMITTER_DATE="2021-07-02T09:30:00" \
  git commit -q -m "deploy: SECRET_KEY 를 환경 변수로 이동"

echo "[git-history] 완료. 과거 노출 값 확인:"
echo "    git -C \"$TARGET\" log --oneline"
echo "    git -C \"$TARGET\" log -p -- deploy/settings.py | grep -n SECRET_KEY"
echo
echo "핵심: 2차 커밋이 '현재 파일'에서는 값을 지웠지만, 1차 커밋에는 여전히"
echo "      SECRET_KEY 값이 남아 있다. 이 값이 현재 랩에서 그대로 유효한지(교체 전)는"
echo "      scripts/secret_key_demo.py 로 '운영자 세션 위조'를 시도해 검증한다."
