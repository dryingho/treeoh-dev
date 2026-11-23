# 공통 설정. 이 파일만 쓰면 '안전한 기본값'으로 동작한다.
# 취약 동작은 vulnerable.py, 고친 동작은 fixed.py 에서만 켠다.
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# 프로젝트 최상위 폴더
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# [실습] SECRET_KEY 는 세션 쿠키·토큰 '서명'에 쓰인다(아래 SESSION_ENGINE 참고).
# 이 값이 Git 이력에 노출되면 공격자가 유효한 운영자 세션 쿠키를 '위조'할 수 있다.
# 기본값은 create_lab_git_history.sh 가 과거 커밋에 심는 값과 동일하게 맞춘다(실습 재현).
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-lab-2019-committed-by-mistake")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,treeoh.dryingho.com").split(",")

# CSRF: POST 요청(로그인 등)을 신뢰할 출처. scheme(https/http)까지 포함해야 한다.
# 커스텀 도메인이나 HTTPS 로 접속하면 이 목록에 없을 때 403(CSRF 검증 실패)이 난다.
CSRF_TRUSTED_ORIGINS = os.environ.get(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "https://treeoh.dryingho.com,http://treeoh.dryingho.com",
).split(",")

# 리버스 프록시가 HTTPS 를 종단하고 X-Forwarded-Proto 를 넘겨줄 때,
# Django 가 원 요청이 HTTPS 였음을 알도록 한다(CSRF/보안 쿠키 판단에 사용).
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # 우리 앱
    "accounts",
    "portfolio",
    "board",
    "operator_panel",
    "uploads",
    "demo_records",
    "lab",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "lab.context_processors.lab_banner",   # 상단 배너용 공통 값
            ],
        },
    },
]

# 데이터베이스: 장고 기본 내장 DB(SQLite) 파일 하나를 쓴다. 별도 DB 서버/계정 없음.
# 주의: SQLite 에는 사용자 계정/권한(GRANT) 개념이 없다. 따라서 '최소 권한 유출 범위'
#       실습(app_legacy, permission denied)은 적용되지 않는다. 대신 DB 유출은
#       'db.sqlite3 파일을 읽을 수 있으면 DB 전체가 노출된다'는 성격이 된다.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("LAB_SQLITE_PATH", str(BASE_DIR / "db.sqlite3")),
    }
}

# 로그인 비밀번호는 Django 기본 해시(PBKDF2)를 그대로 쓴다.
AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "ko-kr"
TIME_ZONE = "Asia/Seoul"
USE_I18N = True
USE_TZ = True

# 정적 파일 / 업로드 (외부 CDN 안 씀)
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("LAB_MEDIA_ROOT", BASE_DIR / "shared" / "uploads"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/operator/login/"

# 세션 저장 방식: 서명 쿠키(stateless). 세션 전체가 SECRET_KEY 로 '서명'되어 쿠키에 담긴다.
# → SECRET_KEY 가 노출되면 공격자가 유효한 운영자 세션 쿠키를 '위조'할 수 있다(Git 노출 실습).
#   (DB 세션이었다면 SECRET_KEY 만으로는 위조가 안 된다 — 서명 쿠키라서 레버가 된다.)
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"

# 세션 쿠키: 기본은 안전(HttpOnly 켬). vulnerable.py 에서만 끈다.
SESSION_COOKIE_HTTPONLY = True

# ===== 실습 켜고 끄는 스위치 (기본값은 안전) =====
LAB_MODE = "base"
LAB_COMMENTS_RENDER_SAFE = False          # True 면 댓글을 그대로 출력 -> XSS
LAB_UPLOAD_VALIDATE_IMAGE = True          # True 면 이미지 검사/재저장
LAB_UPLOAD_ALLOWED_EXT = [".png", ".jpg", ".jpeg", ".gif"]

# 업로드 파일 주소를 만들 때 쓰는 베이스 (보통 Django 주소와 동일)
LAB_RUN_BASE_URL = os.environ.get("LAB_RUN_BASE_URL", "http://localhost:8000")
# True 면 /media/avatars/<파일>(.sh/.cgi) 에 접속할 때 '파일 자신'을 실행한다 (취약).
LAB_RUN_UPLOADS = False

# Git 노출 시나리오: 위에서 정의한 SECRET_KEY 자체가 '과거 커밋에 노출되는 비밀'이다.
# (create_lab_git_history.sh 가 1차 커밋에 이 값을 하드코딩 → scripts/secret_key_demo.py
#  가 유출된 키로 운영자 세션 쿠키를 위조한다. 별도의 DB 계정/비밀번호 값은 쓰지 않는다.)

LAB_COLLECTOR_LOG = BASE_DIR / "lab_collector" / "stolen_cookies.log"

LAB_WARNING = "⚠️ 교육용으로 일부러 취약하게 만든 환경입니다. 실제 서비스/인물과 무관."
