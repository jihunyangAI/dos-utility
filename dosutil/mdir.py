"""M - Mdir 스타일 파일 관리자."""
import datetime
import os
import re
import subprocess

from . import VERSION, fs, ncd_ui, tree, viewer
from .dialogs import confirm, input_line, message, progress, select_list, show_help
from .term import (BLACK, BLUE, BROWN, CYAN, DGRAY, GREEN, LBLUE, LCYAN, LGRAY, LGREEN,
                   LMAGENTA, LRED, MAGENTA, RED, WHITE, YELLOW, clean, cmdkey, fit, getkey, keybar,
                   text_width, truncate, truncate_left)

KEYS = [("1", "Help"), ("2", "Drive"), ("3", "View"), ("4", "Edit"), ("5", "Copy"),
        ("6", "Move"), ("7", "MkDir"), ("8", "Delete"), ("9", "Tree"), ("10", "Quit")]

HELP = [
    "이동     ↑↓←→ PgUp PgDn Home End     Enter  들어가기 / 실행 / 열기",
    "         BkSp 상위 디렉터리   \\  루트    L, F2  드라이브 바꾸기",
    "",
    "선택     Space, Ins  선택/해제     +  파일 모두 선택   -  모두 해제",
    "         *  선택 뒤집기",
    "",
    "파일     C, F5  복사      M, F6  이동      R  이름 바꾸기",
    "         D, F8  삭제(휴지통)   K, F7  새 디렉터리",
    "         V, F3  보기      E, F4  편집 (EDITOR 환경변수, 없으면 메모장/nano)",
    "",
    "기타     T, F9  NCD 트리로 이동   /  찾기   N  다음 찾기",
    "         :  도스 명령 실행     S  정렬 바꾸기   H  숨김 파일 보이기",
    "         Q, Esc, F10  끝내기 (그 디렉터리로 이동)   X  제자리로 끝내기",
]

_WEEK = "월화수목금토일"


# 파일 종류별 색 (파란 바탕에서 잘 보이는 색들)
KIND_COLOR = {
    "exec": LMAGENTA,    # 실행 파일 (핑크)
    "script": GREEN,     # 배치·스크립트
    "archive": LGREEN,   # 압축·디스크 이미지
    "image": LRED,       # 그림
    "audio": MAGENTA,    # 음악
    "video": RED,        # 동영상
    "text": YELLOW,      # 텍스트
    "office": BROWN,     # 문서 (한글·워드·엑셀·PDF)
    "code": LCYAN,       # 소스 코드
    "data": CYAN,        # 웹·데이터
    "system": LBLUE,     # 시스템·설정·글꼴
}


def _color(e):
    if e.is_up or e.is_dir:
        return WHITE
    if e.hidden:
        return DGRAY
    kind = fs.kind_of(e.ext)
    if kind is None and e.is_exec:                 # macOS: 실행 권한이 있는 파일
        kind = "exec"
    return KIND_COLOR.get(kind, LGRAY)


class Mdir:
    def __init__(self, scr, path):
        self.scr = scr
        self.path = os.path.abspath(path)
        self.show_hidden = False
        self.sort_mode = 0
        self.entries = []
        self.cursor = 0
        self.first_col = 0
        self.rows = 17
        self.ncols = 3
        self.marked = set()
        self.msg = ""
        self.find_text = ""
        self.cd_on_exit = True
        self._free = None
        try:
            self.reload()
        except OSError:
            self.path = os.path.expanduser("~")
            self.reload()

    # ------------------------------------------------------------ 목록

    def reload(self, keep=None):
        ents = fs.sort_entries(fs.list_dir(self.path, self.show_hidden), self.sort_mode)
        if keep is None and self.entries and self.cursor < len(self.entries):
            keep = self.entries[self.cursor].name
        self.entries = ents
        names = {e.name for e in ents}
        self.marked &= names
        self.cursor = 0
        if keep is not None:
            for i, e in enumerate(ents):
                if e.name.lower() == keep.lower():
                    self.cursor = i
                    break
        self._free = fs.free_space(self.path)

    def chdir(self, new, focus=None):
        new = os.path.abspath(new)
        try:
            ents = fs.list_dir(new, self.show_hidden)
        except OSError as e:
            message(self.scr, self.draw, f"들어갈 수 없습니다: {e.strerror or e}", "오류", error=True)
            return False
        self.path = new
        self.entries = fs.sort_entries(ents, self.sort_mode)
        self.marked.clear()
        self.cursor = 0
        self.first_col = 0
        if focus:
            for i, e in enumerate(self.entries):
                if e.name.lower() == focus.lower():
                    self.cursor = i
                    break
        self._free = fs.free_space(self.path)
        return True

    def current(self):
        return self.entries[self.cursor] if self.entries else None

    def full(self, e):
        return os.path.join(self.path, e.name)

    def targets(self):
        if self.marked:
            return [e for e in self.entries if e.name in self.marked]
        e = self.current()
        return [] if e is None or e.is_up else [e]

    # ------------------------------------------------------------ 그리기

    def draw(self):
        s = self.scr
        s.begin(LGRAY, BLUE)
        W, H = s.w, s.h
        F = LCYAN                       # 테두리 색
        inner = W - 2
        # 창이 넓으면 칸 수를 늘린다 (80칸이면 원래대로 3칸)
        self.ncols = ncols = max(3, min(6, inner // 38))
        content = inner - (ncols - 1)
        cw = content // ncols
        cols = [cw] * (ncols - 1) + [content - cw * (ncols - 1)]
        splits = []
        x = 0
        for w in cols[:-1]:
            x += w + 1
            splits.append(x)
        self.rows = rows = max(1, H - 8)

        # 맨 위: 경로
        top = "╔" + "═" * inner + "╗"
        s.put(0, 0, top, F, BLUE)
        p = " " + truncate_left(self.path, W - 8) + " "
        s.put(2, 0, p, YELLOW, BLUE)

        # 머리줄
        s.put(0, 1, "║", F, BLUE)
        s.put(W - 1, 1, "║", F, BLUE)
        s.put(2, 1, f"M {VERSION}", WHITE, BLUE)
        now = datetime.datetime.now()
        clock = f"{now:%Y-%m-%d}({_WEEK[now.weekday()]}) {now:%H:%M}"
        s.put(W - 2 - text_width(clock), 1, clock, LGRAY, BLUE)
        drv = tree.drive_root(self.path)
        drv = drv[:-1] if drv.endswith(("\\", "/")) and len(drv) > 1 else drv
        free = f"[{drv}]  여유 {self._free:,} 바이트" if self._free is not None else f"[{drv}]"
        s.put((W - text_width(free)) // 2, 1, free, LCYAN, BLUE)

        sep = list("╠" + "═" * inner + "╣")
        for x in splits:
            sep[x] = "╤"
        s.put(0, 2, "".join(sep), F, BLUE)

        # 파일 목록 (열 우선)
        col = self.cursor // rows
        if col < self.first_col:
            self.first_col = col
        elif col >= self.first_col + ncols:
            self.first_col = col - ncols + 1
        for r in range(rows):
            y = 3 + r
            s.put(0, y, "║", F, BLUE)
            s.put(W - 1, y, "║", F, BLUE)
            for x in splits:
                s.put(x, y, "│", F, BLUE)
        x = 1
        for c in range(ncols):
            width = cols[c]
            for r in range(rows):
                i = (self.first_col + c) * rows + r
                if i >= len(self.entries):
                    break
                self._draw_entry(x, 3 + r, width, self.entries[i], i == self.cursor)
            x += width + 1

        # 아래쪽 정보
        y = H - 5
        sep = list("╟" + "─" * inner + "╢")
        for x in splits:
            sep[x] = "┴"
        s.put(0, y, "".join(sep), F, BLUE)
        for yy in (H - 4, H - 3):
            s.put(0, yy, "║", F, BLUE)
            s.put(W - 1, yy, "║", F, BLUE)
        s.put(0, H - 2, "╚" + "═" * inner + "╝", F, BLUE)

        e = self.current()
        if e is not None:
            if e.is_up:
                info_r = "상위 디렉터리"
            else:
                size = "<DIR>" if e.is_dir else f"{e.size:,} 바이트"
                t = datetime.datetime.fromtimestamp(e.mtime) if e.mtime else None
                ts = f"{t:%Y-%m-%d %H:%M}" if t else ""
                info_r = f"{size}  {ts}  {e.attr_str()}"
            left_w = inner - 2 - text_width(info_r) - 2
            s.put(2, H - 4, fit(clean(e.name), left_w), WHITE, BLUE)
            s.put(W - 2 - text_width(info_r), H - 4, info_r, LGRAY, BLUE)

        if self.msg:
            s.put(2, H - 3, truncate(self.msg, inner - 2), YELLOW, BLUE)
        else:
            files = [e for e in self.entries if not e.is_dir]
            nd = sum(1 for e in self.entries if e.is_dir and not e.is_up)
            total = sum(e.size for e in files)
            st = f"파일 {len(files)}개 {total:,} 바이트  디렉터리 {nd}개"
            if self.marked:
                m = [e for e in self.entries if e.name in self.marked]
                st += f"  │ 선택 {len(m)}개 {sum(e.size for e in m):,} 바이트"
            right = f"정렬:{fs.SORT_NAMES[self.sort_mode]}" + (" 숨김O" if self.show_hidden else "")
            s.put(2, H - 3, truncate(st, inner - 4 - text_width(right)), LGRAY, BLUE)
            s.put(W - 2 - text_width(right), H - 3, right, LCYAN, BLUE)

        keybar(s, H - 1, KEYS)

    def _draw_entry(self, x, y, width, e, is_cur, cur_bg=YELLOW):
        marked = e.name in self.marked
        nw = max(1, width - 11)
        if e.is_up:
            size = "<UP-DIR>"
        elif e.is_dir:
            size = "<SUB-DIR>"
        else:
            size = fs.short_size(e.size)
        mark = "*" if marked else " "
        text = mark + fit(clean(e.name), nw) + " " + fit(size, 9, right=True)
        text = fit(text, width)
        if is_cur:
            mark_fg = RED if cur_bg == YELLOW else YELLOW   # 노란 막대 위에서는 선택 표시를 빨갛게
            fg, bg = (mark_fg if marked else BLACK), cur_bg
        else:
            fg, bg = (YELLOW if marked else _color(e)), BLUE
        self.scr.put(x, y, text, fg, bg)

    # ------------------------------------------------------------ 실행

    def run_shell(self, cmdline, title=None):
        self.scr.suspend()
        print(f"{self.path}>{title or cmdline}")
        try:
            subprocess.call(cmdline, shell=True, cwd=self.path)
        except (OSError, KeyboardInterrupt) as e:
            print(e)
        print("\n[아무 키나 누르면 M으로 돌아갑니다]")
        getkey()
        self.scr.resume()
        try:
            self.reload()
        except OSError:
            pass

    def open_entry(self, e):
        if e.is_up:
            self.go_parent()
        elif e.is_dir:
            self.chdir(self.full(e))
        elif e.is_exec:
            self.run_shell(f'"{self.full(e)}"', e.name)
        else:
            try:
                fs.open_file(self.full(e))
                self.msg = f"열기: {e.name}"
            except OSError as ex:
                message(self.scr, self.draw, f"열 수 없습니다: {ex.strerror or ex}", "오류", error=True)

    def go_parent(self):
        if not fs.is_root(self.path):
            self.chdir(os.path.dirname(self.path), focus=os.path.basename(self.path))

    def command_line(self):
        cmd = input_line(self.scr, self.draw, "도스 명령", f"{truncate_left(self.path, 50)}>")
        if not cmd or not cmd.strip():
            return
        c = cmd.strip()
        low = c.lower()
        if re.fullmatch(r"[a-z]:", low):
            self.chdir(c.upper() + "\\")
        elif low == "cd":
            self.msg = self.path
        elif re.match(r"cd(\s|\\|\.|/d)", low):
            arg = c[2:].strip()
            if arg.lower().startswith("/d"):
                arg = arg[2:].strip()
            arg = arg.strip('"')
            target = os.path.join(self.path, arg)
            if os.path.isdir(target):
                self.chdir(target)
            else:
                message(self.scr, self.draw, f"디렉터리가 없습니다: {arg}", "오류", error=True)
        else:
            self.run_shell(c)

    def edit(self, e):
        if e is None or e.is_dir:
            return
        editor = fs.default_editor()
        self.run_shell(f'{editor} "{self.full(e)}"', f"{editor} {e.name}")

    # ------------------------------------------------------------ 파일 작업

    def _what(self, items):
        return items[0].name if len(items) == 1 else f"{len(items)}개 항목"

    def copy_move(self, move=False):
        items = self.targets()
        if not items:
            return
        title = "이동" if move else "복사"
        default = self.path if self.path.endswith(os.sep) else self.path + os.sep
        dst_in = input_line(self.scr, self.draw, title,
                            f"{truncate(self._what(items), 30)} 을(를) 어디로 {title}할까요?", default)
        if not dst_in or not dst_in.strip():
            return
        dst = os.path.abspath(os.path.join(self.path, os.path.expandvars(dst_in.strip().strip('"'))))
        if os.path.isdir(dst):
            pairs = [(self.full(e), os.path.join(dst, e.name)) for e in items]
        elif len(items) == 1 and os.path.isdir(os.path.dirname(dst)):
            pairs = [(self.full(items[0]), dst)]
        else:
            message(self.scr, self.draw, f"대상 디렉터리가 없습니다:\n{truncate_left(dst, 50)}", "오류", error=True)
            return

        overwrite_all = False
        done, errors = 0, []
        for src, d in pairs:
            name = os.path.basename(src)
            if fs.same_path(src, d):
                errors.append(f"{name}: 원본과 대상이 같습니다")
                continue
            if os.path.isdir(src) and fs.is_inside(d, src):
                errors.append(f"{name}: 자기 자신의 안으로는 {title}할 수 없습니다")
                continue
            if os.path.lexists(d):
                if os.path.isdir(src) != os.path.isdir(d):
                    errors.append(f"{name}: 같은 이름의 다른 종류 항목이 있습니다")
                    continue
                if not overwrite_all:
                    k = message(self.scr, self.draw,
                                [f"{truncate(os.path.basename(d), 40)} 이(가) 이미 있습니다. 덮어쓸까요?", "",
                                 "Y = 예   N = 아니오   A = 모두 예   Esc = 중단"],
                                "덮어쓰기", keys={"y", "n", "a", "ESC"})
                    if k == "ESC":
                        break
                    if k == "n":
                        continue
                    if k == "a":
                        overwrite_all = True
            progress(self.scr, self.draw, [f"{title} 중: {truncate(name, 40)}",
                                           f"→ {truncate_left(os.path.dirname(d), 40)}"], title)
            try:
                was_dir = os.path.isdir(src)
                (fs.move_entry if move else fs.copy_entry)(src, d)
                done += 1
                if was_dir:
                    if move:
                        tree.notify_removed(src)
                    tree.notify_added(d)
            except (OSError, ValueError) as ex:
                errors.append(f"{name}: {getattr(ex, 'strerror', None) or ex}")

        self.marked.clear()
        try:
            self.reload()
        except OSError:
            pass
        self.msg = f"{done}개 {title}했습니다"
        if errors:
            more = [f"... 외 {len(errors) - 10}개"] if len(errors) > 10 else []
            message(self.scr, self.draw, [truncate(e, 66) for e in errors[:10]] + more, f"{title} 오류", error=True)

    def delete(self):
        items = self.targets()
        if not items:
            return
        if not confirm(self.scr, self.draw, f"{truncate(self._what(items), 40)} 을(를) 휴지통으로 보낼까요?", "삭제"):
            return
        paths = [self.full(e) for e in items]
        dirs = [p for p in paths if os.path.isdir(p)]
        progress(self.scr, self.draw, f"삭제 중: {truncate(self._what(items), 40)}", "삭제")
        ok = fs.recycle(paths)
        left = [p for p in paths if os.path.lexists(p)]
        errors = []
        if not ok and left:
            if confirm(self.scr, self.draw, ["휴지통으로 보내지 못했습니다.",
                                             f"{len(left)}개 항목을 완전히 지울까요? (되돌릴 수 없습니다)"],
                       "삭제", error=True):
                for p in left:
                    try:
                        fs.remove_permanent(p)
                    except OSError as ex:
                        errors.append(f"{os.path.basename(p)}: {ex.strerror or ex}")
        for d in dirs:
            if not os.path.lexists(d):
                tree.notify_removed(d)
        gone = sum(1 for p in paths if not os.path.lexists(p))
        self.marked.clear()
        self.reload()
        self.msg = f"{gone}개 삭제했습니다"
        if errors:
            message(self.scr, self.draw, [truncate(e, 66) for e in errors[:10]], "삭제 오류", error=True)

    def rename(self):
        e = self.current()
        if e is None or e.is_up:
            return
        new = input_line(self.scr, self.draw, "이름 바꾸기", "새 이름:", e.name)
        if not new or not new.strip() or new.strip() == e.name:
            return
        new = new.strip()
        src, dst = self.full(e), os.path.join(self.path, new)
        try:
            os.rename(src, dst)
        except OSError as ex:
            message(self.scr, self.draw, f"바꿀 수 없습니다: {ex.strerror or ex}", "오류", error=True)
            return
        if e.is_dir:
            tree.notify_removed(src)
            tree.notify_added(dst)
        self.marked.discard(e.name)
        self.reload(keep=new)

    def mkdir(self):
        name = input_line(self.scr, self.draw, "새 디렉터리", "만들 디렉터리 이름:")
        if not name or not name.strip():
            return
        name = name.strip()
        path = os.path.join(self.path, name)
        try:
            os.makedirs(path)
        except OSError as ex:
            message(self.scr, self.draw, f"만들 수 없습니다: {ex.strerror or ex}", "오류", error=True)
            return
        first = name.replace("/", "\\").split("\\")[0]
        tree.notify_added(os.path.join(self.path, first))
        self.reload(keep=first)

    def change_drive(self):
        ds = fs.drives()
        items = [f"{name}  {kind}" + (f"  [{label}]" if label else "") for _, name, kind, label in ds]
        cur = tree.drive_root(self.path).lower()
        idx = next((i for i, d in enumerate(ds) if d[0].lower() == cur), 0)
        i = select_list(self.scr, self.draw, "드라이브", items, idx)
        if i is not None:
            self.chdir(ds[i][0])

    def find(self, again=False):
        if not again or not self.find_text:
            t = input_line(self.scr, self.draw, "찾기", "이름에 들어 있는 글자:", self.find_text)
            if not t:
                return
            self.find_text = t
            start = self.cursor
        else:
            start = self.cursor + 1
        q = self.find_text.lower()
        n = len(self.entries)
        for k in range(n):
            i = (start + k) % n
            if q in self.entries[i].name.lower():
                self.cursor = i
                return
        self.msg = f"'{self.find_text}'을(를) 찾지 못했습니다"

    def tree_jump(self):
        path = ncd_ui.choose(self.scr, self.path)
        if path:
            self.chdir(path)

    # ------------------------------------------------------------ 키 처리

    def handle(self, k):
        n = len(self.entries)
        rows = self.rows
        e = self.current()
        if k in ("q", "ESC", "F10"):
            return False
        if k == "x":
            self.cd_on_exit = False
            return False
        if k == "UP":
            self.cursor = max(0, self.cursor - 1)
        elif k == "DOWN":
            self.cursor = min(n - 1, self.cursor + 1)
        elif k == "LEFT":
            self.cursor = max(0, self.cursor - rows)
        elif k == "RIGHT":
            self.cursor = min(n - 1, self.cursor + rows)
        elif k == "PGUP":
            self.cursor = max(0, self.cursor - rows * self.ncols)
        elif k == "PGDN":
            self.cursor = min(n - 1, self.cursor + rows * self.ncols)
        elif k == "HOME":
            self.cursor = 0
        elif k == "END":
            self.cursor = n - 1
        elif k == "ENTER":
            if e:
                self.open_entry(e)
        elif k == "BS":
            self.go_parent()
        elif k == "\\":
            self.chdir(tree.drive_root(self.path))
        elif k in (" ", "INS"):
            if e and not e.is_up:
                self.marked ^= {e.name}
            self.cursor = min(n - 1, self.cursor + 1)
        elif k == "+":
            self.marked = {x.name for x in self.entries if not x.is_dir}
        elif k == "-":
            self.marked.clear()
        elif k == "*":
            self.marked = {x.name for x in self.entries if not x.is_dir} ^ self.marked
        elif k in ("F1", "?"):
            show_help(self.scr, self.draw, "M 도움말", HELP)
        elif k in ("F2", "l"):
            self.change_drive()
        elif k in ("F3", "v"):
            if e and not e.is_dir:
                err = viewer.view(self.scr, self.full(e))
                if err:
                    message(self.scr, self.draw, err, "오류", error=True)
        elif k in ("F4", "e"):
            self.edit(e)
        elif k in ("F5", "c"):
            self.copy_move(move=False)
        elif k in ("F6", "m"):
            self.copy_move(move=True)
        elif k == "r":
            self.rename()
        elif k in ("F7", "k"):
            self.mkdir()
        elif k in ("F8", "DEL", "d"):
            self.delete()
        elif k in ("F9", "t"):
            self.tree_jump()
        elif k == "/":
            self.find()
        elif k == "n":
            self.find(again=True)
        elif k == ":":
            self.command_line()
        elif k == "s":
            self.sort_mode = (self.sort_mode + 1) % len(fs.SORT_NAMES)
            self.reload()
            self.msg = f"정렬: {fs.SORT_NAMES[self.sort_mode]}"
        elif k == "h":
            self.show_hidden = not self.show_hidden
            self.reload()
            self.msg = "숨김/시스템 파일을 보입니다" if self.show_hidden else "숨김/시스템 파일을 감춥니다"
        self.cursor = max(0, min(self.cursor, len(self.entries) - 1))
        return True

    def run(self):
        """끝낼 때의 디렉터리 (제자리 종료면 None)."""
        while True:
            self.draw()
            self.scr.flush()
            k = cmdkey(getkey())
            self.msg = ""
            if not self.handle(k):
                break
        return self.path if self.cd_on_exit else None
