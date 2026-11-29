"""실행 파일 만들기: m, ncd, yang 을 각각 파일 하나로 (PyInstaller).

  Windows:  python build.py      →  dist/windows/m.exe, ncd.exe, yang.exe
  macOS:    python3 build.py     →  dist/mac/m, ncd, yang

PyInstaller 는 지금 쓰는 OS 용 실행 파일만 만들 수 있습니다.
macOS 용은 Mac 에서 이 스크립트를 실행하세요 (없으면 PyInstaller 를 먼저 설치합니다).
"""
import os
import platform
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAMS = ("m", "ncd", "yang")
EXCLUDE = ("tkinter", "unittest", "pydoc", "doctest", "xmlrpc", "email", "http", "sqlite3")


def main():
    for stream in (sys.stdout, sys.stderr):          # 한글을 못 쓰는 콘솔(cp1252 등)에서도 죽지 않게
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    if sys.version_info < (3, 12):
        sys.exit("Python 3.12 이상이 필요합니다.")
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller 를 설치합니다...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "pyinstaller"])

    osname = {"Windows": "windows", "Darwin": "mac"}.get(platform.system(), platform.system().lower())
    dist = os.path.join(HERE, "dist", osname)
    work = os.path.join(HERE, "build")
    only = [a for a in sys.argv[1:] if a in PROGRAMS] or PROGRAMS
    for prog in only:
        print(f"--- {prog} ---")
        cmd = [sys.executable, "-m", "PyInstaller", "--onefile", "--console", "--noconfirm", "--clean",
               "--log-level", "WARN", "--name", prog,
               "--distpath", dist, "--workpath", os.path.join(work, prog), "--specpath", work,
               "--paths", HERE]
        for mod in EXCLUDE:
            cmd += ["--exclude-module", mod]
        cmd.append(os.path.join(HERE, prog + ".py"))
        subprocess.check_call(cmd, cwd=HERE)

    print()
    print(f"완성: {dist}")
    for prog in only:
        name = prog + (".exe" if osname == "windows" else "")
        p = os.path.join(dist, name)
        if os.path.exists(p):
            print(f"  {name:10} {os.path.getsize(p) / 1024 / 1024:.1f} MB")
    print()
    print("끝난 뒤 셸 디렉터리까지 바뀌게 하려면 한 번만:")
    print(f"  {os.path.join(dist, 'yang')} --install")


if __name__ == "__main__":
    main()
