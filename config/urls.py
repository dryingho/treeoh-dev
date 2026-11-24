from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from uploads import views as uploads_views

urlpatterns = [
    # robots.txt — [실습] 정찰 힌트(Disallow 가 민감 경로를 알려주는 교훈)
    path(
        "robots.txt",
        TemplateView.as_view(template_name="robots.txt", content_type="text/plain"),
    ),
    path("admin/", admin.site.urls),               # Django 기본 admin (요구사항: 별도)
    path("", include("portfolio.urls")),           # 소개/프로젝트/메인
    path("board/", include("board.urls")),         # 게시판/게시글/댓글
    path("operator/", include("operator_panel.urls")),  # /operator/ 운영자 화면
    path("uploads/", include("uploads.urls")),     # 프로필 사진 업로드
    # 가상 고객 데이터(demo_records)는 전용 웹 페이지를 두지 않는다.
    # 유출은 오직 DB 파일(db.sqlite3) 읽기(RCE)로만 재현된다 — docs/VULN_FIX_COMPARISON.md §7.
    # lab 앱은 웹 라우트가 없다(상태 확인은 manage.py lab_status, 공격자 수집기는 별도 스크립트).
]

# 업로드 파일을 '실제 업로드 주소'(/media/avatars/<파일>)에서 처리한다.
# 실행 대상(.sh/.cgi)은 이 주소에서 바로 실행된다(실제 웹셸처럼). 아래 static() 보다 먼저 와야 한다.
urlpatterns += [path("media/avatars/<str:name>", uploads_views.serve_avatar)]

# 그 밖의 미디어(이미지 등)는 Django 가 그대로 정적 서빙(개발용).
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / "static")
