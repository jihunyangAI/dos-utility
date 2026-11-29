"""YANG - 왼쪽(70%)은 NCD 트리, 오른쪽(30%)은 그 디렉터리의 파일 목록(M 스타일)."""
import datetime
import os

from . import fs, ncd_ui, tree
from .dialogs import message, show_help
from .mdir import Mdir
from .term import (BLACK, BLUE, box, LCYAN, LGRAY, WHITE, YELLOW, clean, cmdkey, fit, getkey,
                   keybar, text_width, truncate, truncate_left)

TREE_KEYS = [("Tab", "파일"), ("Ent", "펼침"), ("Esc", "이동"), ("F10", "취소"),
             ("F2", "재검색"), ("F6", "이름"), ("F7", "새폴더"), ("F8", "삭제")]
FILE_KEYS = [("Tab", "트리"), ("F3", "보기"), ("F4", "편집"), ("F5", "복사"),
             ("F6", "이동"), ("F7", "새폴더"), ("F8", "삭제"), ("Esc", "이동")]

# 커서 막대: 초점이 있는 창은 노란 반전, 없는 창은 회색
FOCUS_BG, IDLE_BG = YELLOW, LGRAY
FOCUS_FRAME, IDLE_FRAME = YELLOW, LGRAY     # 창 테두리 색

# 파일 창에서 이 키를 누른 뒤에는 디렉터리 구조가 바뀌었을 수 있다
_STRUCT_KEYS = {"F5", "c", "F6", "m", "r", "F7", "k", "F8", "DEL", "d", ":"}

HELP = [
    "공통     Tab  트리 ↔ 파일 창 바꾸기       F1  도움말",
    "         Esc  끝내기 (셸이 그 디렉터리로 이동)   F10  제자리로 끝내기",
    "",
    "트리 창  ↑↓  같은 깊이에서 이동   ← 부모   → 첫째 자식",
    "         Space, Enter  펼치기·접기   글자 입력 = 빠른 찾기 (Tab 다음 후보)",
    "         F2 다시 검색  F6 이름 바꾸기  F7 새 디렉터리  F8 빈 디렉터리 삭제",
    "",
    "파일 창  ↑↓ PgUp PgDn Home End  이동    Enter  들어가기 / 실행 / 열기",
    "         BkSp 상위   \\ 루트   L, F2 드라이브   Space, Ins 선택  + - *",
    "         C, F5 복사   M, F6 이동   R 이름   D, F8 삭제   K, F7 새 디렉터리",
    "         V, F3 보기   E, F4 편집   / 찾기  N 다음   :  도스 명령",
    "         S 정렬   H 숨김 파일   Q 끝내기 (이동)   X 제자리로 끝내기",
    "",
    "마우스   클릭 = 고르기 (그 창으로 초점)   휠 = 위/아래",
    "         트리 더블클릭 = 그 디렉터리의 파일 창으로   파일 더블클릭 = 열기",
]


class FilePane(Mdir):
    """오른쪽 파일 창. Mdir 의 파일 작업을 그대로 쓰고, 그리기와 디렉터리 이동은 Yang 에 맡긴다."""

    def __init__(self, owner, scr, path):
        self.owner = owner
        self.top = 0
        self.error = ""
        super().__init__(scr, path)
        self.ncols = 1

    # Mdir 의 대화상자들이 배경을 다시 그릴 때 부르는 함수
    def draw(self):
        self.owner.draw()

    def show(self, path):
        """트리 커서를 따라 조용히 목록을 바꾼다 (오류는 창 안에 표시)."""
        if fs.same_path(path, self.path) and not self.error:
            return
        self.path = path
        self.marked.clear()
        self.cursor = self.top = 0
        try:
            self.entries = fs.sort_entries(fs.list_dir(path, self.show_hidden), self.sort_mode)
            self.error = ""
        except OSError as e:
            self.entries = []
            self.error = f"읽을 수 없습니다: {e.strerror or e}"
        self._free = fs.free_space(path)

    def reload(self, keep=None):
        super().reload(keep)
        self.error = ""

    def chdir(self, new, focus=None):
        ok = super().chdir(new, focus)
        if ok:
            self.top = 0
            self.error = ""
            self.owner.follow(self.path)
        return ok

    def tree_jump(self):
        self.owner.focus = "tree"

    def draw_pane(self, x, y, w, h, focused):
        self.rows = h
        if self.cursor < self.top:
            self.top = self.cursor
        elif self.cursor >= self.top + h:
            self.top = self.cursor - h + 1
        self.top = max(0, min(self.top, max(0, len(self.entries) - h)))
        if self.error:
            self.scr.put(x + 1, y, truncate(self.error, w - 2), YELLOW, BLUE)
            return
        for r in range(h):
            i = self.top + r
            if i >= len(self.entries):
                break
            self._draw_entry(x, y + r, w, self.entries[i], i == self.cursor,
                             FOCUS_BG if focused else IDLE_BG)

    def entry_at(self, row):
        i = self.top + row
        return i if 0 <= row < self.rows and i < len(self.entries) else None


class Yang:
    def __init__(self, scr, start):
        self.scr = scr
        self.focus = "tree"
        self.split = 0
        self.body = (3, 1)              # (첫 줄, 줄 수)
        self.tv = None
        self.fp = None
        self.start = os.path.abspath(start)

    # ------------------------------------------------------------ 트리 ↔ 파일 맞추기

    def _open_tree(self, path):
        """path 가 있는 드라이브의 트리를 연다. 중단하면 False."""
        root = ncd_ui.load_tree(self.scr, tree.drive_root(path))
        if root is None:
            return False
        node = self._ensure(root, path)
        self.tv = ncd_ui.TreeView(self.scr, root, tree.full_path(node))
        return True

    def _ensure(self, root, path):
        """트리에 없는 디렉터리(캐시 뒤에 만들어진 것)면 넣고 그 노드를 돌려준다."""
        node, ok = tree.find_node(root, path)
        if ok:
            return node
        rel = os.path.relpath(path, tree.full_path(node))
        first = rel.split(os.sep)[0]
        if first and first != ".." and os.path.isdir(os.path.join(tree.full_path(node), first)):
            tree.notify_added(os.path.join(tree.full_path(node), first))
            node, ok = tree.find_node(root, path)
        return node

    def follow(self, path):
        """파일 창이 다른 디렉터리로 갔을 때 트리 커서를 따라 옮긴다."""
        if tree.drive_root(path).lower() != self.tv.root.name.lower():
            if not self._open_tree(path):
                return
        else:
            n_before = len(self.tv.all)
            node = self._ensure(self.tv.root, path)
            if tree.count_nodes(self.tv.root) != n_before:
                self.tv._index()
            self.tv.search = ""
            self.tv._relayout(node)
        if not fs.same_path(tree.full_path(self.tv.cur), path):
            self.tv.msg = "트리에 없는 디렉터리입니다. F2 로 다시 검색하세요"

    def sync(self):
        """트리 커서의 디렉터리를 파일 창에 보인다."""
        self.fp.show(tree.full_path(self.tv.cur))

    # ------------------------------------------------------------ 그리기

    def draw(self):
        s = self.scr
        s.begin(LGRAY, BLUE)
        W, H = s.w, s.h
        inner = W - 2
        lw = round(W * 0.7)
        self.split = sx = lw                         # 오른쪽 창 테두리의 x
        rows = max(1, H - 6)
        self.body = (2, rows)
        tree_focus = self.focus == "tree"

        # 맨 위 줄: 이름, 경로, 시계
        now = datetime.datetime.now()
        clock = f"{now:%Y-%m-%d %H:%M}"
        s.put(1, 0, "YANG", WHITE, BLUE)
        s.put(7, 0, truncate_left(self.fp.path, W - 10 - text_width(clock)), YELLOW, BLUE)
        s.put(W - 1 - text_width(clock), 0, clock, LGRAY, BLUE)

        # 두 창의 테두리: 초점이 있는 창은 노란 겹선, 다른 창은 회색 홑선
        for x, w, title, focused in ((0, sx, "트리", tree_focus), (sx, W - sx, "파일", not tree_focus)):
            box(s, x, 1, w, rows + 2, FOCUS_FRAME if focused else IDLE_FRAME, BLUE,
                double=focused, fill=False)
            t = f" {title} "
            if focused:
                s.put(x + 2, 1, t, BLACK, FOCUS_BG)
            else:
                s.put(x + 2, 1, t, IDLE_FRAME, BLUE)

        # 왼쪽: 트리
        self.tv.area = (2, 2, max(1, sx - 3), rows)
        self.tv.cur_bg = FOCUS_BG if tree_focus else IDLE_BG
        self.tv.draw_body(16 if lw < 100 else 24)
        # 오른쪽: 파일
        self.fp.draw_pane(sx + 1, 2, max(1, W - sx - 2), rows, not tree_focus)

        y = 2 + rows                                 # 테두리 아래 줄 (정보는 y+1, 상태는 y+2)
        # 정보 줄: 파일 창 커서 항목 / 디렉터리 요약
        fp = self.fp
        e = fp.current()
        files = [x for x in fp.entries if not x.is_dir]
        summary = f"파일 {len(files)}개 {sum(x.size for x in files):,} 바이트"
        if not tree_focus and e is not None:
            if e.is_up:
                right = "상위 디렉터리"
            else:
                size = "<DIR>" if e.is_dir else f"{e.size:,} 바이트"
                t = datetime.datetime.fromtimestamp(e.mtime) if e.mtime else None
                right = f"{size}  {t:%Y-%m-%d %H:%M}  {e.attr_str()}" if t else size
            s.put(1, y + 1, fit(clean(e.name), max(1, inner - 4 - text_width(right))), WHITE, BLUE)
            s.put(W - 1 - text_width(right), y + 1, right, LGRAY, BLUE)
        else:
            s.put(1, y + 1, truncate(f"디렉터리 {len(self.tv.all) - 1:,}개", inner - 4 - text_width(summary)), LGRAY, BLUE)
            s.put(W - 1 - text_width(summary), y + 1, summary, LCYAN, BLUE)

        # 상태 줄
        text, color = self.tv.status_text()
        if fp.msg:
            text, color = fp.msg, YELLOW
        if text is None:
            if tree_focus:
                text = "Space/Enter 펼치기·접기 · 글자 입력 = 빠른 찾기 · Tab 파일 창 · Esc 이동 · F10 취소 · F1 도움말"
            else:
                st = summary
                if fp.marked:
                    m = [x for x in fp.entries if x.name in fp.marked]
                    st += f" │ 선택 {len(m)}개 {sum(x.size for x in m):,} 바이트"
                text = st + f" │ 정렬:{fs.SORT_NAMES[fp.sort_mode]}" + (" 숨김O" if fp.show_hidden else "")
        s.put(1, y + 2, truncate(text, inner), color, BLUE)

        keybar(s, H - 1, TREE_KEYS if tree_focus else FILE_KEYS)

    # ------------------------------------------------------------ 입력

    def _mouse(self, kind, mx, my):
        """마우스. 끝낼 때는 (True, 경로)."""
        x, y = mx - self.scr.offx, my - self.scr.offy
        y0, rows = self.body
        if x > self.split:                           # 파일 창
            fp = self.fp
            if kind in ("wheelup", "wheeldown"):
                step = -3 if kind == "wheelup" else 3
                fp.cursor = max(0, min(len(fp.entries) - 1, fp.cursor + step))
                return False, None
            self.focus = "files"
            i = fp.entry_at(y - y0)
            if i is None:
                return False, None
            fp.cursor = i
            if kind == "dclick":
                fp.open_entry(fp.entries[i])
            return False, None
        # 트리 창
        if kind in ("click", "dclick"):
            self.focus = "tree"
        path = self.tv._mouse(kind, mx, my)
        self.sync()
        if path:                                     # 더블클릭: 그 디렉터리의 파일 창으로
            self.focus = "files"
        return False, None

    def _tree_key(self, k):
        self.fp.msg = ""
        if k == "TAB" and not self.tv.search:
            self.focus = "files"
            return False, None
        if k == "F1":
            show_help(self.scr, self.draw, "YANG 도움말", HELP)
            return False, None
        done, path = self.tv.handle(k)
        if done:
            return True, path
        self.sync()
        return False, None

    def _file_key(self, k):
        k = cmdkey(k)
        fp = self.fp
        if k == "TAB":
            self.focus = "tree"
            return False, None
        if k == "F10":
            return True, None
        if k in ("F1", "?"):
            show_help(self.scr, self.draw, "YANG 도움말", HELP)
            return False, None
        fp.msg = ""
        self.tv.msg = ""
        if not fp.handle(k):                         # q, Esc → 이동, x → 제자리
            return True, (fp.path if fp.cd_on_exit else None)
        if k in _STRUCT_KEYS:                        # 디렉터리가 생기거나 없어졌을 수 있다
            self.tv._index()
            self.tv._relayout()
        return False, None

    def run(self):
        """끝낼 때 셸이 갈 경로 (제자리 종료면 None)."""
        if not self._open_tree(self.start):
            return None
        self.fp = FilePane(self, self.scr, tree.full_path(self.tv.cur))
        if not fs.same_path(self.fp.path, self.start):
            self.tv.msg = "트리에 없는 디렉터리입니다. F2 로 다시 검색하세요"
        while True:
            self.draw()
            self.scr.flush()
            k = getkey(mouse=True)
            if isinstance(k, tuple):
                done, path = self._mouse(k[1], k[2], k[3])
            elif self.focus == "tree":
                done, path = self._tree_key(k)
            else:
                done, path = self._file_key(k)
            if done:
                return path


def run(scr, start):
    try:
        return Yang(scr, start).run()
    except OSError as e:
        message(scr, lambda: scr.begin(LGRAY, BLUE), f"오류: {e}", "YANG", error=True)
        return None
