"""터미널 처리: VT 출력, 셀 단위 화면 버퍼, 키 입력, 글자 폭 계산."""
import ctypes
import os
import shutil
import sys
import unicodedata
from ctypes import wintypes

# DOS 16색 (텍스트 모드 순서)
BLACK, BLUE, GREEN, CYAN, RED, MAGENTA, BROWN, LGRAY = range(8)
DGRAY, LBLUE, LGREEN, LCYAN, LRED, LMAGENTA, YELLOW, WHITE = range(8, 16)
_DOS2ANSI = (0, 4, 2, 6, 1, 5, 3, 7)


def enable_vt():
    """Windows 콘솔에서 ANSI 이스케이프 처리를 켠다."""
    if os.name != "nt":
        return
    k32 = ctypes.windll.kernel32
    h = k32.GetStdHandle(-11)
    mode = ctypes.c_uint32()
    if k32.GetConsoleMode(h, ctypes.byref(mode)):
        k32.SetConsoleMode(h, mode.value | 0x0004)


# ---------------------------------------------------------------- 글자 폭

def char_width(ch):
    if ch.isascii():
        return 1
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def text_width(s):
    if s.isascii():
        return len(s)
    return sum(char_width(c) for c in s)


def clean(s):
    """제어 문자를 '?'로 바꾼다 (화면이 깨지지 않도록)."""
    return "".join("?" if (ord(c) < 32 or ord(c) == 127) else c for c in s)


def truncate(s, width, mark="~"):
    """s 를 최대 width 칸으로 자른다 (채우지는 않음)."""
    if width <= 0:
        return ""
    if text_width(s) <= width:
        return s
    limit = width - len(mark)
    out, cur = [], 0
    for c in s:
        cw = char_width(c)
        if cur + cw > limit:
            break
        out.append(c)
        cur += cw
    return "".join(out) + mark[:width]


def truncate_left(s, width, mark=".."):
    """앞부분을 잘라 뒷부분을 남긴다 (긴 경로 표시용)."""
    if text_width(s) <= width:
        return s
    limit = width - len(mark)
    out, cur = [], 0
    for c in reversed(s):
        cw = char_width(c)
        if cur + cw > limit:
            break
        out.append(c)
        cur += cw
    return mark[:width] + "".join(reversed(out))


def fit(s, width, right=False, fill=" "):
    """s 를 정확히 width 칸으로 맞춘다."""
    s = truncate(s, width)
    pad = fill * (width - text_width(s))
    return pad + s if right else s + pad


# ---------------------------------------------------------------- 화면

def _sgr(attr):
    fg, bg = attr
    f = 30 + _DOS2ANSI[fg] if fg < 8 else 90 + _DOS2ANSI[fg - 8]
    b = 40 + _DOS2ANSI[bg] if bg < 8 else 100 + _DOS2ANSI[bg - 8]
    return f"\x1b[0;{f};{b}m"


class Screen:
    """DOS 화면을 흉내 내는 셀 버퍼. 매 프레임 begin() → 그리기 → flush().

    width/height 가 None 이면 터미널 창 전체를 쓴다 (창 크기를 바꾸면 따라간다).
    """

    def __init__(self, width=None, height=None, headless=False):
        self.want = (width, height)
        self.headless = headless
        self.w, self.h = width, height
        self.offx = self.offy = 0
        self.term = None
        self._last_term = None
        self.chars, self.attrs = [], []
        self.text_lines = []          # headless 모드에서 마지막 화면 내용
        if not headless:
            enable_vt()

    def _write(self, s):
        sys.stdout.write(s)
        sys.stdout.flush()

    def start(self):
        if not self.headless:
            self._write("\x1b[?1049h\x1b[?25l\x1b[0m\x1b[2J")
            input_mode_on()
        self._last_term = None

    def stop(self):
        if not self.headless:
            input_mode_off()
            self._write("\x1b[0m\x1b[2J\x1b[H\x1b[?25h\x1b[?1049l")

    suspend = stop
    resume = start

    def begin(self, fg=LGRAY, bg=BLUE):
        if self.headless:
            tw, th = (self.want[0] or 80), (self.want[1] or 25)
        else:
            tw, th = shutil.get_terminal_size((80, 25))
        self.term = (tw, th)
        self.w = max(20, min(self.want[0] or tw, tw))
        self.h = max(10, min(self.want[1] or th, th))
        self.offx = max(0, (tw - self.w) // 2)
        self.offy = max(0, (th - self.h) // 2)
        a = (fg, bg)
        self.chars = [[" "] * self.w for _ in range(self.h)]
        self.attrs = [[a] * self.w for _ in range(self.h)]

    def put(self, x, y, text, fg=LGRAY, bg=BLUE):
        if y < 0 or y >= self.h:
            return
        row, at = self.chars[y], self.attrs[y]
        a = (fg, bg)
        for ch in text:
            cw = char_width(ch)
            if cw == 0:
                continue
            if x >= self.w:
                break
            if x >= 0:
                if cw == 2 and x + 1 >= self.w:      # 오른쪽 끝에 걸린 넓은 글자
                    ch, cw = " ", 1
                if row[x] == "" and x > 0:           # 넓은 글자의 오른쪽 절반을 덮음
                    row[x - 1] = " "
                last = x + cw - 1
                if last + 1 < self.w and row[last + 1] == "":
                    row[last + 1] = " "
                row[x] = ch
                at[x] = a
                if cw == 2:
                    row[x + 1] = ""
                    at[x + 1] = a
            x += cw

    def put_clipped(self, x, y, text, fg, bg, skip=0, width=None):
        """text 의 앞 skip 칸을 건너뛰고 최대 width 칸만 x 위치에 그린다."""
        if width is None:
            width = self.w - x
        if width <= 0:
            return 0
        pos, used, out = 0, 0, []
        for c in text:
            cw = char_width(c)
            if cw == 0:
                continue
            if pos < skip:
                if pos + cw > skip:                  # 왼쪽 경계에 걸친 넓은 글자
                    out.append(" ")
                    used += 1
                pos += cw
                continue
            if used + cw > width:
                if used < width:
                    out.append(" " * (width - used))
                    used = width
                break
            out.append(c)
            used += cw
            pos += cw
        self.put(x, y, "".join(out), fg, bg)
        return used

    def fill(self, x, y, w, h, ch=" ", fg=LGRAY, bg=BLUE):
        for i in range(h):
            self.put(x, y + i, ch * w, fg, bg)

    def flush(self):
        if self.headless:
            self.text_lines = ["".join(r) for r in self.chars]
            return
        out = ["\x1b[?25l"]
        if self.term != self._last_term:
            out.append("\x1b[0m\x1b[2J")
            self._last_term = self.term
        for y in range(self.h):
            out.append(f"\x1b[{self.offy + y + 1};{self.offx + 1}H")
            last = None
            row, at = self.chars[y], self.attrs[y]
            for x in range(self.w):
                ch = row[x]
                if ch == "":
                    continue
                a = at[x]
                if a != last:
                    out.append(_sgr(a))
                    last = a
                out.append(ch)
        out.append("\x1b[0m")
        self._write("".join(out))


def box(scr, x, y, w, h, fg, bg, title=None, double=True, fill=True):
    tl, tr, bl, br, hz, vt = ("╔", "╗", "╚", "╝", "═", "║") if double else ("┌", "┐", "└", "┘", "─", "│")
    scr.put(x, y, tl + hz * (w - 2) + tr, fg, bg)
    for i in range(1, h - 1):
        scr.put(x, y + i, vt, fg, bg)
        if fill:
            scr.put(x + 1, y + i, " " * (w - 2), fg, bg)
        scr.put(x + w - 1, y + i, vt, fg, bg)
    scr.put(x, y + h - 1, bl + hz * (w - 2) + br, fg, bg)
    if title:
        t = " " + truncate(title, w - 6) + " "
        scr.put(x + (w - text_width(t)) // 2, y, t, fg, bg)


def keybar(scr, y, items):
    """맨 아래 기능키 줄: items = [(키, 이름), ...]"""
    scr.put(0, y, " " * scr.w, LGRAY, BLACK)
    slot = scr.w // len(items)
    x = 0
    for key, label in items:
        scr.put(x, y, key, WHITE, BLACK)
        lw = slot - text_width(key) - 1
        scr.put(x + text_width(key), y, fit(label, lw), BLACK, CYAN)
        x += slot


# ---------------------------------------------------------------- 키 / 마우스 입력
#
# 콘솔 API(ReadConsoleInputW)로 키와 마우스를 함께 받는다.
# getkey() 는 키 이름("UP", "F1", "ENTER", 글자 하나 ...)을 돌려주고,
# getkey(mouse=True) 는 마우스일 때 ("MOUSE", 종류, x, y) 를 돌려준다.
#   종류: "click", "dclick", "wheelup", "wheeldown"   (x, y 는 터미널 창 기준 0부터)

_VK = {0x26: "UP", 0x28: "DOWN", 0x25: "LEFT", 0x27: "RIGHT", 0x24: "HOME", 0x23: "END",
       0x21: "PGUP", 0x22: "PGDN", 0x2D: "INS", 0x2E: "DEL",
       **{0x70 + i: f"F{i + 1}" for i in range(12)}}
_PLAIN = {"\r": "ENTER", "\n": "ENTER", "\x1b": "ESC", "\x08": "BS", "\t": "TAB", "\x03": "ESC"}

# 한글 입력 상태에서 눌린 명령키를 영문 키로 되돌린다 (두벌식 기준)
_HANGUL_KEYS = dict(zip("ㅁㅠㅊㅇㄷㄹㅎㅗㅑㅓㅏㅣㅡㅜㅐㅔㅂㄱㄴㅅㅕㅍㅈㅌㅛㅋ",
                        "abcdefghijklmnopqrstuvwxyz"))


class _COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]


class _KEY_EVENT(ctypes.Structure):
    _fields_ = [("bKeyDown", wintypes.BOOL), ("wRepeatCount", wintypes.WORD),
                ("wVirtualKeyCode", wintypes.WORD), ("wVirtualScanCode", wintypes.WORD),
                ("uChar", wintypes.WCHAR), ("dwControlKeyState", wintypes.DWORD)]


class _MOUSE_EVENT(ctypes.Structure):
    _fields_ = [("dwMousePosition", _COORD), ("dwButtonState", wintypes.DWORD),
                ("dwControlKeyState", wintypes.DWORD), ("dwEventFlags", wintypes.DWORD)]


class _EVENT(ctypes.Union):
    _fields_ = [("Key", _KEY_EVENT), ("Mouse", _MOUSE_EVENT), ("_pad", ctypes.c_byte * 16)]


class _INPUT_RECORD(ctypes.Structure):
    _fields_ = [("EventType", wintypes.WORD), ("Event", _EVENT)]


class _SMALL_RECT(ctypes.Structure):
    _fields_ = [("Left", ctypes.c_short), ("Top", ctypes.c_short),
                ("Right", ctypes.c_short), ("Bottom", ctypes.c_short)]


class _CSBI(ctypes.Structure):
    _fields_ = [("dwSize", _COORD), ("dwCursorPosition", _COORD), ("wAttributes", wintypes.WORD),
                ("srWindow", _SMALL_RECT), ("dwMaximumWindowSize", _COORD)]


_pending = []          # 반복 입력(wRepeatCount > 1)으로 쌓인 키
_saved_mode = None


def _k32():
    return ctypes.windll.kernel32


def _stdin():
    """콘솔 입력 핸들. 콘솔이 아니면 None."""
    if os.name != "nt":
        return None
    h = _k32().GetStdHandle(-10)
    mode = wintypes.DWORD()
    return h if _k32().GetConsoleMode(h, ctypes.byref(mode)) else None


def _win_input_on():
    """마우스 입력 켜기, 빠른 편집(드래그 선택) 끄기, Ctrl+C 를 키로 받기."""
    global _saved_mode
    h = _stdin()
    if h is None:
        return
    mode = wintypes.DWORD()
    _k32().GetConsoleMode(h, ctypes.byref(mode))
    if _saved_mode is None:
        _saved_mode = mode.value
    new = (mode.value | 0x0010 | 0x0080) & ~(0x0040 | 0x0200 | 0x0001)
    _k32().SetConsoleMode(h, new)


def _win_input_off():
    global _saved_mode
    h = _stdin()
    if h is not None and _saved_mode is not None:
        _k32().SetConsoleMode(h, _saved_mode)
    _saved_mode = None


def _window_top():
    info = _CSBI()
    if _k32().GetConsoleScreenBufferInfo(_k32().GetStdHandle(-11), ctypes.byref(info)):
        return info.srWindow.Left, info.srWindow.Top
    return 0, 0


def _decode(rec):
    """INPUT_RECORD → (이벤트, 반복 횟수). 쓸모없는 이벤트면 (None, 0)."""
    if rec.EventType == 1:                                   # KEY_EVENT
        k = rec.Event.Key
        if not k.bKeyDown:
            return None, 0
        rep = max(1, k.wRepeatCount)
        if k.wVirtualKeyCode in _VK:
            return _VK[k.wVirtualKeyCode], rep
        ch = k.uChar
        if ch and ch != "\x00":
            return _PLAIN.get(ch, ch), rep
        return None, 0
    if rec.EventType == 2:                                   # MOUSE_EVENT
        m = rec.Event.Mouse
        flags, btn = m.dwEventFlags, m.dwButtonState
        left, top = _window_top()
        x, y = m.dwMousePosition.X - left, m.dwMousePosition.Y - top
        if flags == 0 and btn & 1:
            return ("MOUSE", "click", x, y), 1
        if flags == 2 and btn & 1:
            return ("MOUSE", "dclick", x, y), 1
        if flags == 4:
            delta = (btn >> 16) & 0xFFFF
            return ("MOUSE", "wheeldown" if delta & 0x8000 else "wheelup", x, y), 1
    return None, 0


def _getkey_msvcrt():
    import msvcrt
    ch = msvcrt.getwch()
    if ch in ("\x00", "\xe0"):
        code = msvcrt.getwch()
        names = {"H": "UP", "P": "DOWN", "K": "LEFT", "M": "RIGHT", "G": "HOME", "O": "END",
                 "I": "PGUP", "Q": "PGDN", "R": "INS", "S": "DEL", "\x85": "F11", "\x86": "F12"}
        if ";" <= code <= "D":
            return f"F{ord(code) - ord(';') + 1}"
        return names.get(code, "?")
    return _PLAIN.get(ch, ch)


def _win_getkey(mouse=False):
    try:
        h = _stdin()
        if h is None:
            return _getkey_msvcrt()
        while True:
            if _pending:
                return _pending.pop(0)
            rec = _INPUT_RECORD()
            n = wintypes.DWORD()
            if not _k32().ReadConsoleInputW(h, ctypes.byref(rec), 1, ctypes.byref(n)):
                return _getkey_msvcrt()
            ev, rep = _decode(rec)
            if ev is None or (isinstance(ev, tuple) and not mouse):
                continue
            _pending.extend([ev] * (rep - 1))
            return ev
    except KeyboardInterrupt:
        return "ESC"


def _win_kbhit():
    if _pending:
        return True
    h = _stdin()
    if h is None:
        import msvcrt
        return msvcrt.kbhit()
    n = wintypes.DWORD()
    while _k32().GetNumberOfConsoleInputEvents(h, ctypes.byref(n)) and n.value:
        rec = _INPUT_RECORD()
        got = wintypes.DWORD()
        _k32().PeekConsoleInputW(h, ctypes.byref(rec), 1, ctypes.byref(got))
        ev, _ = _decode(rec)
        if isinstance(ev, str):
            return True
        _k32().ReadConsoleInputW(h, ctypes.byref(rec), 1, ctypes.byref(got))
    return False


# ---------------------------------------------------------------- macOS / 리눅스 터미널 입력
#
# termios 로 원시 입력 모드를 켜고, 이스케이프 시퀀스를 키 이름으로 바꾼다.
# 마우스는 xterm SGR 방식(\x1b[?1006h)으로 받는다.

_CSI_TILDE = {"1": "HOME", "7": "HOME", "4": "END", "8": "END", "2": "INS", "3": "DEL",
              "5": "PGUP", "6": "PGDN", "11": "F1", "12": "F2", "13": "F3", "14": "F4",
              "15": "F5", "17": "F6", "18": "F7", "19": "F8", "20": "F9", "21": "F10",
              "23": "F11", "24": "F12"}
_CSI_LETTER = {"A": "UP", "B": "DOWN", "C": "RIGHT", "D": "LEFT", "H": "HOME", "F": "END",
               "P": "F1", "Q": "F2", "R": "F3", "S": "F4"}
_POSIX_PLAIN = {"\r": "ENTER", "\n": "ENTER", "\x7f": "BS", "\x08": "BS", "\t": "TAB", "\x03": "ESC"}
_posix_saved = None
_last_click = (0.0, -1, -1)


def _posix_fd():
    try:
        fd = sys.stdin.fileno()
        return fd if os.isatty(fd) else None
    except (OSError, ValueError):
        return None


def _posix_input_on():
    global _posix_saved
    import termios
    fd = _posix_fd()
    if fd is None:
        return
    if _posix_saved is None:
        _posix_saved = termios.tcgetattr(fd)
    a = termios.tcgetattr(fd)
    a[0] &= ~(termios.IXON | termios.ICRNL | termios.INLCR)        # Ctrl+S/Q, CR 변환 끄기
    a[3] &= ~(termios.ECHO | termios.ICANON | termios.ISIG | termios.IEXTEN)
    a[6][termios.VMIN] = 1
    a[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, a)
    sys.stdout.write("\x1b[?1000h\x1b[?1006h")                    # 마우스 켜기
    sys.stdout.flush()


def _posix_input_off():
    global _posix_saved
    import termios
    fd = _posix_fd()
    sys.stdout.write("\x1b[?1006l\x1b[?1000l")
    sys.stdout.flush()
    if fd is not None and _posix_saved is not None:
        termios.tcsetattr(fd, termios.TCSANOW, _posix_saved)
    _posix_saved = None


_inbuf = bytearray()


def _fill(fd, timeout):
    """timeout 초 안에 들어온 바이트를 _inbuf 에 더한다. 들어온 게 있으면 True."""
    import select
    r, _, _ = select.select([fd], [], [], timeout)
    if not r:
        return False
    data = os.read(fd, 1024)
    if not data:
        return False
    _inbuf.extend(data)
    return True


def _take_char(fd):
    """_inbuf 에서 UTF-8 글자 하나를 꺼낸다 (모자라면 더 읽는다)."""
    while True:
        b0 = _inbuf[0]
        n = 1 if b0 < 0x80 else 2 if b0 >> 5 == 6 else 3 if b0 >> 4 == 14 else 4 if b0 >> 3 == 30 else 1
        if len(_inbuf) >= n:
            raw = bytes(_inbuf[:n])
            del _inbuf[:n]
            return raw.decode("utf-8", "replace")
        if not _fill(fd, 0.05):
            raw = bytes(_inbuf)
            _inbuf.clear()
            return raw.decode("utf-8", "replace")


def _parse_posix(fd):
    """_inbuf 앞에서 이벤트 하나를 꺼낸다. 쓸모없는 입력이면 None."""
    global _last_click
    import time
    ch = _take_char(fd)
    if ch != "\x1b":
        return _POSIX_PLAIN.get(ch, ch)
    if not _inbuf and not _fill(fd, 0.05):
        return "ESC"                                               # Esc 만 눌렀다
    nxt = _take_char(fd)
    if nxt == "O":                                                 # SS3: F1~F4, 화살표
        if not _inbuf:
            _fill(fd, 0.05)
        return _CSI_LETTER.get(_take_char(fd), None) if _inbuf else None
    if nxt != "[":
        return None                                                # Alt+글자 등은 무시
    seq = ""
    while True:
        if not _inbuf and not _fill(fd, 0.05):
            return None
        c = _take_char(fd)
        seq += c
        if "@" <= c <= "~" and not (c == "<" and len(seq) == 1):
            break
        if len(seq) > 32:
            return None
    final, body = seq[-1], seq[:-1]
    if body.startswith("<") and final in "Mm":                     # SGR 마우스
        try:
            b, x, y = (int(v) for v in body[1:].split(";"))
        except ValueError:
            return None
        x, y = x - 1, y - 1
        if final == "m":
            return None                                            # 버튼 떼기
        if b & 64:
            return ("MOUSE", "wheeldown" if b & 1 else "wheelup", x, y)
        if b & 3 == 0 and not b & 32:
            now = time.monotonic()
            t, lx, ly = _last_click
            if now - t < 0.4 and (lx, ly) == (x, y):
                _last_click = (0.0, -1, -1)
                return ("MOUSE", "dclick", x, y)
            _last_click = (now, x, y)
            return ("MOUSE", "click", x, y)
        return None
    if final == "~":
        return _CSI_TILDE.get(body.split(";")[0])
    return _CSI_LETTER.get(final)


def _posix_getkey(mouse=False):
    fd = _posix_fd()
    if fd is None:
        ch = sys.stdin.read(1)
        return _POSIX_PLAIN.get(ch, ch) if ch else "ESC"
    while True:
        if _pending:
            return _pending.pop(0)
        while not _inbuf:
            _fill(fd, None)
        ev = _parse_posix(fd)
        if ev is None or (isinstance(ev, tuple) and not mouse):
            continue
        return ev


def _posix_kbhit():
    if _pending:
        return True
    fd = _posix_fd()
    if fd is None:
        return False
    while _inbuf or _fill(fd, 0):
        ev = _parse_posix(fd)
        if isinstance(ev, str):
            _pending.append(ev)
            return True
    return False


# ---------------------------------------------------------------- OS 에 맞는 쪽으로

_WIN = os.name == "nt"


def input_mode_on():
    """마우스 입력 켜기, Ctrl+C 를 키로 받기 (Windows 에서는 빠른 편집도 끈다)."""
    (_win_input_on if _WIN else _posix_input_on)()


def input_mode_off():
    (_win_input_off if _WIN else _posix_input_off)()


def getkey(mouse=False):
    """키 이름("UP", "F1", "ENTER", 글자 ...). mouse=True 면 마우스는 ("MOUSE", 종류, x, y)."""
    return (_win_getkey if _WIN else _posix_getkey)(mouse)


def kbhit():
    """읽을 키가 있으면 True (마우스 등 다른 이벤트는 버린다)."""
    return (_win_kbhit if _WIN else _posix_kbhit)()


def cmdkey(k):
    """명령 해석용: 한글 자모 → 영문, 대문자 → 소문자."""
    if isinstance(k, str) and len(k) == 1:
        k = _HANGUL_KEYS.get(k, k)
        return k.lower()
    return k
