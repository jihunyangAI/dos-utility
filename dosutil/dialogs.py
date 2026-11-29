"""대화상자: 메시지, 확인, 한 줄 입력, 목록 선택, 진행 표시."""
from .term import (BLACK, BLUE, CYAN, LGRAY, RED, WHITE, YELLOW,
                   box, char_width, cmdkey, getkey, text_width, truncate)


def _center(scr, w, h):
    w = min(w, scr.w - 2)
    h = min(h, scr.h - 2)
    return (scr.w - w) // 2, (scr.h - h) // 2, w, h


def _lines(text):
    return text.split("\n") if isinstance(text, str) else list(text)


def message(scr, redraw, text, title="알림", error=False, keys=None):
    """메시지를 보여주고 키를 기다린다. keys 가 있으면 그 중 하나만 받는다."""
    lines = _lines(text)
    fg, bg = (WHITE, RED) if error else (BLACK, LGRAY)
    width = max([text_width(l) for l in lines] + [text_width(title) + 4, 24]) + 6
    while True:
        redraw()
        x, y, w, h = _center(scr, width, len(lines) + 4)
        box(scr, x, y, w, h, fg, bg, title=title)
        for i, l in enumerate(lines[: h - 4]):
            scr.put(x + 3, y + 2 + i, truncate(l, w - 6), fg, bg)
        scr.flush()
        k = cmdkey(getkey())
        if keys is None or k in keys:
            return k


def confirm(scr, redraw, text, title="확인", error=False):
    lines = _lines(text) + ["", "Y = 예      N = 아니오"]
    k = message(scr, redraw, lines, title, error, keys={"y", "n", "ENTER", "ESC"})
    return k in ("y", "ENTER")


def progress(scr, redraw, text, title="작업 중"):
    """키를 기다리지 않고 진행 상황만 그린다."""
    lines = _lines(text)
    redraw()
    width = max([text_width(l) for l in lines] + [36]) + 6
    x, y, w, h = _center(scr, width, len(lines) + 4)
    box(scr, x, y, w, h, BLACK, LGRAY, title=title)
    for i, l in enumerate(lines[: h - 4]):
        scr.put(x + 3, y + 2 + i, truncate(l, w - 6), BLACK, LGRAY)
    scr.flush()


def input_line(scr, redraw, title, prompt, default=""):
    """한 줄 입력. Enter 면 문자열, Esc 면 None."""
    text = list(default)
    pos = len(text)
    while True:
        redraw()
        x, y, w, h = _center(scr, max(60, text_width(prompt) + 8), 6)
        box(scr, x, y, w, h, BLACK, LGRAY, title=title)
        scr.put(x + 3, y + 2, truncate(prompt, w - 6), BLACK, LGRAY)
        fw = w - 6
        fx, fy = x + 3, y + 3
        # 커서가 보이도록 시작 위치 결정
        start = 0
        while text_width("".join(text[start:pos])) > fw - 1:
            start += 1
        scr.put(fx, fy, " " * fw, WHITE, BLUE)
        cx = fx
        for i in range(start, len(text) + 1):
            ch = text[i] if i < len(text) else " "
            cw = char_width(ch)
            if cx + cw > fx + fw:
                break
            if i == pos:
                scr.put(cx, fy, ch, BLACK, CYAN)
            else:
                scr.put(cx, fy, ch, WHITE, BLUE)
            cx += cw
        scr.flush()

        k = getkey()
        if k == "ENTER":
            return "".join(text)
        if k == "ESC":
            return None
        if k == "BS":
            if pos > 0:
                del text[pos - 1]
                pos -= 1
        elif k == "DEL":
            if pos < len(text):
                del text[pos]
        elif k == "LEFT":
            pos = max(0, pos - 1)
        elif k == "RIGHT":
            pos = min(len(text), pos + 1)
        elif k == "HOME":
            pos = 0
        elif k == "END":
            pos = len(text)
        elif len(k) == 1 and ord(k) >= 32:
            text.insert(pos, k)
            pos += 1


def select_list(scr, redraw, title, items, index=0):
    """목록에서 하나를 고른다. 첫 글자로 바로 고를 수 있다. 반환: 인덱스 또는 None."""
    if not items:
        return None
    index = max(0, min(index, len(items) - 1))
    while True:
        redraw()
        width = max([text_width(s) for s in items] + [text_width(title) + 4]) + 8
        x, y, w, h = _center(scr, width, len(items) + 4)
        box(scr, x, y, w, h, BLACK, LGRAY, title=title)
        rows = h - 4
        top = max(0, index - rows + 1)
        for i in range(rows):
            j = top + i
            if j >= len(items):
                break
            fg, bg = (WHITE, BLACK) if j == index else (BLACK, LGRAY)
            scr.put(x + 2, y + 2 + i, " " + truncate(items[j], w - 6).ljust(w - 6) + " ", fg, bg)
        scr.flush()
        k = getkey()
        if k == "ENTER":
            return index
        if k == "ESC":
            return None
        if k == "UP":
            index = max(0, index - 1)
        elif k == "DOWN":
            index = min(len(items) - 1, index + 1)
        elif k == "HOME":
            index = 0
        elif k == "END":
            index = len(items) - 1
        elif len(k) == 1:
            c = cmdkey(k)
            for j, s in enumerate(items):
                if s[:1].lower() == c:
                    return j


def show_help(scr, redraw, title, lines):
    """도움말 화면 (두 줄씩 짝지은 표). 아무 키나 누르면 닫힌다."""
    while True:
        redraw()
        width = max(text_width(l) for l in lines) + 6
        x, y, w, h = _center(scr, width, len(lines) + 4)
        box(scr, x, y, w, h, YELLOW, BLUE, title=title)
        for i, l in enumerate(lines[: h - 4]):
            scr.put(x + 3, y + 2 + i, truncate(l, w - 6), WHITE, BLUE)
        scr.flush()
        getkey()
        return
