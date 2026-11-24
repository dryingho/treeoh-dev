from django.db import models  # noqa: F401

# lab 앱에는 모델이 없다.
# (세션 탈취 쿠키는 피해 사이트가 아니라 공격자가 따로 띄우는 수집 서버로 넘어간다 —
#  scripts/attacker_collector.py. 과거의 CollectorHit 모델은 제거됨.)
