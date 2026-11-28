# portfolio-incident-lab

## 채점용 빠른 시작 (제출 안내)

| 항목 | 값 |
|---|---|
| Python | **3.14** (최소 3.12) |
| Django | **5.2.19** (`requirements.txt` 참조) |
| DB | 장고 내장 **SQLite** (`db.sqlite3` 포함 — migrate·seed·관리자 계정 반영됨) |

**실행 방법 (PyCharm 터미널, 프로젝트 루트에서)**

```bash
python -m venv .venv
.venv\Scripts\activate          # (mac/linux: source .venv/bin/activate)
pip install -r requirements.txt
python manage.py runserver      # http://127.0.0.1:8000/
```

> 기본은 **안전 모드**(`LAB_MODE=safe`)이며 `DEBUG=True` 입니다. 별도 설정·환경변수 없이
> `runserver` 로 바로 실행됩니다. 취약 모드로 띄우려면 `LAB_MODE=vulnerable python manage.py runserver`.
> 경로는 모두 `BASE_DIR` 기준(절대경로 없음)입니다.

**계정**

| 구분 | 아이디 | 비밀번호 | 접속 경로 |
|---|---|---|---|
| 관리자(Superuser) | `admin` | `admin1234` | `/admin/` |
| 운영자(스태프) | `operator` | `operator123!` | `/operator/` |

**주요 기능과 테스트 URL**

| 기능 | URL |
|---|---|
| 포트폴리오 홈 | `/` |
| 소개 | `/about/` |
| 블로그 목록 | `/board/` |
| 게시글 상세(+댓글) | `/board/1/` |
| 운영자 로그인 | `/operator/login/` (operator / operator123!) |
| 운영자 대시보드(프로필·링크·대표 프로젝트 수정, 감사 로그) | `/operator/` |
| 프로필 사진 업로드(로그인 필요) | `/uploads/avatar/` |
| Django 관리자 | `/admin/` (admin / admin1234) |
| robots.txt | `/robots.txt` |

> 본 프로젝트는 **시큐어 코딩 실습**으로, 위 기능 위에 저장형 XSS → 운영자 세션 탈취 →
> 프로필 사진 업로드 실행(RCE) → `db.sqlite3` 유출, 과거 Git 커밋의 `LAB_DB_ENC_KEY`(DB
> 암호화 키) 노출 → 암호화된 민감 데이터 복호화 흐름을 재현합니다. 취약/수정 모드 전환과
> 공격·조사 절차는 아래 본문과 `docs/` 를 참고하세요.

---

로컬 VM 전용 **교육용 보안 실습 환경**. 한국어 포트폴리오 사이트에서 일어나는 사고
(댓글 저장형 XSS → 운영자 권한 악용 → 프로필 사진 업로드 → 서버 측 파일 실행 →
DB 파일(db.sqlite3) 전체 유출, 과거 Git 커밋의 DB 암호화 키 노출 → 암호화된 민감 데이터 복호화)를 **실제 동작과 증거**로
재현하고, 같은 흐름을 **수정 모드**에서 어디서 차단되는지까지 검증한다.

> ⚠️ **의도적으로 취약하게 만든 교육용 환경**입니다. 실제 서비스/실제 사용자 정보가
> 없으며, 모든 데이터는 가상(`example.test`)입니다. **로컬 VM 안에서만** 실행하세요.
> 인터넷에 노출하지 마세요. 초기 데이터의 조롱 게시글은 **가상 시나리오 단서**이며
> 실제 인물/행위를 주장하지 않습니다.

> **Docker 를 사용하지 않습니다.** 장고 내장 **SQLite**(`db.sqlite3`) + Python venv 기반으로
> VM 에서 직접 실행합니다. 별도 DB 서버/계정이 없습니다.

---

## 0. 버전 / 호환성

| 항목 | 버전 | 비고 |
|---|---|---|
| Python | **3.14** (권장, 최소 3.12) | Django 5.2 LTS 지원 범위 |
| Django | **5.2.19 (LTS)** | `requirements.txt` 참조 |
| DB | 장고 내장 **SQLite**(`db.sqlite3`) | 별도 DB 서버/계정 없음, 파일 하나 |
| 실행 서비스 | 순수 Python | **PHP·Docker 미사용** |

> 참고: DB 는 장고 내장 SQLite 라 별도 설치가 필요 없고 `migrate` 시 `db.sqlite3` 가
> 생성됩니다(런타임 파일이라 저장소에 커밋하지 않음 — `.gitignore`). **VM 데모 기준은 Python 3.12** 입니다.

## 1. 공격/수정 전제 요약

- **저장형 XSS**: 댓글 **출력 경로**에서 발생(`|safe`). 저장은 가공하지 않음.
- **세션**: 기본 Django 는 `HttpOnly=True` 라 `document.cookie` 로 세션 미노출.
  - **세션 탈취**: `SESSION_COOKIE_HTTPONLY=False`(취약 설정에만) 필요. 탈취한 `sessionid`
    쿠키(서명 쿠키라 그 자체가 전체 세션)를 재생하면 로그인 없이 운영자 권한 획득.
  - 수집 서버는 공격자가 **따로 띄우는 로컬 리스너**(`scripts/attacker_collector.py`, `:9000`).
    피해 사이트에는 수집 엔드포인트가 없다(실제 서비스처럼).
- **업로드 실행**: 업로드한 `.sh/.cgi` 를 **Django 가 `/media/avatars/<파일>` 에서 직접 실행**
  (취약 모드에서만). 증거 파일로 검증, 리버스 셸 없음. Django 를 비(非)root 로 실행할 것.
- **Git 노출 → 민감 데이터 복호화**: DB 민감 필드(연락 메모·실습 비밀번호)는 **Fernet 로
  암호화**돼 저장된다. 과거 커밋에 암호화 키 `LAB_DB_ENC_KEY` 하드코딩(→2차 env)이 남아,
  유출된 키로 DB 파일의 **암호문을 전부 복호화**할 수 있다. 방어는 **키 교체(rotate) + 재암호화**
  — 암호화해도 키를 함께 커밋하면 무의미.
- **DB 유출 범위**: DB 는 **SQLite 파일 하나**(`db.sqlite3`). 파일을 읽으면 **DB 전체 노출**
  (`auth_user` 해시가 그대로, 민감 필드는 암호문으로). 계정/권한으로 범위를 좁힐 수 없다.

자세한 내용: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## 2. 디렉터리 구조

```
portfolio-incident-lab/
├─ config/settings.py                           # 단일 설정(LAB_MODE 로 안전/취약 전환)
├─ accounts/ portfolio/ board/ operator_panel/  # Django 앱(책임 분리)
│  uploads/ demo_records/ lab/
├─ templates/ static/                           # Django Templates + 단순 CSS
│  # 업로드 파일 실행은 Django(uploads 앱 /media/avatars/)가 담당 — 별도 실행 서버 없음
├─ scripts/
│  ├─ setup_vm.sh                  # venv→migrate→seed (네이티브 설치, SQLite)
│  ├─ run_web.sh                   # Django 실행(:8000)
│  ├─ create_lab_git_history.sh    # Git 이력(DB 암호화 키 노출) 생성
│  ├─ db_key_demo.py               # 유출 DB 암호화 키로 민감 데이터 복호화
│  ├─ attacker_collector.py        # (공격자용) 세션 탈취 쿠키 수집 리스너(:9000)
│  └─ leak_demo.py                 # DB 유출 범위 검증(db.sqlite3 직접 읽기)
├─ deploy/systemd/                  # (선택) systemd 유닛 + 비관리자 실행 안내
├─ attack/                          # XSS 실습 payload(수동, 자동 성공 버튼 아님)
│  ├─ xss_session_theft.txt  01_xss_alert.txt  02_xss_cookie.txt
├─ example_payload/webshell.cgi     # 업로드 실행(RCE) 실습용 예시 웹셸(CGI 폼)
├─ docs/{ARCHITECTURE,DEMO,INVESTIGATION,VULN_FIX_COMPARISON}.md
├─ shared/uploads/{avatars,_evidence}/          # Django↔실행 서비스 공유
├─ requirements.txt  .env.example
```

## 3. 빈 VM에서 설치·시연 (순서대로, Docker 없음)

> 전제: Ubuntu 등 리눅스 VM. **일반(비root) 사용자**로 로그인. 아래 패키지 설치.

```bash
# 0) 시스템 패키지 (DB 는 장고 내장 SQLite — 별도 DB 서버 설치 불필요)
sudo apt update
sudo apt install -y python3.12 python3.12-venv git
# (배포판에 3.12 패키지가 없으면 deadsnakes PPA 등으로 설치)

# 1) 환경 변수
cp .env.example .env            # 값은 전부 실습용 가짜. 필요 시 비밀번호만 변경
#   취약 모드로 띄우려면 .env 에 LAB_MODE=vulnerable (안전 모드는 safe 또는 생략)

# 2) 설치 (venv/의존성/마이그레이션/seed 를 한 번에. migrate 시 db.sqlite3 생성)
bash scripts/setup_vm.sh
#   SQLite 파일 하나라 DB 서버/역할 생성이 없어 sudo 가 필요 없다

# 3) 서버 실행 (업로드 파일 실행도 Django 가 담당 — 별도 실행 서버 없음)
bash scripts/run_web.sh          # Django   http://localhost:8000
#   (Django 를 root 로 실행하지 말 것 — 실행 계정이 그대로 증거에 남는다)

# 4) 상태 확인(기준선)
source .venv/bin/activate && python manage.py lab_status
#   접속: 포트폴리오 http://localhost:8000/ , 운영자 /operator/ (operator / operator123!)

# 5) Git 이력(자격 증명 노출) 생성 — 1회
bash scripts/create_lab_git_history.sh "$(pwd)/git_exposure_demo"

# 6) 공격 시연 — docs/DEMO.md 순서대로 (수동)
#    댓글 등록 → 운영자 열람 → 권한 악용 → 업로드 → 실행 확인 → Git 확인 → DB 조회
# 7) 사고 조사 — docs/INVESTIGATION.md 순서대로

# 8) 초기화 / 상태 (venv 활성화 상태에서)
source .venv/bin/activate
python manage.py lab_status
python manage.py reset_lab --seed
```

> 상시 서비스로 올리려면 `deploy/systemd/` 의 유닛과 안내를 참고.

### 안전 모드로 재검증

```bash
# LAB_MODE=safe (또는 LAB_MODE 를 지워 기본값 safe 로)
# -> 업로드 실행(LAB_RUN_UPLOADS)·저장형 XSS·세션 탈취가 모두 차단된다
#    (= db.sqlite3 를 읽는 RCE 경로가 막힌다)
LAB_MODE=safe bash scripts/run_web.sh

# Git 노출 대응(교체/rotate): .env 의 LAB_DB_ENC_KEY 를 새 값으로 바꾸고 기존 데이터를
#   재암호화한다. → 과거 키로는 더 이상 복호화되지 않는다(db_key_demo.py 가 복호화 실패).
# (DB 는 SQLite 파일 하나라 DB 계정/비밀번호 교체 단계는 없다.)

# 같은 시연 반복 → docs/VULN_FIX_COMPARISON.md "부록 C. 어디서 막히나" 확인
```

## 4. 관리 명령 / 상태

```bash
source .venv/bin/activate
python manage.py seed_lab      # 실습 초기 데이터(멱등)
python manage.py reset_lab     # 실습 데이터/업로드 초기화 (이 프로젝트 소유분만)
python manage.py reset_lab --seed
python manage.py lab_status    # 현재 모드/플래그/흔적 수치/증거 파일
```
> 상태는 CLI(`manage.py lab_status`)나 Django admin 으로 확인한다. 공개 사이트에는 상태
> 페이지를 두지 않는다(실제 서비스처럼 보이게).

## 5. 검증: 실제 실행한 것 vs 실행하지 못한 것

본 산출물은 **Windows 개발 호스트(리눅스 런타임 서비스 없음)** 에서 작성되었습니다.
(DB 는 장고 내장 SQLite 라 별도 DB 서버 없이 정적 검증이 가능합니다.)

### ✅ 실제로 실행·검증함 (이 저장소 작성 환경)
- `python manage.py makemigrations` → 7개 앱 마이그레이션 생성 완료(저장소 포함).
- `python manage.py check` (vulnerable / fixed 양쪽) → **0 issues**.
- `python -m compileall` (전체 앱 + `leak_demo.py` + `manage.py`) → **통과**.

### ⛔ 아직 실행하지 못함 (리눅스 VM 에서 수행 필요)
- `scripts/setup_vm.sh` 전체(venv·`migrate`(= `db.sqlite3` 생성)·`seed`).
- `run_web.sh` 런타임, 저장형 XSS 브라우저 트리거, 세션 쿠키 수집,
  업로드→**Django 의 서버 측 실행**(`/media/avatars/webshell.cgi`, `_evidence/exec_access.log`),
  `create_lab_git_history.sh`(이 호스트에 `git` 없음), `leak_demo.py` 의 `db.sqlite3` 읽기.

> **코드/구성/마이그레이션/문서**는 정적 검증을 통과했고, **런타임 공격·조사 시연**은
> 위 "빈 VM 설치·시연" 절차대로 리눅스 VM 에서 수행하면 됩니다.

## 6. 안전 경계 (설계상 보장)
- DB 는 장고 내장 **SQLite 파일**(`db.sqlite3`) — 네트워크 포트가 없어 외부에서 DB 에 직접
  접속할 수 없다. 대신 파일 자체가 유출 대상이므로 OS 파일 권한을 최소화한다(§DB 유출 범위).
- 외부 CDN/수집 서버 미사용, 리버스 셸 없음.
- 업로드 파일 실행은 **취약 모드(LAB_RUN_UPLOADS)에서만**, `avatars/` 폴더의 `.sh/.cgi` 로 한정.
  Django 를 **비(非)root** 로 실행해 실행 계정을 증거로 남긴다. 수정 모드에선 실행이 꺼진다.
- 호스트 민감 파일/실제 자격 증명 미연결. 모든 자격 증명·개인정보는 실습용 가짜 값.
