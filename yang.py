"""YANG - 왼쪽 NCD 트리 + 오른쪽 파일 목록.  사용법: yang [경로]"""
import argparse
import os
import sys
import traceback

from dosutil import shellcd
from dosutil import yang
from dosutil.term import Screen


def main():
    ap = argparse.ArgumentParser(prog="yang", description="NCD 트리 + M 파일 목록")
    ap.add_argument("path", nargs="?", default=".", help="시작할 디렉터리")
    ap.add_argument("--classic", action="store_true", help="옛날처럼 80x25 크기로 표시")
    shellcd.add_args(ap)
    args = ap.parse_args()
    if shellcd.handle_install(args):
        return 0

    start = os.path.abspath(args.path)
    if not os.path.isdir(start):
        print(f"디렉터리가 없습니다: {args.path}", file=sys.stderr)
        return 1

    scr = Screen(80, 25) if args.classic else Screen()
    scr.start()
    result, error = None, None
    try:
        result = yang.run(scr, start)
    except Exception:
        error = traceback.format_exc()
    finally:
        scr.stop()
    if error:
        print(error, file=sys.stderr)
        return 1
    shellcd.write_cd(args.cdfile, args.cdenc, result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
