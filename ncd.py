"""NCD - 디렉터리 트리 이동.

  ncd            트리 화면을 띄운다
  ncd 이름       이름이 맞는 디렉터리로 바로 이동 (다시 실행하면 다음 후보)
  ncd a\\b        경로 조각으로 찾기
  ncd d:         D 드라이브 트리 화면
  ncd /r         현재 드라이브 트리를 다시 검색
"""
import argparse
import os
import re
import sys
import time
import traceback

from dosutil import ncd_ui, shellcd, tree
from dosutil.term import Screen


def console_progress():
    last = [0.0]

    def cb(count, path):
        now = time.monotonic()
        if now - last[0] >= 0.1:
            last[0] = now
            sys.stderr.write(f"\r디렉터리 검색 중... {count:,}개 ")
            sys.stderr.flush()
    return cb


def run_ui(start, classic=False, force=False):
    scr = Screen(80, 25) if classic else Screen()
    scr.start()
    result, error = None, None
    try:
        result = ncd_ui.choose(scr, start, force=force)
    except Exception:
        error = traceback.format_exc()
    finally:
        scr.stop()
    if error:
        print(error, file=sys.stderr)
    return result


def main():
    ap = argparse.ArgumentParser(prog="ncd", description="NCD 스타일 디렉터리 이동",
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("query", nargs="*", help="찾을 디렉터리 이름")
    ap.add_argument("--classic", action="store_true", help="옛날처럼 80x25 크기로 표시")
    shellcd.add_args(ap)
    argv = ["--help" if a == "/?" else a for a in sys.argv[1:]]
    args = ap.parse_args(argv)
    if shellcd.handle_install(args):
        return 0
    q = " ".join(args.query).strip()
    cwd = os.getcwd()

    if q.lower() in ("/r", "-r"):
        root = tree.drive_root(cwd)
        t = tree.get_tree(root, console_progress(), force=True)
        sys.stderr.write("\r")
        print(f"{root} 트리를 다시 검색했습니다: 디렉터리 {tree.count_nodes(t) - 1:,}개")
        return 0

    if not q:
        target = run_ui(cwd, args.classic)
    elif re.fullmatch(r"[A-Za-z]:\\?", q):
        target = run_ui(q[0].upper() + ":\\", args.classic)
    elif os.path.isdir(q) and (os.sep in q or q in (".", "..")):
        target = os.path.abspath(q)
    else:
        root = tree.drive_root(cwd)
        first = not tree.has_tree(root)
        t = tree.get_tree(root, console_progress() if first else None)
        if first:
            sys.stderr.write("\r" + " " * 40 + "\r")
        node = tree.pick_match(tree.find_matches(t, q), cwd)
        if node is None:
            print(f"'{q}' 디렉터리를 찾지 못했습니다. (트리가 오래됐다면 ncd /r)", file=sys.stderr)
            return 1
        target = tree.full_path(node)
        if not os.path.isdir(target):
            print(f"{target} 이(가) 더 이상 없습니다. ncd /r 로 다시 검색하세요.", file=sys.stderr)
            return 1
        print(target)

    if target:
        shellcd.write_cd(args.cdfile, args.cdenc, target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
