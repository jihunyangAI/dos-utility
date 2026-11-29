"""파일 시스템 작업: 목록, 정렬, 복사/이동/삭제, 드라이브 정보."""
import os
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass

A_READONLY, A_HIDDEN, A_SYSTEM, A_ARCHIVE = 0x1, 0x2, 0x4, 0x20

EXEC_EXT = {".exe", ".com", ".bat", ".cmd"}
# 파일 종류 → 확장자 (M 의 색 구분용)
FILE_KINDS = {
    "exec":    ".exe .com .msi .bat .cmd",
    "script":  ".ps1 .sh .vbs .wsf .reg",
    "archive": ".zip .arj .lzh .rar .7z .gz .tar .cab .tgz .bz2 .xz .zst .iso .img .jar",
    "image":   ".png .jpg .jpeg .gif .bmp .pcx .ico .webp .svg .tif .tiff .psd .heic",
    "audio":   ".mp3 .wav .mid .midi .flac .ogg .m4a .aac .wma .voc .mod",
    "video":   ".mp4 .avi .mkv .mov .wmv .webm .flv .mpg .mpeg .m4v",
    "text":    ".txt .md .log .rtf .nfo .diz .1st .me",
    "office":  ".doc .docx .hwp .hwpx .pdf .xls .xlsx .ppt .pptx .odt .ods .odp",
    "code":    ".py .c .h .cpp .hpp .pas .bas .asm .js .ts .java .go .rs .cs .kt .rb .php .lua .swift",
    "data":    ".html .htm .css .json .xml .yml .yaml .toml .csv .sql .db .sqlite .ipynb",
    "system":  ".dll .sys .drv .ocx .inf .ini .cfg .conf .dat .bin .ttf .otf .fon",
}
EXT_KIND = {e: k for k, exts in FILE_KINDS.items() for e in exts.split()}


def kind_of(ext):
    return EXT_KIND.get(ext.lower())


SORT_NAMES = ("이름", "확장자", "크기", "시간")


@dataclass
class Entry:
    name: str
    is_dir: bool
    size: int = 0
    mtime: float = 0.0
    attrs: int = 0
    is_up: bool = False
    mode: int = 0

    @property
    def ext(self):
        return "" if self.is_dir else os.path.splitext(self.name)[1].lower()

    @property
    def hidden(self):
        return bool(self.attrs & (A_HIDDEN | A_SYSTEM))

    @property
    def is_exec(self):
        if self.is_dir:
            return False
        if _WIN:
            return self.ext in EXEC_EXT
        return bool(self.mode & 0o111) and self.ext not in EXT_KIND    # 실행 권한이 있는 파일

    def attr_str(self):
        a = self.attrs
        return "".join(c if a & bit else "-" for c, bit in
                       (("R", A_READONLY), ("H", A_HIDDEN), ("S", A_SYSTEM), ("A", A_ARCHIVE)))


_WIN = os.name == "nt"
_MAC = sys.platform == "darwin"


def is_root(path):
    return os.path.dirname(path) == path


def list_dir(path, show_hidden=False):
    """디렉터리 내용을 Entry 목록으로. 실패하면 OSError."""
    entries = []
    if not is_root(path):
        entries.append(Entry("..", True, is_up=True))
    with os.scandir(path) as it:
        for e in it:
            try:
                st = e.stat(follow_symlinks=False)
                is_dir = e.is_dir()
            except OSError:
                continue
            if _WIN:
                attrs = getattr(st, "st_file_attributes", 0)
            else:                                   # 점(.)으로 시작하거나 Finder 숨김 플래그
                attrs = 0
                if e.name.startswith(".") or getattr(st, "st_flags", 0) & 0x8000:
                    attrs |= A_HIDDEN
                if not st.st_mode & stat.S_IWUSR:
                    attrs |= A_READONLY
            if not show_hidden and attrs & (A_HIDDEN | A_SYSTEM):
                continue
            entries.append(Entry(e.name, is_dir, 0 if is_dir else st.st_size, st.st_mtime, attrs,
                                 mode=st.st_mode))
    return entries


def sort_entries(entries, mode=0):
    up = [e for e in entries if e.is_up]
    dirs = sorted((e for e in entries if e.is_dir and not e.is_up), key=lambda e: e.name.lower())
    files = [e for e in entries if not e.is_dir]
    if mode == 1:
        files.sort(key=lambda e: (e.ext, e.name.lower()))
    elif mode == 2:
        files.sort(key=lambda e: (-e.size, e.name.lower()))
    elif mode == 3:
        files.sort(key=lambda e: (-e.mtime, e.name.lower()))
    else:
        files.sort(key=lambda e: e.name.lower())
    return up + dirs + files


def short_size(n):
    """9칸에 들어가는 크기 표시."""
    if n < 100_000_000:
        return f"{n:,}" if n < 10_000_000 else str(n)
    if n < 1024 ** 3 * 100:
        return f"{n / 1024 ** 2:.0f}M"
    return f"{n / 1024 ** 3:.0f}G"


def free_space(path):
    try:
        return shutil.disk_usage(path).free
    except OSError:
        return None


# ---------------------------------------------------------------- 드라이브

_DRIVE_TYPES = {2: "이동식 디스크", 3: "고정 디스크", 4: "네트워크", 5: "CD-ROM", 6: "RAM 디스크"}


def drives():
    """[(루트 경로, 표시 이름, 종류, 볼륨 이름), ...]"""
    if not _WIN:
        out = [("/", "/", "시작 디스크", "")]
        vol = "/Volumes" if _MAC else "/media"
        try:
            for name in sorted(os.listdir(vol)):
                p = os.path.join(vol, name)
                if os.path.isdir(p) and not os.path.islink(p):
                    out.append((p + "/", name, "볼륨", ""))
        except OSError:
            pass
        return out
    import ctypes
    k32 = ctypes.windll.kernel32
    mask = k32.GetLogicalDrives()
    out = []
    for i in range(26):
        if not mask & (1 << i):
            continue
        letter = chr(65 + i)
        root = f"{letter}:\\"
        kind = _DRIVE_TYPES.get(k32.GetDriveTypeW(root), "")
        label = ""
        if kind not in ("CD-ROM", "이동식 디스크"):   # 빈 드라이브에서 기다리지 않도록
            buf = ctypes.create_unicode_buffer(261)
            if k32.GetVolumeInformationW(root, buf, 261, None, None, None, None, 0):
                label = buf.value
        out.append((root, f"{letter}:", kind, label))
    return out


def open_file(path):
    """연결된 프로그램으로 연다."""
    if _WIN:
        os.startfile(path)
    else:
        subprocess.Popen(["open" if _MAC else "xdg-open", path],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def default_editor():
    if os.environ.get("EDITOR"):
        return os.environ["EDITOR"]
    if _WIN:
        return "notepad"
    return "nano" if shutil.which("nano") else "vi"


# ---------------------------------------------------------------- 복사/이동/삭제

def same_path(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def is_inside(child, parent):
    c = os.path.normcase(os.path.abspath(child))
    p = os.path.normcase(os.path.abspath(parent)).rstrip("\\/")
    return c.startswith(p + os.sep)


def _onexc(func, path, exc):
    # 읽기 전용 파일이면 속성을 풀고 다시 시도
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        raise exc


def remove_permanent(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path, onexc=_onexc)
    else:
        try:
            os.remove(path)
        except PermissionError:
            os.chmod(path, stat.S_IWRITE)
            os.remove(path)


def copy_entry(src, dst):
    if os.path.isdir(src):
        shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


def move_entry(src, dst):
    if os.path.lexists(dst):
        if os.path.isdir(src) and os.path.isdir(dst):
            shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)
            remove_permanent(src)
            return
        remove_permanent(dst)
    shutil.move(src, dst)


def recycle(paths):
    """휴지통으로 보낸다. 성공하면 True."""
    if not paths:
        return True
    if _WIN:
        return _recycle_win(paths)
    return _recycle_posix(paths)


def _trash_name(folder, name):
    base, ext = os.path.splitext(name)
    cand, i = name, 1
    while os.path.lexists(os.path.join(folder, cand)):
        i += 1
        cand = f"{base} {i}{ext}"
    return cand


def _recycle_posix(paths):
    import datetime
    import urllib.parse
    if _MAC:
        files = os.path.expanduser("~/.Trash")
        info = None
    else:
        base = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "Trash")
        files, info = os.path.join(base, "files"), os.path.join(base, "info")
        os.makedirs(info, exist_ok=True)
    try:
        os.makedirs(files, exist_ok=True)
    except OSError:
        return False
    ok = True
    for p in paths:
        p = os.path.abspath(p)
        name = _trash_name(files, os.path.basename(p))
        try:
            if info:
                with open(os.path.join(info, name + ".trashinfo"), "w", encoding="utf-8") as f:
                    f.write("[Trash Info]\nPath=" + urllib.parse.quote(p) +
                            "\nDeletionDate=" + datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S") + "\n")
            shutil.move(p, os.path.join(files, name))
        except OSError:
            ok = False
    return ok


def _recycle_win(paths):
    import ctypes
    from ctypes import wintypes

    class _SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                    ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                    ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE = 3
    flags = 0x4 | 0x10 | 0x40 | 0x400   # SILENT | NOCONFIRMATION | ALLOWUNDO | NOERRORUI
    p_from = "\0".join(os.path.abspath(p) for p in paths) + "\0"
    op = _SHFILEOPSTRUCTW(None, FO_DELETE, p_from, None, flags, False, None, None)
    rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return rc == 0 and not op.fAnyOperationsAborted
