# 고친(수정) 설정:
#   DJANGO_SETTINGS_MODULE=config.settings.fixed
from .base import *  # noqa

LAB_MODE = "fixed"

# 댓글 자동 이스케이프 유지
LAB_COMMENTS_RENDER_SAFE = False

# 세션 쿠키 HttpOnly 켬
SESSION_COOKIE_HTTPONLY = True

# 업로드는 이미지만 허용 + 재저장
LAB_UPLOAD_VALIDATE_IMAGE = True
LAB_UPLOAD_ALLOWED_EXT = [".png", ".jpg", ".jpeg"]

# 업로드 파일 실행 끔
LAB_RUN_UPLOADS = False

DEBUG = False
