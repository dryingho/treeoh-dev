# DB 유출 범위 확인 스크립트 (SQLite 기준).
#
# 장고 내장 SQLite 에는 DB 계정/권한(GRANT) 개념이 없다. DB 는 '파일 하나'(db.sqlite3)다.
# 따라서 유출은 '최소 권한 계정이 일부 테이블만 본다'가 아니라,
#   파일(db.sqlite3)을 '읽을 수 있으면 → DB 전체가 그대로 노출' 이다.
#     - demo_records_democustomer : 가상 고객 (민감 필드는 Fernet '암호문')
#     - auth_user                 : 로그인 비밀번호 '해시'(PBKDF2)
# 해시 필드든 암호문 필드든, 파일을 읽는 순간 전부 드러난다(권한으로 범위를 좁힐 수 없음).
# 단, 민감 필드는 암호문이라 '평문'까지 보려면 암호화 키가 더 필요하다(scripts/db_key_demo.py).
#
# 사용:
#   python scripts/leak_demo.py
#   python scripts/leak_demo.py --db /path/to/db.sqlite3
import argparse
import os
import sqlite3
from datetime import datetime

# 파일을 읽으면 '전부' 노출된다는 것을 보여줄 민감 테이블들
SENSITIVE_TABLES = [
    ("demo_records_democustomer", "가상 고객(민감 필드는 암호문)"),
    ("auth_user", "로그인 계정(비밀번호 해시)"),
    ("operator_panel_auditlog", "감사 로그"),
    ("board_comment", "댓글"),
]


def default_db_path():
    # 실행된 웹셸이 받는 환경변수(LAB_LEAK_DB_NAME = SQLite 파일 경로) → 프로젝트 루트 순.
    env = os.environ.get("LAB_LEAK_DB_NAME") or os.environ.get("LAB_SQLITE_PATH")
    if env:
        return env
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "db.sqlite3"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=default_db_path(),
                    help="db.sqlite3 경로 (기본: LAB_LEAK_DB_NAME 또는 프로젝트 루트)")
    ap.add_argument("--evidence-dir",
                    default=os.environ.get("LAB_MEDIA_ROOT",
                                           os.path.join(os.path.dirname(__file__), "..", "shared", "uploads")))
    args = ap.parse_args()

    lines = []

    def say(s=""):
        print(s)
        lines.append(s)

    say("====== DB 유출 범위 확인 (SQLite = 파일 하나) ======")
    say("시간: " + datetime.now().isoformat())
    say("DB 파일: " + args.db)
    say("")

    if not os.path.isfile(args.db):
        say("[실패] DB 파일을 찾을 수 없습니다: " + args.db)
        say("-> --db 로 경로를 지정하거나, 프로젝트 루트에서 실행하세요.")
        save(args, lines)
        return

    # 파일을 '읽을 수 있으면' 계정/비밀번호 없이 그대로 열린다(권한 경계 없음).
    try:
        conn = sqlite3.connect("file:%s?mode=ro" % args.db, uri=True)
    except Exception as e:
        say("[열기 실패] " + str(e))
        save(args, lines)
        return

    say("[열림] 계정/비밀번호 없이 파일만 읽으면 DB 전체가 열린다(권한 경계 없음).")
    say("")
    cur = conn.cursor()

    say("--- 노출 범위: 전부 읽힘 (범위 제한 없음) ---")
    for table, desc in SENSITIVE_TABLES:
        try:
            cur.execute("SELECT count(*) FROM " + table + ";")
            n = cur.fetchone()[0]
            say("  %-28s %6d 행  (%s)" % (table, n, desc))
        except Exception as e:
            say("  %-28s 읽기 실패: %s" % (table, str(e).splitlines()[0]))
    say("")

    # 구체적 노출 샘플: 민감 필드(암호문) + 로그인 해시
    say("--- 구체적 노출 샘플 ---")
    try:
        cur.execute("SELECT name, email, lab_plaintext_password FROM demo_records_democustomer LIMIT 3;")
        for row in cur.fetchall():
            pw = (row[2] or "")
            say("  [암호문] %s / %s / pw=%s" % (row[0], row[1], (pw[:32] + "..." if len(pw) > 32 else pw)))
    except Exception as e:
        say("  demo_records 샘플 실패: " + str(e).splitlines()[0])
    try:
        cur.execute("SELECT username, password FROM auth_user LIMIT 3;")
        for row in cur.fetchall():
            say("  [해시] %s / %s" % (row[0], row[1]))
    except Exception as e:
        say("  auth_user 샘플 실패: " + str(e).splitlines()[0])

    conn.close()
    say("")
    say("결론: SQLite 는 파일 하나이므로 '파일을 읽을 수 있으면 DB 전체가 노출'된다.")
    say("      로그인 해시가 그대로 드러나고, 민감 필드는 '암호문'으로 드러난다(권한으로 범위를 좁힐 수 없음).")
    say("      민감 필드의 '평문'까지 보려면 암호화 키가 더 필요하다 → scripts/db_key_demo.py")
    say("      방어: ① RCE/파일 읽기 자체를 차단  ② db.sqlite3 의 OS 파일 권한 최소화")
    say("            ③ 평문 저장 금지(해시)  ④ 복원 필요 PII 는 암호화 저장(단, 키는 분리 보관)")
    say("            — 파일을 털려도 피해를 줄이는 심층 방어.")
    save(args, lines)


# 증거 파일로 저장
def save(args, lines):
    folder = os.path.join(args.evidence_dir, "_evidence")
    os.makedirs(folder, exist_ok=True)
    name = "leak_scope_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".txt"
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines))
    print("[증거] " + path)


if __name__ == "__main__":
    main()
