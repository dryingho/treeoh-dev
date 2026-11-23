# 수정 모드 (FIX_MODE)

> `DJANGO_SETTINGS_MODULE=config.settings.fixed` 로 실행하여 (업로드 실행도 자동으로 꺼짐),
> 같은 시연을 반복했을 때 **각 공격 단계가 어디서 차단되는지** 검증한다.

## 완화책 매핑

| 공격 단계 | 완화책 | 어디서 차단 | 설정/코드 |
|---|---|---|---|
| 저장형 XSS | 허용목록 새니타이저 | **출력** 시 `c.safe_body`(정화) | `LAB_COMMENTS_RENDER_SAFE=False` + `board/sanitize.py` |
| 세션 탈취 | 세션 쿠키 HttpOnly | `document.cookie` 접근 불가 | `SESSION_COOKIE_HTTPONLY=True` |
| 강제 요청 | SameSite 강화(+토큰) | cross-site 자동 전송 억제 | `SESSION_COOKIE_SAMESITE="Strict"` |
| 업로드 | 이미지 검증 + 재인코딩 | **저장** 전 거부/정화 | `LAB_UPLOAD_VALIDATE_IMAGE=True` |
| 서버 실행 | 업로드 파일 실행 차단 | Django 가 실행 거부(소스만) | `LAB_RUN_UPLOADS=False` |
| Git SECRET_KEY 노출 → 세션 위조 | **키 교체(rotate)** | 위조 쿠키 거부(로그인 요구) | `DJANGO_SECRET_KEY` 재발급 후 재기동 |
| DB 파일 노출 | 파일 접근 차단 + 해시·암호화 | RCE/파일 읽기 차단, 평문 제거 | `LAB_RUN_UPLOADS=False` + 파일 OS 권한 |

## 단계별 "어디서 막히나" (반복 시연)

1. **댓글 XSS**: 같은 payload 를 등록해도 출력이 이스케이프되어 `<script>` 가 **텍스트로**
   표시된다. 운영자가 열람해도 실행되지 않는다. → 1단계에서 차단.
2. **세션 탈취(B)**: `document.cookie` 에 `sessionid` 가 없어 수집기에 세션이 들어오지
   않는다(`CollectorHit.has_sessionid=False`). → 트리거돼도 탈취 실패.
3. **강제 요청(A)**: XSS 자체가 실행되지 않으므로 링크 변조 POST 가 발생하지 않는다.
4. **업로드**: `webshell.sh` 는 확장자 화이트리스트에서 거부되고, 이미지라도 Pillow
   재인코딩으로 숨은 바이트가 제거된다. → 저장 단계에서 차단.
5. **서버 실행**: 설령 파일이 있어도 `LAB_RUN_UPLOADS=False` 면 `/media/avatars/` 이
   실행하지 않고 **평문 소스**만 반환한다. `pwned_*.txt` 가 생성되지 않는다.
6. **Git SECRET_KEY → 세션 위조**: 과거 커밋의 `SECRET_KEY` 로 운영자 세션 쿠키를 위조할 수
   있다(서명 쿠키 세션). 올바른 대응은 **키 교체(rotate)**: `.env` 의 `DJANGO_SECRET_KEY` 를
   새 값으로 바꾸고 재기동한다. 그러면 `secret_key_demo.py` 로 과거 키로 위조한 쿠키를 보내도
   `/operator/` 가 **로그인 페이지로 리다이렉트**된다(= 위조 무효화). 파일에서 지우기만 한
   상태와 대비된다(기존 로그인 세션도 함께 무효 — 재로그인 필요).
7. **DB 파일 노출(SQLite)**: SQLite 는 파일 하나라 "최소 권한으로 범위 축소"가 불가능하다.
   대신 **① 업로드 파일 실행(RCE) 차단**(`LAB_RUN_UPLOADS=False`) → `db.sqlite3` 를 읽는
   경로가 막히고, **② 비밀번호 해시**(§아래)로 파일이 털려도 평문이 바로 드러나지 않음을
   재확인. 즉 "범위를 좁힌다"가 아니라 **파일 접근을 막고, 털려도 가치를 낮춘다**.

## 비밀번호 해시 vs 복원 필요 개인정보 (요구사항 9)

- **Django 로그인 비밀번호(auth_user)**: 단방향 **해시(PBKDF2)** 로 저장한다. 원문 복원이
  **필요 없다**(검증은 재해싱 비교). 유출돼도 즉시 평문화되지 않는다.
- **개인정보(이름/연락처/메모 등)**: 서비스가 **원문을 다시 보여줘야** 하므로 해시로
  대체할 수 없다. 보호는 **접근 통제 + 최소 권한 + (필요 시) 복호 가능한 암호화 +
  감사**로 접근해야 한다. `DemoCustomer.lab_plaintext_password` 는 "복원이 필요 없는 값을
  평문으로 둔" 안티패턴을 보이기 위한 필드다(실제라면 해시 대상).
- 요점: "해시로 끝"이 아니라, **복원이 필요한 데이터는 다른 통제**가 필요하다.

## 실행 방법

```bash
# .env 에서 DJANGO_SETTINGS_MODULE=config.settings.fixed 로 전환 후 web 재기동
# fixed 모드면 업로드 파일 실행(LAB_RUN_UPLOADS)이 자동으로 꺼진다 (별도 설정 불필요)
bash scripts/run_web.sh

# DB 는 SQLite 파일 하나(db.sqlite3)라 DB 서버/계정이 없다.
# → psql/GRANT/ALTER ROLE 같은 교체·권한 단계가 없다. 파일 노출 방어는
#   ① 업로드 실행(RCE) 차단(fixed 모드)  ② db.sqlite3 의 OS 파일 권한 최소화 로 한다.

# 반복 시연으로 차단 지점 확인 (DEMO.md 와 동일 절차)
```
