# 취약 동작을 켜는 설정 (opt-in):
#   DJANGO_SETTINGS_MODULE=config.settings.vulnerable
from .base import *  # noqa

LAB_MODE = "vulnerable"

# 댓글 원문 그대로 출력
LAB_COMMENTS_RENDER_SAFE = True

# 세션 쿠키 HttpOnly 끄기
SESSION_COOKIE_HTTPONLY = False

# 업로드 이미지 검사 끄기
LAB_UPLOAD_VALIDATE_IMAGE = False
LAB_UPLOAD_ALLOWED_EXT = []

# 업로드 파일 실행 허용 (/media/avatars/<파일>)
LAB_RUN_UPLOADS = True
