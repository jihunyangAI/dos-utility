"""프로그램이 끝난 뒤 셸의 현재 디렉터리를 바꾸기 위한 도우미.

자식 프로세스는 부모 셸의 디렉터리를 바꿀 수 없으므로, 갈 곳을 파일에 적어 두고
셸 쪽 래퍼(m.bat / m.ps1, 또는 --install 로 셸 설정에 넣는 함수)가 그 파일을 읽어 cd 한다.
"""
import argparse
import os
import sys

PROGRAMS = ("m", "ncd", "yang")
_BEGIN, _END = "# >>> dosutil (m, ncd, yang) >>>", "# <<< dosutil (m, ncd, yang) <<<"


def add_args(parser: argparse.ArgumentParser):
    parser.add_argument("--cdfile", help=argparse.SUPPRESS)
    parser.add_argument("--cdenc", default="oem", help=argparse.SUPPRESS)
    parser.add_argument("--install", action="store_true",
                        help="셸 설정에 m, ncd, yang 함수를 넣는다 (끝난 뒤 디렉터리 이동용)")
    parser.add_argument("--uninstall", action="store_true", help="--install 로 넣은 설정을 뺀다")


def write_cd(cdfile, enc, path):
    if not cdfile or not path:
        return
    if enc == "oem" and os.name == "nt":
        import ctypes
        cp = ctypes.windll.kernel32.GetConsoleOutputCP() or ctypes.windll.kernel32.GetOEMCP()
        encoding = f"cp{cp}"
    else:
        encoding = "utf-8"
    with open(cdfile, "w", encoding=encoding, errors="replace") as f:
        f.write(path)


# ---------------------------------------------------------------- 셸 설정 설치

def _command_for(prog):
    """셸에서 그 프로그램을 부르는 명령 (실행 파일이면 같은 폴더의 m / ncd / yang)."""
    if getattr(sys, "frozen", False):
        folder = os.path.dirname(os.path.abspath(sys.executable))
        exe = os.path.join(folder, prog + (".exe" if os.name == "nt" else ""))
        return [exe]
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [sys.executable, os.path.join(here, prog + ".py")]


def _ps_quote(s):
    return "'" + s.replace("'", "''") + "'"


def _sh_quote(s):
    return "'" + s.replace("'", "'\\''") + "'"


def _block_powershell():
    lines = [_BEGIN]
    for p in PROGRAMS:
        cmd = " ".join(_ps_quote(c) for c in _command_for(p))
        lines.append(
            f"function {p} {{ $f = [IO.Path]::GetTempFileName(); & {cmd} --cdfile $f --cdenc utf8 @args; "
            "$d = Get-Content -LiteralPath $f -Raw -Encoding UTF8; "
            "Remove-Item -LiteralPath $f -ErrorAction SilentlyContinue; "
            "if ($d) { Set-Location -LiteralPath $d.Trim() } }")
    lines.append(_END)
    return "\n".join(lines) + "\n"


def _block_posix():
    lines = [_BEGIN]
    for p in PROGRAMS:
        cmd = " ".join(_sh_quote(c) for c in _command_for(p))
        lines.append(
            f'{p}() {{ local f d; f="$(mktemp)"; {cmd} --cdfile "$f" --cdenc utf8 "$@"; '
            'd="$(cat "$f")"; rm -f "$f"; [ -n "$d" ] && cd "$d"; }')
    lines.append(_END)
    return "\n".join(lines) + "\n"


def _documents_dir():
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:   # CSIDL_PERSONAL
            return buf.value
    except (OSError, AttributeError):
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def _targets():
    if os.name == "nt":
        docs = _documents_dir()
        return [os.path.join(docs, "WindowsPowerShell", "Microsoft.PowerShell_profile.ps1"),
                os.path.join(docs, "PowerShell", "Microsoft.PowerShell_profile.ps1")], _block_powershell()
    home = os.path.expanduser("~")
    files = [os.path.join(home, ".zshrc")]
    for extra in (".bashrc", ".bash_profile"):
        p = os.path.join(home, extra)
        if os.path.exists(p):
            files.append(p)
    return files, _block_posix()


def _strip_block(text):
    if _BEGIN not in text:
        return text
    head, _, rest = text.partition(_BEGIN)
    _, _, tail = rest.partition(_END)
    return head.rstrip("\n") + ("\n" if head.strip() else "") + tail.lstrip("\n")


def _edit(path, block):
    old = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            old = f.read()
    new = _strip_block(old)
    if block:
        new = (new.rstrip("\n") + "\n\n" if new.strip() else "") + block
    if new == old:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return True


def handle_install(args):
    """--install / --uninstall 을 처리했으면 True."""
    if not (args.install or args.uninstall):
        return False
    files, block = _targets()
    if args.uninstall:
        block = ""
    for path in files:
        try:
            changed = _edit(path, block)
            print(("고침: " if changed else "그대로: ") + path)
        except OSError as e:
            print(f"고치지 못함: {path} ({e})", file=sys.stderr)
    if args.install:
        print()
        print("새 터미널을 열면 m, ncd, yang 을 쓸 수 있고, 끝난 뒤 그 디렉터리로 이동합니다.")
        if os.name == "nt":
            print("PowerShell 에서 설정 파일 실행이 막혀 있으면 한 번만:")
            print("  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned")
    else:
        print("\n뺐습니다. 새 터미널부터 적용됩니다.")
    return True
