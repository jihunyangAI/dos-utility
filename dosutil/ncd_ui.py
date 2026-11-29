"""NCD 트리 화면."""
import os
import time

from . import tree
from .dialogs import confirm, input_line, message, progress
from .term import (BLACK, BLUE, LCYAN, LGRAY, WHITE, YELLOW,
                   box, getkey, kbhit, keybar, text_width, truncate, truncate_left)

KEYS = [("Ent", "펼침"), ("Esc", "이동"), ("F10", "취소"), ("Tab", "다음"),
        ("F2", "재검색"), ("F6", "이름"), ("F7", "새폴더"), ("F8", "삭제")]


def make_progress(scr):
    """스캔 진행 표시 콜백. Esc 를 누르면 ScanCancelled."""
    last = [0.0]

    def cb(count, path):
        now = time.monotonic()
        if now - last[0] < 0.08:
            return
        last[0] = now
        while kbhit():
            if getkey() == "ESC":
                raise tree.ScanCancelled()

        def bg():
            scr.begin(LGRAY, BLUE)
        progress(scr, bg, [f"디렉터리 {count:,}개 읽음", truncate_left(path, 50), "",
                           "(Esc = 중단)"], title="디렉터리 트리 검색 중")
    return cb


def load_tree(scr, root_path, force=False):
    """트리를 얻는다 (필요하면 화면에 진행 표시). 중단하면 None."""
    try:
        return tree.get_tree(root_path, make_progress(scr), force=force)
    except tree.ScanCancelled:
        return None


class TreeView:
    """접었다 펼 수 있는 NCD 트리.

    처음에는 루트와 시작 디렉터리까지의 경로만 펼쳐 둔다.
    Space/Enter 로만 서브트리를 펼치고 접는다. 클릭은 고르기만 한다.
    Esc(또는 더블클릭)로 나가면서 커서 위치로 이동하고, F10 은 이동 없이 끝낸다.
    """

    def __init__(self, scr, root, start):
        self.scr = scr
        self.root = root
        self.cur, _ = tree.find_node(root, start)
        self.opened = {root, *tree.ancestors(self.cur)}
        self.layout = tree.Layout(root, None, self.opened)
        self._index()
        self.top = 0
        self.xoff = 0
        self.search = ""
        self.msg = ""
        self.hits = []          # 마우스용: (y, x 시작, x 끝, 노드) — 화면 좌표
        self.area = None        # 트리를 그릴 영역 (x0, y0, 폭, 높이). None 이면 전체 화면
        self.cur_bg = YELLOW    # 커서 막대 색 (yang 에서는 초점에 따라 바꾼다)

    # ------------------------------------------------------------ 상태

    def _index(self):
        """빠른 찾기용 전체 노드 목록 (접힌 것 포함)."""
        self.all = list(tree.preorder(self.root))
        self.pos = {n: i for i, n in enumerate(self.all)}

    def _relayout(self, focus=None):
        if focus is not None:
            self.cur = focus
        self.opened.update(tree.ancestors(self.cur))      # 커서는 항상 보이게
        self.layout = tree.Layout(self.root, self.layout.maxw, self.opened)

    def _move_to(self, node):
        if node is not None:
            self.cur = node

    def toggle(self, node):
        """서브트리 펼치기 ↔ 접기."""
        if not node.children:
            return
        if node in self.opened:
            self.opened.discard(node)
            if node in tree.ancestors(self.cur):          # 커서가 접힌 곳 안에 있었다면
                self.cur = node
        else:
            self.opened.add(node)
        self._relayout()

    def _find(self, prefix, include_start=True):
        """빠른 찾기: 접힌 곳까지 찾고, 찾으면 보이도록 펼친다."""
        n = tree.search_nodes(self.all, prefix, self.pos.get(self.cur, 0), include_start)
        if n is not None:
            self._relayout(n)
        return n

    # ------------------------------------------------------------ 그리기

    def _geom(self):
        if self.area is not None:
            return self.area
        s = self.scr
        return 2, 3, s.w - 4, s.h - 7      # x0, y0, 폭, 높이

    def _seg(self, vx, y, text, fg, bg=BLUE):
        x0, _, aw, _ = self._geom()
        sx = x0 + vx - self.xoff
        skip = 0
        if sx < x0:
            skip = x0 - sx
            sx = x0
        width = x0 + aw - sx
        if width > 0:
            self.scr.put_clipped(sx, y, text, fg, bg, skip, width)

    def _hit(self, vx, y, width, node):
        x0, _, aw, _ = self._geom()
        a = max(x0, x0 + vx - self.xoff)
        b = min(x0 + aw, x0 + vx - self.xoff + width)
        if a < b:
            self.hits.append((y, a, b, node))

    def _scroll(self):
        x0, y0, aw, th = self._geom()
        L, c = self.layout, self.cur
        if c.row < self.top:
            self.top = c.row
        elif c.row >= self.top + th:
            self.top = c.row - th + 1
        self.top = max(0, min(self.top, max(0, L.rows - th)))
        d = c.depth
        right = L.x[d] + L.w[d] + 2
        if L.x[d] < self.xoff:
            self.xoff = L.x[d]
        elif right - self.xoff > aw:
            k = 0
            while k < d and right - L.x[k] > aw:
                k += 1
            self.xoff = L.x[k]

    def draw(self):
        s = self.scr
        s.begin(LGRAY, BLUE)
        W, H = s.w, s.h
        box(s, 0, 0, W, H - 1, LCYAN, BLUE, title="NCD - 디렉터리 트리")
        s.put(2, 1, truncate_left(tree.full_path(self.cur), W - 4), YELLOW, BLUE)
        s.put(0, 2, "╟" + "─" * (W - 2) + "╢", LCYAN, BLUE)
        s.put(0, H - 4, "╟" + "─" * (W - 2) + "╢", LCYAN, BLUE)
        self.draw_body(16 if W < 120 else 24)      # 넓은 창이면 이름을 덜 자른다
        if self.msg:
            s.put(2, H - 3, truncate(self.msg, W - 4), YELLOW, BLUE)
        elif self.search:
            s.put(2, H - 3, "빠른 찾기: ", LCYAN, BLUE)
            s.put(13, H - 3, truncate(self.search, W - 20), WHITE, BLUE)
        else:
            s.put(2, H - 3, truncate(f"디렉터리 {len(self.all) - 1:,}개  · Space/Enter 펼치기·접기"
                                     "  · Esc 이동  · F10 취소  · 글자 입력 = 빠른 찾기", W - 4), LGRAY, BLUE)
        keybar(s, H - 1, KEYS)

    def draw_body(self, maxw):
        """트리 부분만 그린다 (_geom 영역 안)."""
        if self.layout.maxw != maxw:
            self.layout = tree.Layout(self.root, maxw, self.opened)
        x0, y0, aw, th = self._geom()
        self._scroll()
        L = self.layout
        self.hits = []
        cur_bg = self.cur_bg
        for i in range(th):
            r = self.top + i
            if r >= L.rows:
                break
            y = y0 + i
            head = L.heads[r]
            # 위쪽 조상들의 세로줄
            c = head
            while c.parent is not None:
                p = c.parent
                jx = L.jx(p.depth)
                if c is head:
                    self._seg(jx, y, ("└" if c is p.children[-1] else "├") + "─", LGRAY)
                elif c is not p.children[-1]:
                    self._seg(jx, y, "│", LGRAY)
                c = p
            # 이 줄에서 시작하는 노드 사슬 (보이는 첫째 자식들)
            n = head
            while True:
                d = n.depth
                t = truncate(n.name, L.w[d])
                tw = text_width(t)
                if n is self.cur:
                    self._seg(L.x[d], y, t, BLACK, cur_bg)
                else:
                    self._seg(L.x[d], y, t, WHITE)
                kids = L.kids(n)
                if L.folded(n):                       # 접힌 서브트리 표시
                    self._seg(L.x[d] + tw, y, "+", YELLOW)
                    self._hit(L.x[d], y, tw + 1, n)
                else:
                    self._hit(L.x[d], y, tw, n)
                if not kids:
                    break
                tail = "─" * (L.w[d] - tw + 1) + ("┬" if len(kids) > 1 else "─") + "─"
                self._seg(L.x[d] + tw, y, tail, LGRAY)
                n = kids[0]

    def status_text(self):
        """(글자, 색) — 아래 상태 줄에 쓸 내용."""
        if self.msg:
            return self.msg, YELLOW
        if self.search:
            return "빠른 찾기: " + self.search, WHITE
        return None, LGRAY

    # ------------------------------------------------------------ 디렉터리 작업

    def _rescan(self):
        path = tree.full_path(self.cur)
        opened_paths = [tree.full_path(n) for n in self.opened]
        t = load_tree(self.scr, self.root.name, force=True)
        if t is None:
            self.msg = "검색을 중단했습니다 (이전 트리를 그대로 씁니다)"
            return
        self.root = t
        self.opened = {t}
        for p in opened_paths:
            n, ok = tree.find_node(t, p)
            if ok:
                self.opened.add(n)
        node, _ = tree.find_node(t, path)
        self._index()
        self._relayout(node)
        self.msg = f"다시 검색했습니다: 디렉터리 {len(self.all) - 1:,}개"

    def _mkdir(self):
        name = input_line(self.scr, self.draw, "새 디렉터리", f"{truncate_left(tree.full_path(self.cur), 40)} 아래에 만들 이름:")
        if not name or not name.strip():
            return
        name = name.strip()
        try:
            os.mkdir(os.path.join(tree.full_path(self.cur), name))
        except OSError as e:
            message(self.scr, self.draw, f"만들 수 없습니다: {e.strerror or e}", "오류", error=True)
            return
        node = tree.add_child(self.cur, name)
        tree.save(self.root)
        self._index()
        self._relayout(node)

    def _rename(self):
        if self.cur.parent is None:
            return
        old = tree.full_path(self.cur)
        new = input_line(self.scr, self.draw, "이름 바꾸기", "새 이름:", self.cur.name)
        if not new or not new.strip() or new.strip() == self.cur.name:
            return
        new = new.strip()
        try:
            os.rename(old, os.path.join(os.path.dirname(old), new))
        except OSError as e:
            message(self.scr, self.draw, f"바꿀 수 없습니다: {e.strerror or e}", "오류", error=True)
            return
        tree.rename_node(self.cur, new)
        tree.save(self.root)
        self._index()
        self._relayout()

    def _delete(self):
        if self.cur.parent is None:
            return
        path = tree.full_path(self.cur)
        if not confirm(self.scr, self.draw, [f"{truncate_left(path, 50)}", "디렉터리를 지울까요? (빈 디렉터리만)"], "삭제"):
            return
        try:
            os.rmdir(path)
        except OSError as e:
            reason = "비어 있지 않습니다" if getattr(e, "winerror", 0) == 145 else (e.strerror or str(e))
            message(self.scr, self.draw, f"지울 수 없습니다: {reason}", "오류", error=True)
            return
        parent = self.cur.parent
        idx = parent.children.index(self.cur)
        tree.remove_node(self.cur)
        self.opened.discard(self.cur)
        tree.save(self.root)
        focus = parent.children[min(idx, len(parent.children) - 1)] if parent.children else parent
        self._index()
        self._relayout(focus)

    # ------------------------------------------------------------ 입력

    def _go(self):
        """커서 위치로 이동할 경로 (없으면 None 과 메시지)."""
        path = tree.full_path(self.cur)
        if os.path.isdir(path):
            return path
        self.msg = "그 디렉터리가 없습니다. F2로 트리를 다시 검색하세요"
        return None

    def _mouse(self, kind, mx, my):
        """마우스 처리. 이동할 경로를 고르면 그 경로를 돌려준다."""
        L = self.layout
        if kind == "wheelup":
            self._move_to(L.level_step(self.cur, -1))
            return None
        if kind == "wheeldown":
            self._move_to(L.level_step(self.cur, 1))
            return None
        x, y = mx - self.scr.offx, my - self.scr.offy
        node = next((n for (hy, a, b, n) in self.hits if hy == y and a <= x < b), None)
        if node is None:
            return None
        self.search = ""
        self.cur = node                   # 클릭은 고르기만 한다 (펼치기/접기는 Space·Enter)
        if kind == "dclick":
            return self._go()
        return None

    def run(self):
        """Esc/더블클릭으로 고른 경로, F10 이면 None."""
        while True:
            self.draw()
            self.scr.flush()
            k = getkey(mouse=True)
            if isinstance(k, tuple):
                self.msg = ""
                path = self._mouse(k[1], k[2], k[3])
                if path:
                    return path
                continue
            done, path = self.handle(k)
            if done:
                return path

    def handle(self, k):
        """키 하나 처리. (끝내기?, 경로) — 끝낼 때 경로가 None 이면 이동 없음."""
        self.msg = ""
        L = self.layout
        _, _, _, th = self._geom()

        if k == "ESC":                        # 나가면서 커서 위치로 이동
            path = self._go()
            return (True, path) if path else (False, None)
        if k == "F10":                        # 이동하지 않고 끝내기
            return True, None
        if k == "ENTER" or (k == " " and not self.search):
            self.search = ""
            self.toggle(self.cur)
            if not self.cur.children:
                self.msg = "하위 디렉터리가 없습니다"
            return False, None

        if k == "TAB":
            if self.search:
                self._move_to(self._find(self.search, include_start=False))
            return False, None
        if k == "BS":
            if self.search:
                self.search = self.search[:-1]
                if self.search:
                    self._move_to(self._find(self.search))
            return False, None
        if len(k) == 1 and ord(k) >= 32:
            n = self._find(self.search + k)
            if n:
                self.search += k
            else:
                self.msg = f"'{self.search + k}'(으)로 시작하는 디렉터리가 없습니다"
            return False, None

        self.search = ""
        # 위/아래는 같은 깊이(레벨)의 보이는 디렉터리 사이에서만 움직인다
        if k == "UP":
            self._move_to(L.level_step(self.cur, -1))
        elif k == "DOWN":
            self._move_to(L.level_step(self.cur, 1))
        elif k == "PGUP":
            self._move_to(L.level_near(self.cur.depth, self.cur.row - th, down=False))
        elif k == "PGDN":
            self._move_to(L.level_near(self.cur.depth, self.cur.row + th, down=True))
        elif k == "LEFT":                     # 부모로
            if self.cur.parent is not None:
                self._move_to(self.cur.parent)
        elif k == "RIGHT":                    # 보이는 첫째 자식으로 (접혀 있으면 그대로)
            kids = L.kids(self.cur)
            if kids:
                self._move_to(kids[0])
            elif L.folded(self.cur):
                self.msg = "접혀 있습니다. Space 나 Enter 로 펼치세요"
        elif k == "HOME":
            self._move_to(self.root)
        elif k == "END":
            self._move_to(L.levels[self.cur.depth][-1])
        elif k == "F2":
            self._rescan()
        elif k == "F6":
            self._rename()
        elif k == "F7":
            self._mkdir()
        elif k == "F8":
            self._delete()
        return False, None


def choose(scr, start, force=False):
    """트리 화면을 띄우고 고른 경로를 돌려준다 (취소하면 None)."""
    root_path = tree.drive_root(start)
    t = load_tree(scr, root_path, force=force)
    if t is None:
        return None
    return TreeView(scr, t, start).run()
