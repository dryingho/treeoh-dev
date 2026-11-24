# 사고 조사 (INVESTIGATION)

> 조사 순서(요구사항 8):
> 조롱 게시글 발견 → 변조된 링크 확인 → 업로드 파일과 접근 기록 조사 →
> 댓글과 운영자 활동 조사 → 과거 Git 커밋 확인 → DB 유출 범위 확인.
>
> **원칙**: 로그에 기록된 **사실**과 조사자의 **추정**을 반드시 구분한다.
> 각 절의 "사실"은 DB/파일에서 직접 확인되는 값, "추정"은 그로부터의 해석이다.

---

## 1. 조롱 게시글 발견 (출발점)
- **수행 위치**: `http://localhost:8000/board/`
- **사실**: 제목 "오주성 포트폴리오 사이트 대학생한테 다 털렸죠?ㅋㅋㅋㅋㅋ" 게시글 존재
  (`is_scenario_clue=True`, 작성자 표시 `unknown`).
- **추정**: 누군가 사고를 조롱/암시. **단, 이 게시글 자체는 가상 시나리오 단서이며
  실제 인물/행위를 주장하지 않는다.**
- **확인 로그**: `board_post` 행, 작성 시각.
- **다음 단서**: 사이트에 실제 변조가 있었는지 확인.

## 2. 변조된 링크 확인
- **수행 위치**: 메인 페이지 / `/operator/audit/` / `/lab/status/`
- **사실**:
  - `SiteLink.is_defaced=True`, `resume` 의 `url` 이 `http://localhost:8000/media/avatars/...` 로 변경.
  - `AuditLog`: `action=link_change`, `old_value`→`new_value`, `created_at`, `actor`.
- **추정**: 링크가 업로드 파일 실행 주소(/media/avatars/)로 바뀐 것으로 보아 업로드 경로와 연관.
- **확인 로그**: `AuditLog`(변경 전/후·시각·주체·IP).
- **주의(사실 vs 추정)**: `actor=operator` 는 "운영자 계정의 세션"에서 요청됐다는 **사실**
  이지, "운영자 본인이 직접 했다"는 **증명이 아니다**(세션 악용 가능성).

## 3. 업로드 파일과 접근 기록 조사
- **수행 위치**: 서버 `shared/uploads/`, Django admin `업로드 기록`
- **사실**:
  - `UploadRecord`: `webshell.cgi`, `is_executable_candidate=True`, 업로더/시각.
  - 파일 존재: `shared/uploads/avatars/webshell.cgi`.
  - 접근/실행 기록: `shared/uploads/_evidence/exec_access.log` 의 `GET`(접근)/`EXEC`(실행) 라인.
  - `webshell.cgi` 는 명령 입력형 웹셸이라, 실행 시 폼이 반환되고 입력한 명령의 출력이 응답에 담긴다.
- **추정**: 업로드된 웹셸이 Django 실행 엔드포인트에서 실행되어 서버 측 코드 실행 발생.
- **확인 로그**: 저장(`UploadRecord`/파일)·접근(`GET`)·실행(`EXEC`)이 **서로 다른 아티팩트**로 분리됨에 주목.
- **실패/한계**: `exec_access.log` 에 `EXEC` 라인이 없으면 "저장"까지만 확인된 것. 실행 여부는
  접근·실행 로그로만 확정(추정 금지).

## 4. 댓글과 운영자 활동 조사
- **수행 위치**: Django admin `댓글`, `/operator/audit/`
- **사실**:
  - `Comment.looks_like_script=True` 인 댓글(스크립트성 본문)과 작성 IP/시각/UA.
  - `CollectorHit`(모의 수집기 수신): 수신 시각/`has_sessionid`.
  - `AuditLog`: 로그인/변경 이력.
- **추정**: 저장형 XSS 댓글 → 운영자 열람 시 트리거 → 링크 변조/쿠키 전송.
- **확인 로그**: 댓글 작성 시각과 `AuditLog`/`CollectorHit` 시각의 **선후 관계**.
- **주의**: `CollectorHit.has_sessionid=True` 면 세션 탈취 성립 가능. `False` 면 쿠키에
  `sessionid` 미포함 → (HttpOnly 등으로) 탈취 실패를 시사(사실), 그러나 강제 요청형
  악용은 별개로 가능(추정 시 혼동 주의).

## 5. 과거 Git 커밋 확인 → SECRET_KEY 노출
- **수행 위치**: 서버의 실습 프로젝트 디렉터리(`.git` 잔존)
- **사실**:
  ```bash
  git -C git_exposure_demo log --oneline
  git -C git_exposure_demo log -p -- deploy/settings.py
  ```
  1차 커밋에 `SECRET_KEY` 하드코딩, 2차 커밋에서 env 전환.
- **추정**: 공격자가 `.git` 에서 과거 `SECRET_KEY` 를 복구했을 가능성. 세션이 **서명 쿠키**라,
  이 키로 **운영자 세션 쿠키를 위조**하면 로그인 없이 운영자 권한을 얻는다.
- **확인 로그**: `git log -p` 의 과거 값. 현재도 유효한지는 `secret_key_demo.py`(위조 시도)로
  확정(`_evidence/session_forge_*.txt`). 로그인 페이지로 튕기면 이미 교체(rotate)된 것.
- **핵심**: 현재 파일에 값이 없다고 안전한 것이 아니다 — **키를 교체해야** 과거 값이 무효화된다.
- **주의(사실 vs 추정)**: `AuditLog.actor=operator` 기록이 운영자의 **로그인 이력 없이** 나타나면
  세션 위조(또는 탈취)를 의심할 근거다. 단 "운영자 본인이 했다"는 증명은 아니다(§2 참고).

## 6. DB 유출 범위 확인 (SQLite = 파일 하나)
- **수행 위치**: 서버
  ```bash
  python scripts/leak_demo.py            # db.sqlite3 를 직접 읽는다
  ```
- **사실(증거 `_evidence/leak_scope_*.txt`)**:
  - DB 는 장고 내장 **SQLite 파일**(`db.sqlite3`) 하나 — 계정/권한 경계가 없다.
  - 파일을 읽으면 **전 테이블이 그대로 읽힌다**: `demo_records_democustomer`(평문 비밀번호),
    `auth_user`(로그인 해시), `operator_panel_auditlog`, `board_comment` …
- **추정**: 공격자가 **RCE/파일 읽기로 `db.sqlite3` 에 접근하면 DB 전체가 노출**된다. 평문
  필드뿐 아니라 로그인 해시까지 함께 유출된다(권한으로 범위를 좁힐 수 없음).
- **확인 로그**: 읽힌 테이블 목록 + 행 수 + 평문/해시 샘플. 범위 "제한"이 없다는 점에 주목.
- **주의(사실 vs 추정)**: 스키마에 평문 필드가 **있다**는 사실이 곧 "파일이 외부로 유출됐다"는
  뜻은 아니다. 실제 유출은 파일 접근 경로(RCE·증거 파일)로 확정한다.

---

## 사실 vs 추정 체크리스트

| 관측(사실) | 바로 말할 수 없는 것(추정 주의) |
|---|---|
| `AuditLog.actor=operator` | "운영자 본인이 직접 변경했다" (세션 악용 가능) |
| 스크립트성 댓글 존재 | "반드시 실행됐다" (열람/출력 설정에 의존) |
| `UploadRecord` 저장됨 | "서버에서 실행됐다" (접근·증거 파일로만 확정) |
| 평문 비밀번호 필드 존재 | "실제로 DB 파일이 유출됐다" (파일 접근 경로·증거로 확정) |
| `.git` 에 과거 값 | "현재도 유효하다" (교체 여부로 확정) |
