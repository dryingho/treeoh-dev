# 취약점별 소스코드 차이 · 방어 방법 (취약모드 vs 수정모드)

> 같은 코드베이스를 `DJANGO_SETTINGS_MODULE` 하나로 **취약(vulnerable)** / **수정(fixed)** 전환한다.
> 각 취약점의 **동작을 가르는 실제 소스 지점**과 **방어 원리**를 정리한다.
>
> - 취약: `config.settings.vulnerable`
> - 수정: `config.settings.fixed`
> - 기본값(안전): `config.settings.base` — 두 파일 모두 `from .base import *` 후 필요한 스위치만 덮어쓴다.

---

## 0. 설정 스위치 한눈에

| 스위치 | base(기본) | vulnerable | fixed | 관련 취약점 |
|---|---|---|---|---|
| `LAB_COMMENTS_RENDER_SAFE` | `False` | **`True`** | `False` | 저장형 XSS |
| `SESSION_COOKIE_HTTPONLY` | `True` | **`False`** | `True` | 세션 쿠키 탈취 |
| `SESSION_COOKIE_SAMESITE` | (기본) | (기본) | **`"Strict"`** | 강제 요청 |
| `LAB_UPLOAD_VALIDATE_IMAGE` | `True` | **`False`** | `True` | 파일 업로드 |
| `LAB_UPLOAD_ALLOWED_EXT` | png/jpg/jpeg/gif | **`[]`** | png/jpg/jpeg | 파일 업로드 |
| `LAB_RUN_UPLOADS` | `False` | **`True`** | `False` | 업로드 파일 실행(RCE) |
| `DEBUG` | env(기본 1) | 1 | **`False`** | 정보 노출 |

> 코드(뷰·템플릿)는 **하나**다. 위 플래그 값에 따라 분기하여 취약/안전 동작이 갈린다.

---

## 1. 저장형 XSS (댓글)

**위치**: `board/sanitize.py`, `board/models.py`, `templates/board/post_detail.html`
**원인**: 사용자 입력(댓글)을 **정화/인코딩 없이 그대로 출력**.

> **학습 포인트**: 수정 모드의 방어를 "Django 자동 이스케이프에 맡기기"가 아니라
> **코드로 직접 구현한 허용목록 새니타이저**로 둔다. 무엇을 어떻게 걸러내는지
> 소스에서 바로 보이고, 일부 서식(굵게/링크)은 허용하면서 공격만 제거한다.

입력 저장은 두 모드가 동일하다(원본 저장). **차이는 출력 시점의 정화**에 있다.

```python
# board/models.py — 출력용 '정화된' 본문을 코드로 만든다(저장은 원본 유지)
@property
def safe_body(self):
    from .sanitize import sanitize_comment_html
    return sanitize_comment_html(self.body)
```

```python
# board/sanitize.py — 정규식 블랙리스트가 아니라 'HTML 파싱 + 허용목록'으로 재조립
ALLOWED_TAGS = {"b": set(), "strong": set(), "a": {"href"}, "br": set(), ...}
SAFE_URL_SCHEMES = {"http", "https", "mailto"}        # javascript:/data: 차단

class _CommentSanitizer(HTMLParser):
    def _emit_open(self, tag, attrs):
        if tag not in ALLOWED_TAGS:                    # 허용 안 된 태그(<script> 등)
            self.out.append(escape(self.get_starttag_text()))   # → 보이는 텍스트로
            return
        for name, value in attrs:
            if name.startswith("on"): continue         # 이벤트 핸들러 제거
            if name not in ALLOWED_TAGS[tag]: continue # 허용 속성만
            if name == "href" and _safe_href(value) is None: continue  # 위험 스킴 차단
        ...
    def handle_data(self, data):
        self.out.append(escape(data))                  # 텍스트는 항상 이스케이프
```

```django
{# templates/board/post_detail.html #}
{% if lab_render_safe %}
  {{ c.body|safe }}        {# 취약: 정화 없이 그대로 출력 → <script> '실행' #}
{% else %}
  {{ c.safe_body|safe }}   {# 수정: 새니타이저가 정화한 결과만 출력 #}
{% endif %}
```

| 입력 | 취약모드(`True`) | 수정모드(`False`, 새니타이저) |
|---|---|---|
| `<script>alert(1)</script>` | **실행** | `&lt;script&gt;...` 텍스트로 표시 |
| `<img src=x onerror=alert(1)>` | **실행** | 태그 제거(텍스트로 표시) |
| `<a href="javascript:alert(1)">x</a>` | **실행** | `<a>` 유지, **href 제거** |
| `<b>굵게</b>` | 굵게 | **굵게 유지**(허용 태그) |

**방어 방법**
- **출력 시 정화/인코딩**이 원칙(저장은 원본). 동일 데이터가 HTML/JS/URL 등 다른 컨텍스트로 나갈 수 있으므로 입력 검증만으로는 부족.
- HTML 을 일부 허용해야 한다면 **정규식 블랙리스트 금지**(우회됨) → **파서 기반 + 허용목록**으로 태그/속성/URL 스킴을 통제. (운영에서는 `bleach` 등 검증된 라이브러리 권장)
- 허용 속성에서 **`on*` 이벤트 핸들러 전면 제거**, 링크는 **안전 스킴만**(`javascript:`/`data:` 차단).
- 보조(심층 방어): **CSP**로 인라인 스크립트 차단.

---

## 2. 세션 쿠키 탈취 (XSS 연계)

**위치**: `config/settings/*.py` (쿠키 속성)
**원인**: 세션 쿠키에 `HttpOnly` 가 없으면 **JS(`document.cookie`)로 `sessionid` 를 읽어** 외부로 전송 가능.

```python
# vulnerable.py
SESSION_COOKIE_HTTPONLY = False   # document.cookie 로 sessionid 읽힘 → 세션 탈취 성립

# fixed.py
SESSION_COOKIE_HTTPONLY = True    # JS 에서 쿠키 접근 불가
SESSION_COOKIE_SAMESITE = "Strict"  # cross-site 자동 전송 억제(강제 요청 완화)
```

| | 취약모드 | 수정모드 |
|---|---|---|
| `document.cookie` 에 `sessionid` | 포함(읽힘) | 미포함(차단) |
| 수집기 수신(`CollectorHit.has_sessionid`) | `True` | `False` |

**방어 방법**
- 세션/인증 쿠키는 항상 **`HttpOnly`**(JS 접근 차단) + **`Secure`**(HTTPS 전용) + **`SameSite=Lax/Strict`**.
- XSS 자체를 막는 것이 1차 방어(1번). 쿠키 속성은 **XSS 가 나더라도 피해를 줄이는 심층 방어**.
- 민감 작업은 **재인증·세션 바인딩**으로 탈취된 세션의 영향 최소화.

---

## 3. 파일 업로드 — 웹셸 업로드 차단

**위치**: `uploads/views.py :: upload_avatar`
**원인**: 업로드 파일의 **확장자/내용을 검증하지 않고 원본 그대로 저장**.

```python
# uploads/views.py
if settings.LAB_UPLOAD_VALIDATE_IMAGE:
    # ── 수정모드 ──
    if ext not in settings.LAB_UPLOAD_ALLOWED_EXT:      # 1) 확장자 화이트리스트
        messages.error(request, "이미지 파일만 올릴 수 있어요."); return ...
    from PIL import Image
    img = Image.open(f); img.verify()                   # 2) 진짜 이미지인지 검증
    f.seek(0); img = Image.open(f).convert("RGB")
    buf = io.BytesIO(); img.save(buf, format=fmt)        # 3) 재인코딩(숨은 바이트 제거)
    profile.avatar.save(new_name, ContentFile(buf.getvalue()), save=True)
    is_exec = False
else:
    # ── 취약모드 ──
    profile.avatar.save(f.name, f, save=True)            # 검사 없이 원본 저장 (.sh 등 통과)
    is_exec = ext in EXECUTABLE_EXTS
```

| | 취약모드(`False`) | 수정모드(`True`) |
|---|---|---|
| `webshell.cgi` 업로드 | 그대로 저장 | 확장자 거부 |
| 이미지에 숨긴 페이로드 | 보존됨 | **재인코딩**으로 제거 |
| 저장 파일명 | 원본 이름 | `avatar.png`/`avatar.jpg` 로 고정 |

**방어 방법**
- **확장자 화이트리스트**(블랙리스트 금지) + **MIME/매직바이트 실제 검증**.
- 이미지면 **디코드 후 재인코딩**해 폴리글랏/숨은 코드 무력화.
- 저장 파일명은 **서버가 재생성**(사용자 입력 파일명/경로 신뢰 금지 → 경로 이탈 방지).
- 업로드 디렉터리는 **실행 권한 제거**, 가능하면 **애플리케이션과 분리된 스토리지/도메인**에서 서빙.

---

## 4. 업로드 파일의 서버 실행 (RCE)

**위치**: `uploads/views.py :: serve_avatar`, `config/urls.py`
**원인**: 업로드된 파일이 **업로드된 그 주소(`/media/avatars/<파일>`)에서 '파일 자신'으로 실행**됨.
별도 실행 엔드포인트를 두지 않고, 실제 웹셸처럼 **파일의 shebang(CGI 방식)** 으로 실행한다.

```python
# config/urls.py — 업로드 주소를 핸들러로 연결(정적 catch-all 보다 먼저)
urlpatterns += [path("media/avatars/<str:name>", uploads_views.serve_avatar)]
```

```python
# uploads/views.py :: serve_avatar  (별도 run_file 실행기 없음)
if ext not in EXECUTABLE_EXTS:                       # 이미지 등은 정적 서빙
    return static_serve(request, "avatars/" + base, document_root=...)

if not settings.LAB_RUN_UPLOADS:                     # ── 수정모드: 소스만 반환 ──
    return HttpResponse("[실행 차단됨]\n\n" + source, content_type="text/plain; ...")

# ── 취약모드: '파일 자신'을 하나의 프로그램으로 실행 ──
os.chmod(path, mode | 0o111)                         # 실행 권한 부여
result = subprocess.run([path], capture_output=True, # ["bash", path] 아님!
                        timeout=15, cwd=..., env=env) # shebang 이 인터프리터를 결정
```

| 접근 | 취약모드(`True`) | 수정모드(`False`) |
|---|---|---|
| `/media/avatars/webshell.cgi` | **파일 자신 실행**(RCE, 웹셸 폼) | 소스만 표시 |
| `/media/avatars/profile.jpg` | 이미지 정적 서빙 | 이미지 정적 서빙 |
| 결과 | 웹셸 폼 실행 + `exec_access.log` 기록 | 실행 흔적 없음 |

> `["bash", path]` 가 아니라 `[path]` 로 실행하므로, `.sh`든 `.py`든 **파일의 shebang 이
> 인터프리터를 정한다**. 즉 "우리 코드가 bash 를 돌리는" 것이 아니라 **업로드된 파일 자체가
> 프로그램으로 실행**된다(실제 CGI/웹셸과 동일한 모델).

**방어 방법**
- **업로드 경로에서 코드 실행 경로를 제공하지 않는다**(가장 중요). 정적 파일은 **정적으로만** 서빙.
- 웹서버/프레임워크가 업로드 디렉터리를 **스크립트로 해석하지 않도록** 설정(핸들러·CGI 비활성, 실행 권한 제거, `X-Content-Type-Options: nosniff`).
- 꼭 필요한 처리(썸네일 등)는 **격리된 샌드박스/워커**에서, 입력을 신뢰하지 않고 수행.
- 애플리케이션 실행 계정의 **OS 권한 최소화**(피해 범위 축소).

---

## 5. 민감정보 평문 저장 · 접근 통제

**위치**: `demo_records/models.py`, `demo_records/views.py`
**원인**: 복원이 필요 없는 비밀번호를 **평문 저장**(안티패턴). 접근 통제 자체는 모든 모드 공통으로 존재.

```python
# demo_records/models.py
class DemoCustomer(models.Model):
    ...
    # 평문 비밀번호: '평문 저장이 왜 위험한지' 보여주는 용도
    lab_plaintext_password = models.CharField(max_length=120, blank=True, default="")

# demo_records/views.py
@login_required                     # 접근 통제: 비로그인 접근 차단(모든 모드 공통)
def record_list(request):
    return render(request, "demo_records/list.html", {"customers": DemoCustomer.objects.all()})
```

**해시 vs 복호 가능 암호화 (핵심 구분)**

| 데이터 | 저장 방식 | 이유 |
|---|---|---|
| 로그인 비밀번호(`auth_user`) | **단방향 해시(PBKDF2)** | 원문 복원 **불필요**(검증은 재해싱 비교) → 유출돼도 즉시 평문화 안 됨 |
| 이름·연락처·메모 등 PII | **접근통제 + (필요시) 복호 가능 암호화 + 감사** | 서비스가 **원문을 다시 보여줘야** 함 → 해시로 대체 불가 |

**방어 방법**
- 비밀번호는 **해시(+salt, 느린 KDF)**. 평문/가역 저장 금지. `lab_plaintext_password` 는 **안티패턴 예시**이며 실제라면 제거 대상.
- 복원이 필요한 PII 는 **최소 수집 + 암호화 저장 + 접근 통제 + 감사 로그**.
- **인증·인가 분리**: `@login_required`(인증)에 더해 **역할/소유자 기반 인가**로 과다 조회 방지.

---

## 6. Git 과거 커밋의 SECRET_KEY 노출 → 세션 위조

**위치**: `scripts/create_lab_git_history.sh`, `scripts/secret_key_demo.py`, `config/settings/base.py`
**원인**: 앱의 `SECRET_KEY` 를 **소스에 하드코딩**해 커밋. 이후 env 로 옮겨도 **과거 커밋에 값이 그대로 남는다**.
이 랩은 세션을 **서명 쿠키**(`signed_cookies`)로 저장하므로, 유출된 `SECRET_KEY` 로 **운영자 세션 쿠키를 위조**할 수 있다(로그인 불필요).

```python
# 1차 커밋(2019): 하드코딩 — 과거 커밋에 영구히 남는 값
SECRET_KEY = "django-insecure-lab-2019-committed-by-mistake"   # TODO: 환경 변수로 이동 필요

# 2차 커밋(2021): 작업 트리에서는 제거 → 하지만 git log -p 로 과거 값 복구 가능
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
```

```python
# config/settings/base.py — 세션이 '서명 쿠키'라서 SECRET_KEY 가 위조의 레버가 된다
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
#   (DB 세션이었다면 SECRET_KEY 만으로는 세션을 위조할 수 없다.)
```

```python
# scripts/secret_key_demo.py — 유출 키로 서명해 '운영자 인증 세션 쿠키'를 만든다
settings.SECRET_KEY = leaked_key                 # 유출된 키로 서명
s = signed_cookies.SessionStore()
s[SESSION_KEY] = str(operator.pk)
s[HASH_SESSION_KEY] = operator.get_session_auth_hash()   # 비밀번호 해시 + SECRET_KEY
s.save()                                         # → 위조된 sessionid 쿠키
```

| 대응 | 과거 노출 값의 유효성 | 위조 쿠키 |
|---|---|---|
| 파일에서만 삭제 | 여전히 **유효**(과거 커밋에 영구 잔존) | **수락됨**(로그인 없이 운영자) |
| **SECRET_KEY 교체(rotate)** | 과거 값 **무효화** | **거부됨**(로그인 페이지로) |

> 핵심은 "파일에서 지웠다 = 안전"이 **아니라는** 점이다. 노출된 비밀은 **값 자체를 교체**해야
> 무효화된다. `DJANGO_SECRET_KEY` 를 재발급하고 재기동하면, 과거 키로 서명·위조한 쿠키는
> 전부 무효가 된다(기존 로그인 세션도 함께 무효 — 재로그인 필요).

**방어 방법**
- 비밀은 **처음부터 커밋 금지**: `.env`/시크릿 매니저 + `.gitignore` + **사전 차단 훅/스캐너**(git-secrets, gitleaks).
- 이미 노출됐다면 **반드시 교체(rotate)** 후, 필요시 히스토리 제거(filter-repo/BFG).
- `SECRET_KEY` 는 세션·토큰 서명의 뿌리다 — 노출 시 **세션/토큰 전면 무효화(키 재발급)** 가 핵심.

---

## 7. DB 파일 노출 — SQLite 는 파일 하나 (유출 범위)

**위치**: `config/settings/base.py`(`DATABASES`), `scripts/leak_demo.py`, `example_payload/webshell.cgi`
**원인/성격**: 장고 내장 **SQLite 는 DB 서버/계정/권한(GRANT)이 없고 `db.sqlite3` 파일 하나**다.
따라서 유출 범위는 "계정 권한"이 아니라 **파일 접근 가능 여부**로 결정된다 —
**파일을 읽을 수 있으면 DB 전체가 그대로 노출**된다.

```python
# config/settings/base.py — DB 는 파일 하나(db.sqlite3). 계정/권한 경계가 없다.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("LAB_SQLITE_PATH", str(BASE_DIR / "db.sqlite3")),
    }
}
```

```python
# leak_demo.py / webshell.cgi 폼 — 계정·비밀번호 없이 파일만 읽으면 전부 열린다
conn = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)   # 권한 경계 없음
#   demo_records_democustomer : 가상 고객 + '평문 비밀번호'
#   auth_user                 : 로그인 '해시(PBKDF2)'  ← 함께 노출
```

| DB 구조 | 유출 시 접근 범위 | 유출 조건 |
|---|---|---|
| PostgreSQL(계정/권한) | 계정 권한 범위로 제한 가능 | DB 접속 + 계정 자격 |
| **SQLite(파일 하나)** | **DB 전체**(인증 해시·평문·로그 전부) | **파일 읽기 가능**(RCE/파일 읽기) |

**방어 방법**
- **1차: 파일을 읽히지 않게 한다** — RCE/임의 파일 읽기 자체를 차단(§3·§4)하는 것이 최선.
- `db.sqlite3` 의 **OS 파일 권한을 최소화**(앱 실행 계정만 읽기, 웹 루트 밖에 배치).
- 파일을 털려도 피해를 줄이는 **심층 방어**: 비밀번호는 **해시**(§5), 복원 필요한 PII 는 **암호화 저장**.
- 백업 파일(`db.sqlite3` 사본)도 같은 민감도로 취급 — 접근 통제·암호화.

> 요지: SQLite 에선 "최소 권한으로 범위를 좁힌다"가 성립하지 않는다. 범위를 좁히는 대신
> **파일 접근을 막고(RCE 차단·OS 권한)**, **털려도 가치가 낮도록(해시·암호화)** 설계한다.

---

## 부록 A. 방어 원칙 요약

| 취약점 | 1차 방어(원인 제거) | 심층 방어(피해 축소) |
|---|---|---|
| 저장형 XSS | 출력 컨텍스트 이스케이프 | CSP, 입력 새니타이즈 |
| 세션 탈취 | XSS 제거 | `HttpOnly`+`Secure`+`SameSite`, 재인증 |
| 업로드 | 화이트리스트+내용검증+재인코딩 | 실행권한 제거, 분리 스토리지 |
| 서버 실행(RCE) | 업로드 경로 실행 금지 | 샌드박스, OS 권한 최소화 |
| 평문/PII | 비밀번호 해시 | 암호화·접근통제·감사 |
| Git 노출 | 비밀 커밋 금지 | 교체(rotate), 스캐너 |
| DB 파일 노출(SQLite) | RCE/파일 읽기 차단 | 파일 OS 권한 최소화, 해시·암호화 |

## 부록 B. 모드 전환 방법

```bash
# .env 에서 전환 후 웹 재기동
#   취약: DJANGO_SETTINGS_MODULE=config.settings.vulnerable
#   수정: DJANGO_SETTINGS_MODULE=config.settings.fixed   (업로드 실행도 자동 OFF)
bash scripts/run_web.sh
```

> DB 는 장고 내장 SQLite(`db.sqlite3`) 하나다. 별도 DB 서버/계정이 없으므로
> `psql`/`GRANT`/`ALTER ROLE` 같은 권한·교체 단계가 없다. DB 유출 방어는
> §7 처럼 **파일 접근 차단(RCE 차단·OS 권한)과 해시·암호화**로 한다.

## 부록 C. 수정 모드에서 어디서 막히나 (반복 시연)

> `DJANGO_SETTINGS_MODULE=config.settings.fixed` 로 같은 시연을 반복하면 각 공격 단계가
> 어디서 차단되는지 확인된다(업로드 실행도 자동 OFF).

| 공격 단계 | 완화책 | 어디서 차단 | 설정/코드 |
|---|---|---|---|
| 저장형 XSS | 허용목록 새니타이저 | **출력** 시 `c.safe_body`(정화) | `LAB_COMMENTS_RENDER_SAFE=False` + `board/sanitize.py` |
| 세션 탈취 | 세션 쿠키 HttpOnly | `document.cookie` 접근 불가 | `SESSION_COOKIE_HTTPONLY=True` |
| 강제 요청 | SameSite 강화(+토큰) | cross-site 자동 전송 억제 | `SESSION_COOKIE_SAMESITE="Strict"` |
| 업로드 | 이미지 검증 + 재인코딩 | **저장** 전 거부/정화 | `LAB_UPLOAD_VALIDATE_IMAGE=True` |
| 서버 실행 | 업로드 파일 실행 차단 | Django 가 실행 거부(소스만) | `LAB_RUN_UPLOADS=False` |
| Git SECRET_KEY → 세션 위조 | **키 교체(rotate)** | 위조 쿠키 거부(로그인 요구) | `DJANGO_SECRET_KEY` 재발급 후 재기동 |
| DB 파일 노출 | 파일 접근 차단 + 해시·암호화 | RCE/파일 읽기 차단, 평문 제거 | `LAB_RUN_UPLOADS=False` + 파일 OS 권한 |

1. **댓글 XSS**: 같은 payload 를 등록해도 출력이 이스케이프/정화되어 `<script>` 가 **텍스트로** 표시된다. → 출력 단계에서 차단.
2. **세션 탈취(B)**: `document.cookie` 에 `sessionid` 가 없어 수집기에 세션이 안 들어온다(`CollectorHit.has_sessionid=False`).
3. **강제 요청(A)**: XSS 자체가 실행되지 않으므로 링크 변조 POST 가 발생하지 않는다.
4. **업로드**: `webshell.cgi` 는 확장자 화이트리스트에서 거부되고, 이미지라도 Pillow 재인코딩으로 숨은 바이트가 제거된다. → 저장 단계에서 차단.
5. **서버 실행**: `LAB_RUN_UPLOADS=False` 면 `/media/avatars/` 가 실행하지 않고 **평문 소스**만 반환한다(웹셸 폼이 안 뜸). `exec_access.log` 에 `EXEC` 라인이 안 남는다(= `db.sqlite3` 를 읽는 RCE 경로도 함께 차단).
6. **Git SECRET_KEY → 세션 위조**: `DJANGO_SECRET_KEY` 를 교체(rotate)하고 재기동하면, 과거 키로 위조한 쿠키를 보내도 `/operator/` 가 **로그인 페이지로 리다이렉트**된다(= 위조 무효화).
7. **DB 파일 노출(SQLite)**: 파일 하나라 "최소 권한 범위 축소"가 불가능하다. 대신 **RCE 차단**(위 5)으로 파일을 못 읽게 하고, **비밀번호 해시**(§5)로 털려도 평문이 바로 드러나지 않게 한다.

> 비밀번호 해시 vs 복원 필요 PII(요구사항 9)의 상세 구분은 **§5** 참고.

---

> 관련 문서: 공격 절차는 `docs/DEMO.md`, 조사 절차는 `docs/INVESTIGATION.md`.
