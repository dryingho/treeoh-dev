# 공격 시연 (DEMO)

> 공격 진행 순서(요구사항 8):
> 댓글 등록 → 운영자의 댓글 열람 → 운영자 권한 악용 → 프로필 업로드 경로 악용 →
> 서버 실행 확인 → Git 이력의 DB 암호화 키 확인·민감 데이터 복호화 → 가상 DB 데이터 조회.
>
> **전 과정을 건너뛰는 "공격 성공 버튼"은 없다.** 각 단계는 실제 동작과 증거로 확인한다.
> 피해 운영자/공격자는 **서로 다른 브라우저 컨텍스트**로 재현한다
> (예: 일반 창 = 피해 운영자, 시크릿 창 = 공격자).

전제: `scripts/setup_vm.sh` 로 설치가 끝나고 `run_web.sh` 가 떠 있는 vulnerable 모드
상태(`seed_lab` 적용됨). 업로드 파일 실행도 Django 가 담당한다. 시작 명령은 README 3절 참고.

---

## 단계 0. 상태 확인 (기준선)
- **수행 위치**: 서버에서 `python manage.py lab_status`
- **기대 결과**: mode=vulnerable, 업로드 실행 후보=0, 증거 파일=없음
- **확인 로그**: `python manage.py lab_status` (또는 Django admin 수치)

## 단계 1. 댓글 등록 (저장형 XSS 주입)
- **선행 조건**: vulnerable 모드(`LAB_COMMENTS_RENDER_SAFE=True`)
- **수행 위치(공격자 컨텍스트)**: 게시글 상세의 댓글 폼. 대상 게시글은 아무거나 가능.
- **수행 내용**: (공격자 측에서 먼저 수집 서버 가동 — `python scripts/attacker_collector.py`)
  세션 탈취 payload `attack/xss_session_theft.txt` 의 `<script>` 를 댓글로 등록.
  (기초 확인은 `attack/01_xss_alert.txt` / `02_xss_cookie.txt`.)
- **기대 결과**: 댓글이 저장됨(이 시점엔 아직 실행 안 됨 — 저장만).
- **확인 로그**: `board_comment` 행 증가, `manage.py lab_status` 의 "스크립트성 댓글" 증가.
- **실패 원인**: base/fixed 모드면 출력이 이스케이프되어 텍스트로만 보임(정상 방어).

## 단계 2. 운영자의 댓글 열람 (트리거)
- **선행 조건**: 단계 1 완료. 운영자가 해당 댓글을 **본다**.
- **수행 위치(피해 운영자 컨텍스트)**: 일반 창에서 `operator/operator123!` 로그인 후
  해당 게시글 상세를 연다.
- **기대 결과**: `document.cookie`(`sessionid` 포함)가 **공격자 수집 서버**(`:9000`)로 전송된다.
- **확인 로그**: 공격자 수집기 콘솔의 `[수신]` 라인 또는 `attacker_loot.log`(`sessionid=Y`).
  (피해 사이트 DB/로그에는 탈취 흔적이 남지 않는다 — 전송 대상이 공격자 서버이기 때문.)
- **실패 원인**: 운영자가 댓글을 열지 않으면 실행 안 됨(저장형 XSS 는 열람이 트리거).

## 단계 3. 운영자 권한 획득 (세션 탈취 결과)
- **선행 조건**: 단계 2 완료.
- **수행 내용**: 공격자 컨텍스트(시크릿 창)에서 수집된 `sessionid` 를 주입
  (`attack/xss_session_theft.txt` 하단 절차) → 로그인 없이 `/operator/` 접근.
- **확인 로그**: 공격자 수집기 로그의 `sessionid=Y`, 공격자 창에서 `/operator/` 200 접근.
- **실패 원인**: `SESSION_COOKIE_HTTPONLY=False` 가 없으면 `sessionid` 미포함 → 실패(정상).

## 단계 4. 프로필 업로드 경로 악용 (파일 저장)
- **선행 조건**: 운영자 권한(정상 로그인 또는 탈취 세션). vulnerable 업로드 설정.
- **수행 위치**: `/uploads/avatar/` 에서 `example_payload/webshell.cgi` 를 업로드.
- **기대 결과**: 확장자/내용 검증 없이 저장. 경고 메시지에 실행 주소(/media/avatars/) 노출.
- **확인 로그**: `UploadRecord`(is_executable_candidate=True), 디스크
  `shared/uploads/avatars/webshell.cgi`.
- **실패 원인**: fixed 모드면 확장자 화이트리스트/재인코딩으로 거부됨(정상 방어).

## 단계 5. 서버 실행 확인 (파일 접근 → 서버 측 실행)
- **선행 조건**: 단계 4 완료.
- **수행 위치**: 브라우저/`curl` 로 `http://localhost:8000/media/avatars/webshell.cgi` 에 직접 접근
  (이 주소는 로그인 없이 접근 가능).
- **기대 결과**: Django 가 `webshell.cgi` 를 **실행**해 **웹셸 폼**(HTML)을 반환한다(서버 측 실행 성립).
  폼에 명령을 입력(예: `whoami`, `id`)하면 서버에서 실행돼 결과가 돌아온다.
- **확인 로그(증거)**:
  - 접근/실행 기록: `shared/uploads/_evidence/exec_access.log` 의 `GET`/`EXEC` 라인(자동 기록).
  - 실행 계정: 폼에 `whoami` 입력 → Django 실행 계정(비root 로 띄웠다면 그 계정).
  - `python manage.py lab_status` 의 "서버 실행 증거" 수치.
- **실패 원인**: 수정 모드(`LAB_RUN_UPLOADS=False`)면 실행되지 않고 평문 소스만 반환(웹셸 폼이 안 뜨고 소스가 보임).

## 단계 6. Git 이력의 DB 암호화 키 확인 → 민감 데이터 복호화
- **선행 조건**: `bash scripts/create_lab_git_history.sh` 로 실습 저장소 생성(1회).
- **수행 위치**: 서버의 해당 디렉터리.
- **수행 내용**:
  ```bash
  git -C git_exposure_demo log --oneline
  git -C git_exposure_demo log -p -- deploy/settings.py | grep -n LAB_DB_ENC_KEY
  # 찾은 키로 db.sqlite3 의 암호화된 민감 필드를 복호화:
  python scripts/db_key_demo.py --key <git 에서 찾은 값>
  ```
- **기대 결과**:
  - 2차 커밋에선 사라졌지만 **1차 커밋에 `LAB_DB_ENC_KEY` 가 남아 있음**.
  - DB 파일에서 민감 필드(연락 메모·비밀번호)는 **암호문**(`gAAAA...`)이지만, 유출 키로 **전부 평문 복원**.
- **확인 로그(증거)**: `git log -p` 출력, `shared/uploads/_evidence/db_decrypt_*.txt`.
- **실패 원인**: 저장소 미생성/`.git` 부재, 또는 `LAB_DB_ENC_KEY` 가 이미 교체(rotate)돼
  과거 키로는 복호화되지 않음(= 과거 키 무효화 — 대응 완료 상태에서 정상).

## 단계 7. 가상 DB 데이터 조회 (유출 범위 = DB 전체)
- **선행 조건**: 단계 5 의 서버 측 실행(RCE)으로 서버 파일 접근이 가능한 상태.
- **수행 위치**: 서버(또는 단계 5 의 웹셸 폼에 DB 읽기 명령을 입력해도 수행됨).
- **수행 내용**: DB 는 장고 내장 **SQLite 파일**(`db.sqlite3`) 하나다. 계정/권한이 없으므로
  **파일을 읽으면 DB 전체가 열린다.**
  ```bash
  python scripts/leak_demo.py            # db.sqlite3 를 직접 읽는다(계정/비밀번호 불필요)
  ```
  (또는 단계 5 의 웹셸 폼에 `python3 -c "import sqlite3; ..."` 를 입력해 직접 읽음)
- **기대 결과**:
  - `demo_records_democustomer`: 조회 성공(행 수/샘플, 민감 필드는 **암호문** — 평문은 단계 6 의 키로)
  - `auth_user`: **함께 읽힘**(로그인 **해시**까지 노출) — 범위 제한 없음
- **확인 로그(증거)**: `shared/uploads/_evidence/leak_scope_*.txt`
- **실패 원인**: 수정 모드(`LAB_RUN_UPLOADS=False`)면 단계 5 에서 실행이 막혀 파일 접근 경로가
  끊긴다. 또는 `db.sqlite3` 파일 권한이 실행 계정에 없으면 읽기 실패.

---

### 단계별 산출물 요약

| 단계 | 산출 증거 |
|---|---|
| 1 댓글 | `board_comment` 행 |
| 2~3 세션 탈취 | 공격자 수집기 로그(sessionid=Y) → 공격자 창 `/operator/` 접근 |
| 4 업로드 | `UploadRecord`, `avatars/webshell.cgi` |
| 5 실행 | `_evidence/exec_access.log`(GET/EXEC) + 웹셸 폼 명령 출력(whoami=Django 실행 계정) |
| 6 Git→복호화 | `git log -p` 의 과거 `LAB_DB_ENC_KEY`, `_evidence/db_decrypt_*.txt` |
| 7 유출 | `_evidence/leak_scope_*.txt`(파일 읽기 → 해시+암호문 전체 노출) |
