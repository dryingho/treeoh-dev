#!/usr/bin/env bash
# 실습용 Git 이력 생성 스크립트.
#
# 목적:
#   - 1차 커밋: DB 민감 필드 암호화 키(LAB_DB_ENC_KEY)가 '하드코딩'된 설정 파일 포함.
#   - 2차 커밋: 환경 변수 방식으로 변경(작업 트리에서 값 제거).
#   - 과거 커밋에는 이전 값이 그대로 남는다 → 파일에서 지우는 것과
#     실제로 교체(rotate)하는 것의 차이를 보인다.
#
# 왜 DB 암호화 키인가:
#   이 랩은 가상 고객의 민감 필드(연락 메모·실습 비밀번호)를 Fernet 로 '암호화'해서
#   db.sqlite3 에 저장한다. 그래서 RCE 로 DB 파일을 통째로 빼내도(scripts/leak_demo.py)
#   그 필드는 '암호문'만 보인다. 그런데 암호화 키가 과거 커밋에 그대로 올라가 있으면,
#   그 키를 찾아 전부 복호화할 수 있다(scripts/db_key_demo.py).
#   = '암호화를 해도 키를 함께 커밋하면 무의미'하다는 교훈.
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
# 노출될 DB 암호화 키. 랩이 실제로 쓰는 LAB_DB_ENC_KEY 와 같은 값이어야 복호화가 성립한다.
LEAK_KEY="${LAB_LEAKED_DB_ENC_KEY:-${LAB_DB_ENC_KEY:-Sz1G86BggdW3YmVTFAMnYpQPKq0Ekl1ivn-QjMhJ_SA=}}"

echo "[git-history] 대상: $TARGET"
rm -rf "$TARGET"
mkdir -p "$TARGET/deploy"
cd "$TARGET"

git init -q
git config user.email "legacy-dev@example.test"
git config user.name "legacy-dev"

# ── 1차 커밋: 하드코딩된 DB 암호화 키 ──────────────────────────
cat > deploy/settings.py <<EOF
# deploy/settings.py  (2019 레거시 설정)
# [주의] 실습용 하드코딩 비밀. 과거 커밋에 노출되는 값이다.
# 고객 민감 필드(연락 메모·비밀번호)를 Fernet 로 암호화할 때 쓰는 키.
LAB_DB_ENC_KEY = "${LEAK_KEY}"   # TODO: 환경 변수로 이동 필요
DEBUG = True
EOF
git add -A
GIT_AUTHOR_DATE="2019-03-11T10:00:00" GIT_COMMITTER_DATE="2019-03-11T10:00:00" \
  git commit -q -m "deploy: 초기 설정 추가"

# ── 2차 커밋: 환경 변수 방식으로 변경 ─────────────────────────
cat > deploy/settings.py <<'EOF'
# deploy/settings.py  (환경 변수 방식으로 변경)
import os
LAB_DB_ENC_KEY = os.environ["LAB_DB_ENC_KEY"]     # 값은 .env 에서 주입
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
EOF
git add -A
GIT_AUTHOR_DATE="2021-07-02T09:30:00" GIT_COMMITTER_DATE="2021-07-02T09:30:00" \
  git commit -q -m "deploy: DB 암호화 키를 환경 변수로 이동"

echo "[git-history] 완료. 과거 노출 값 확인:"
echo "    git -C \"$TARGET\" log --oneline"
echo "    git -C \"$TARGET\" log -p -- deploy/settings.py | grep -n LAB_DB_ENC_KEY"
echo
echo "핵심: 2차 커밋이 '현재 파일'에서는 값을 지웠지만, 1차 커밋에는 여전히"
echo "      LAB_DB_ENC_KEY 값이 남아 있다. 이 값으로 db.sqlite3 의 암호문을 실제로"
echo "      복호화할 수 있는지는 scripts/db_key_demo.py 로 검증한다."
