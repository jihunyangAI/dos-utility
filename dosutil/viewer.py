"""파일 보기 (텍스트 / 16진수)."""
import os

from .term import BLACK, CYAN, LGRAY, getkey, clean, cmdkey, fit, keybar, text_width

LIMIT = 4 * 1024 * 1024


def _decode(data):
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", "replace")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    for enc in ("utf-8", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1")


def _hexdump(data):
    lines = []
    for off in range(0, len(data), 16):
        chunk = data[off:off + 16]
        hx = " ".join(f"{b:02X}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{off:08X}  {hx:<47}  {asc}")
    return lines or [""]


def load_lines(path):
    with open(path, "rb") as f:
        data = f.read(LIMIT + 1)
    truncated = len(data) > LIMIT
    data = data[:LIMIT]
    is_text_bom = data[:2] in (b"\xff\xfe", b"\xfe\xff")
    if b"\0" in data[:8192] and not is_text_bom:
        return _hexdump(data), "HEX", truncated
    text = _decode(data)
    return [clean(l.expandtabs(8)) for l in text.splitlines()] or [""], "TEXT", truncated


def view(scr, path):
    """파일을 보여준다. 오류가 있으면 문자열을 돌려준다."""
    try:
        lines, mode, truncated = load_lines(path)
    except OSError as e:
        return f"열 수 없습니다: {e.strerror or e}"
    name = os.path.basename(path)
    top = left = 0
    maxw = max(text_width(l) for l in lines)
    while True:
        scr.begin(LGRAY, BLACK)
        W, H = scr.w, scr.h
        rows = H - 2
        top = max(0, min(top, len(lines) - rows))
        left = max(0, min(left, max(0, maxw - W + 1)))
        info = f"{top + 1}-{min(top + rows, len(lines))} / {len(lines)}줄  {mode}"
        if truncated:
            info += " (앞 4MB만)"
        head = " " + name
        scr.put(0, 0, fit(head, W - text_width(info) - 1) + info + " ", BLACK, CYAN)
        for i in range(rows):
            j = top + i
            if j >= len(lines):
                break
            scr.put_clipped(0, 1 + i, lines[j], LGRAY, BLACK, left, W)
        keybar(scr, H - 1, [("↑↓", "줄"), ("PgUp", "쪽"), ("←→", "옆"), ("Home", "처음"),
                             ("End", "끝"), ("Esc", "닫기")])
        scr.flush()
        k = getkey()
        if k in ("ESC", "F3", "F10", "ENTER") or cmdkey(k) == "q":
            return None
        if k == "UP":
            top -= 1
        elif k == "DOWN":
            top += 1
        elif k == "PGUP":
            top -= rows
        elif k in ("PGDN", " "):
            top += rows
        elif k == "HOME":
            top, left = 0, 0
        elif k == "END":
            top = len(lines)
        elif k == "LEFT":
            left -= 8
        elif k == "RIGHT":
            left += 8
