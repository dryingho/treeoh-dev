# 구성 요소와 공격 전제 조건 (ARCHITECTURE)

> 이 문서는 "구현 전 짧은 정리"의 확장판이다. 각 취약점의 **실제 동작 지점**,
> **전제 조건**, **모의(simulation) 처리한 부분**을 분명히 구분한다.

## 1. 서비스 구성 (로컬 VM)

```
                   ┌──────────────────────────────────────────────┐
 호스트 브라우저   │  VM (네이티브 프로세스, Docker 미사용)       │
   :8000  ───────►│  Django runserver                            │
                   │   ├─ 포트폴리오/게시판/운영자 패널            │
                   │   ├─ /media/avatars/<파일> → 업로드 파일 직접 실행│
                   │   └─► shared/uploads (avatars/, _evidence/)  │
                   │          └──► SQLite 파일(db.sqlite3)         │
                   └──────────────────────────────────────────────┘
```

- **Django (`:8000`, `scripts/run_web.sh`)**: 포트폴리오/게시판/운영자 패널에 더해,
  업로드한 `.sh/.cgi` 를 `/media/avatars/<파일>` 에서 **직접 실행**한다(취약 모드만).
  별도 실행 서버는 없다. Django 를 **비(非)root** 로 실행해 실행 계정을 증거로 남긴다.
- **DB**: 장고 내장 **SQLite 파일 하나**(`db.sqlite3`). 별도 DB 서버/계정/네트워크 포트가
  없다. 즉 DB 유출은 "계정 권한 범위"가 아니라 **그 파일을 읽을 수 있는가**로 갈린다.
- 외부 CDN/외부 수집 서버에 의존하지 않는다. 정적 파일/CSS 전부 로컬. **PHP·Docker 미사용.**

## 2. Django 앱 (책임 분리)

| 앱 | 책임 | 관련 취약점 |
|---|---|---|
| `accounts` | 운영자 프로필(소개/사진) | 업로드 저장 대상 |
| `portfolio` | 소개/프로젝트/메인/사이트 링크 | 메인 페이지 링크(`SiteLink`) |
| `board` | 게시글/댓글 | **저장형 XSS 발생 지점**(댓글 출력) |
| `operator_panel` | 운영자 로그인/수정/감사 로그 | 권한 악용 대상 엔드포인트 |
| `uploads` | 프로필 사진 업로드 | **파일 업로드 진입점** |
| `demo_records` | 가상 고객 데이터 | 평문 저장/유출 범위 |
| `lab` | seed/reset/status, 모의 수집기 | 초기화·증거·상태 |

## 3. 설정 (단일 파일 + LAB_MODE)

- `config/settings.py` — 단일 설정 파일. **기본값은 안전(safe)**, 단독 실행 가능.
- 환경변수 `LAB_MODE=vulnerable` 로 취약 모드를 **명시적으로** 켠다(설정 안 하면 safe).

런타임 분기는 `LAB_MODE` 값에 따라 `LAB_*` 플래그로 이뤄진다(`python manage.py lab_status` 로 현재 값 확인).

## 4. 공격 전제 조건 · 모의 처리 (핵심)

### (A) 저장형 XSS — 발생 지점은 "출력 경로"
- 댓글은 입력을 **가공 없이 저장**한다. 취약 여부는 출력에서 갈린다.
  - `LAB_COMMENTS_RENDER_SAFE=True`(vulnerable) → 템플릿이 `{{ body|safe }}` → **실행**.
  - `False`(base/fixed) → Django **자동 이스케이프** → 코드가 텍스트로 표시(안전).
- **HttpOnly 세션 쿠키의 영향**: 기본 Django 는 `SESSION_COOKIE_HTTPONLY=True` 라서
  `document.cookie` 로 `sessionid` 를 **읽을 수 없다**. **세션 탈취(시나리오 B)** 는
  `document.cookie` 로 `sessionid` 를 읽어야 하므로 **추가 취약 설정
  `SESSION_COOKIE_HTTPONLY=False` 가 필요**하다. 이 설정은 `vulnerable.py` 에만 있고
  그 이유를 주석에 명시했다. 설정이 없으면 세션 탈취는 재현되지 않는다.
- **세션 저장 방식**: 이 랩은 세션을 **서명 쿠키**(`SESSION_ENGINE=signed_cookies`)로
  저장한다. 세션 전체가 쿠키에 담기므로, 탈취한 `sessionid` 쿠키 자체가 곧 전체 세션이다.
- **모의 처리**: 공격자의 "쿠키 수집 서버"는 피해 사이트가 아니라 **공격자가 따로 띄우는
  로컬 리스너**(`scripts/attacker_collector.py`, 기본 `:9000`)로 모의한다. 수신 쿠키는 공격자 측
  콘솔과 `attacker_loot.log` 에 남는다. **피해 사이트에는 수집 엔드포인트가 없다**(실제 서비스처럼).
- **피해자/공격자 분리**: 서로 다른 테스트 브라우저 컨텍스트(일반 창 vs 시크릿 창/다른
  프로필)로 재현한다. 실제 비밀번호/실제 브라우저 프로필을 쓰지 않는다.

### (B) 프로필 사진 업로드 → 서버 측 실행
- 업로드 자체로는 저장만 된다. 실행은 **업로드된 그 주소** `/media/avatars/<파일>` 에
  **접근할 때** 일어난다(기본 Django 동작이 아니라, 이 실습을 위해 일부러 만든 취약 핸들러).
- **동작**: `uploads/views.py` 의 `serve_avatar` 가 `avatars/` 폴더의 `.sh/.cgi` 를
  별도 실행기 없이 **파일 자신**(`subprocess.run([path])`, shebang 이 인터프리터를 결정)으로
  실행하고 출력을 돌려준다. 실행은 **취약 모드(`LAB_RUN_UPLOADS=True`)에서만**.
- **URL 연결**: 업로드 저장 시 `served_url = http://localhost:8000/media/avatars/<파일>` 기록.
- **실행 권한/격리**: Django 프로세스 계정으로 실행된다 → **Django 를 비(非)root 로 실행**해야
  실행 계정이 제한된다. 실행 스크립트에는 **SQLite DB 파일 경로**가 환경변수(`LAB_LEAK_DB_NAME`)로
  전달되며, 그 파일을 읽으면 DB 전체가 노출된다(§D). 경로 이탈 방지(`avatars/` 하위·파일명만)로
  임의 파일 실행을 막는다.
- **검증 방식**: 리버스 셸 불필요. `webshell.cgi` 는 명령 입력형이라 실행 시 폼이 뜨고, 폼에
  `whoami`·`id`·`hostname` 를 입력해 서버 측 실행을 확인한다. 접근/실행은 `_evidence/exec_access.log`
  에 자동 기록. 수정 모드(`LAB_RUN_UPLOADS=False`)에서는 실행 대신 평문 소스만 반환된다.
- **단계 분리**: ① 파일 저장(`UploadRecord`, 디스크) ② 파일 접근(`exec_access.log` 의 `GET`)
  ③ 서버 측 실행(`exec_access.log` 의 `EXEC` + 폼 명령 출력) — 각각 별도 아티팩트.

### (C) Git 이력의 DB 암호화 키 노출 → 암호화된 민감 데이터 복호화
- 이 랩은 가상 고객(`DemoCustomer`)의 민감 필드(연락 메모·실습 비밀번호)를 **Fernet 로
  암호화**해 `db.sqlite3` 에 저장한다(`demo_records/fields.py` 의 `EncryptedTextField`).
  그래서 RCE 로 DB 파일을 통째로 빼내도(§D) 그 필드는 **암호문**만 보인다.
- `scripts/create_lab_git_history.sh` 가 **1차 커밋(하드코딩) → 2차 커밋(환경 변수)** 의
  이력을 만든다. 과거 커밋에 암호화 키 `LAB_DB_ENC_KEY` 값이 그대로 남는다.
- **payoff**: `scripts/db_key_demo.py` 가 DB 파일을 ORM 없이 직접 읽어 **암호문**임을 보인 뒤,
  Git 에서 찾은 키로 **전부 복호화**해 평문을 복원하고 증거(`_evidence/db_decrypt_*.txt`)로 남긴다.
  - 암호문은 `db.sqlite3`(§D)에서, 키는 Git 에서 — 두 유출이 합쳐져야 평문이 드러난다.
    **암호화를 해도 키를 함께 커밋하면 무의미**하다는 것이 핵심.
- **교훈/대응**: "파일에서 지워도 과거 커밋에 영구히 남는다 → **키를 교체(rotate)** 후
  기존 데이터를 **재암호화**해야 과거 키로 더는 복호화되지 않는다."
- **확보 경로(기본)**: 서버의 실습 프로젝트 디렉터리에 `.git` 이 남아 있는 경우.
  외부 GitHub 에 비밀을 게시하지 않는다.

### (D) DB 유출 범위 — SQLite 는 파일 하나
- DB 는 장고 내장 **SQLite 파일**(`db.sqlite3`)이다. **계정/권한(GRANT) 경계가 없으므로**
  "최소 권한 계정이 일부 테이블만 본다"는 범위 제한이 성립하지 않는다.
- Django 로그인 계정(`auth_user`)은 **기본 해시(PBKDF2)** 유지.
- `DemoCustomer` 는 가상 이름/`example.test` 이메일/가상 연락처/민감 메모/**실습용
  비밀번호**(인증 미사용)를 가진다. 이 중 민감 메모·비밀번호는 **Fernet 로 암호화**되어
  저장되므로(§C) 파일을 읽어도 **암호문**이고, 복호화하려면 유출된 키가 더 필요하다.
- **파일을 읽을 수 있으면 DB 전체가 노출**된다 — `auth_user` 의 로그인 해시, 댓글·감사 로그가
  그대로 드러나고, `demo_records` 의 민감 필드는 **암호문** 형태로 드러난다. 즉 이 랩의 DB
  유출은 **RCE/파일 읽기**(§B)로 `db.sqlite3` 에 접근하는 순간 **전체 노출**로 이어진다.
- `scripts/leak_demo.py`(또는 웹셸 폼에 입력한 `python3 -c "import sqlite3; ..."`)가 파일을
  직접 읽어 테이블별 행 수와 해시/암호문 샘플을 **증거 파일**(`_evidence/leak_scope_*.txt`)로 남긴다.
- 방어는 범위 축소가 아니라 **파일 접근 차단(RCE 차단·OS 파일 권한) + 해시·암호화**(심층 방어)다.
  단, **암호화 키를 코드/Git 과 함께 두면 무의미**하다(§C).

## 5. 모의(simulation) 처리 요약

| 항목 | 실제 | 모의 |
|---|---|---|
| 쿠키 수집 서버 | 전송은 실제 HTTP 요청 | 공격자가 띄운 별도 로컬 리스너(`scripts/attacker_collector.py`, `:9000`) |
| 서버 측 실행 | `subprocess` 실제 실행 | 외부 연결/리버스 셸 없음, 증거는 로컬 파일 |
| 자격 증명 | 실습용 가짜 값(.env) | 실제 서비스/계정 아님 |
| 고객 데이터 | DB 에 실제 저장 | 전부 가상(`example.test`) |
| 조롱 게시글 | DB 에 실제 게시 | 가상 시나리오 단서, 실제 인물 주장 아님 |
