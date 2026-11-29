"""NCD 디렉터리 트리: 디스크 검색, 캐시(TREEINFO), 화면 배치, 이름 찾기."""
import bisect
import os
import sys

from .term import text_width

_MAGIC = "NCDPY1"
_TREES = {}          # 드라이브 루트 → 메모리에 올린 트리


class ScanCancelled(Exception):
    pass


class Node:
    __slots__ = ("name", "parent", "children", "depth", "row", "idx", "li")

    def __init__(self, name, parent=None, depth=0):
        self.name = name
        self.parent = parent
        self.children = []
        self.depth = depth
        self.row = 0
        self.idx = 0
        self.li = 0          # 같은 깊이 목록 안에서의 위치

    def __repr__(self):
        return f"<Node {full_path(self)}>"


_WIN = os.name == "nt"
_MAC = sys.platform == "darwin"


def drive_root(path):
    """트리의 뿌리. Windows 는 드라이브(C:\\), macOS 는 / 또는 /Volumes/이름/."""
    path = os.path.abspath(path)
    if not _WIN:
        parts = path.split("/")
        vol = "Volumes" if _MAC else "media"
        if len(parts) > 2 and parts[1] == vol and parts[2]:
            return f"/{vol}/{parts[2]}/"
        return "/"
    drive, _ = os.path.splitdrive(path)
    return (drive.upper() if len(drive) == 2 else drive) + "\\"


# 루트(/)를 검색할 때 건너뛸 곳: 다른 볼륨, 장치, 자동 마운트, 시스템 볼륨의 중복 경로
_SKIP_POSIX = {"/dev", "/proc", "/sys", "/run", "/Volumes", "/System/Volumes", "/net", "/cores",
               "/private/var/vm", "/mnt", "/media", "/snap"}
if _MAC:
    _SKIP_POSIX.add("/home")


def full_path(node):
    parts = []
    while node.parent is not None:
        parts.append(node.name)
        node = node.parent
    return os.path.join(node.name, *reversed(parts))


def preorder(root):
    stack = [root]
    while stack:
        n = stack.pop()
        yield n
        if n.children:
            stack.extend(reversed(n.children))


def _sort_key(n):
    return n.name.lower()


# ---------------------------------------------------------------- 검색(스캔)

def _subdirs(path):
    names = []
    try:
        with os.scandir(path) as it:
            for e in it:
                try:
                    # 정션/심볼릭 링크는 따라가지 않는다 (무한 반복 방지)
                    if e.is_dir(follow_symlinks=False) and not e.is_symlink() and not e.is_junction():
                        names.append(e.name)
                except OSError:
                    pass
    except OSError:
        pass
    names.sort(key=str.lower)
    return names


def scan(path, progress=None, name=None):
    """path 아래 전체 디렉터리 트리를 만든다. progress(count, path) 는 가끔 호출된다."""
    root = Node(name or path, None, 0)
    stack = [(root, path)]
    count = 0
    while stack:
        node, p = stack.pop()
        for nm in _subdirs(p):
            if not _WIN and os.path.join(p, nm) in _SKIP_POSIX:
                continue
            node.children.append(Node(nm, node, node.depth + 1))
        for child in reversed(node.children):
            stack.append((child, os.path.join(p, child.name)))
        count += 1
        if progress and count % 100 == 0:
            progress(count, p)
    return root


def count_nodes(root):
    return sum(1 for _ in preorder(root))


# ---------------------------------------------------------------- 캐시 파일

def cache_dir():
    if _WIN:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    elif _MAC:
        base = os.path.expanduser("~/Library/Caches")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "dosutil")


def cache_file(root_path):
    tag = root_path[0].upper() if root_path[1:2] == ":" else \
        ("".join(c if c.isalnum() else "_" for c in root_path).strip("_") or "root")
    return os.path.join(cache_dir(), f"treeinfo_{tag}.ncd")


def save(root):
    path = cache_file(root.name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{_MAGIC}\t{root.name}\n")
        it = preorder(root)
        next(it)
        for n in it:
            f.write(f"{n.depth}\t{n.name}\n")
    os.replace(tmp, path)


def load(root_path):
    path = cache_file(root_path)
    with open(path, encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        if header[0] != _MAGIC or len(header) < 2 or header[1].lower() != root_path.lower():
            raise ValueError("트리 캐시 형식이 맞지 않습니다")
        root = Node(root_path, None, 0)
        stack = [root]
        for line in f:
            d, _, name = line.rstrip("\n").partition("\t")
            d = int(d)
            parent = stack[d - 1]
            node = Node(name, parent, d)
            parent.children.append(node)
            del stack[d:]
            stack.append(node)
    return root


def get_tree(root_path, progress=None, force=False):
    """메모리 → 캐시 파일 → 디스크 검색 순서로 트리를 얻는다."""
    key = root_path.lower()
    if not force:
        if key in _TREES:
            return _TREES[key]
        try:
            t = load(root_path)
            _TREES[key] = t
            return t
        except (OSError, ValueError):
            pass
    t = scan(root_path, progress)
    _TREES[key] = t
    try:
        save(t)
    except OSError:
        pass
    return t


def has_tree(root_path):
    return root_path.lower() in _TREES or os.path.exists(cache_file(root_path))


# ---------------------------------------------------------------- 찾기 / 수정

def find_node(root, path):
    """경로에 해당하는 노드, 없으면 가장 가까운 조상 노드와 False."""
    path = os.path.abspath(path)
    if (path + os.sep).lower() == root.name.lower():        # /Volumes/USB  ↔  /Volumes/USB/
        return root, True
    if not path.lower().startswith(root.name.lower()):
        return root, False
    rest = path[len(root.name):]
    node = root
    for part in (p for p in rest.split(os.sep) if p):
        low = part.lower()
        for c in node.children:
            if c.name.lower() == low:
                node = c
                break
        else:
            return node, False
    return node, True


def find_matches(root, query):
    """NCD 이름 찾기: 같은 이름 → 앞부분 일치 → 포함 순서. 경로 조각(a\\b)도 된다."""
    q = query.replace("/", "\\").strip("\\").lower()
    if not q:
        return []
    exact, prefix, sub = [], [], []
    if "\\" in q:
        for n in preorder(root):
            if n.parent is None:
                continue
            fp = full_path(n).lower().replace("/", "\\")
            if fp.endswith("\\" + q):
                exact.append(n)
            elif ("\\" + q) in fp:
                prefix.append(n)
        return exact or prefix
    else:
        for n in preorder(root):
            if n.parent is None:
                continue
            nm = n.name.lower()
            if nm == q:
                exact.append(n)
            elif nm.startswith(q):
                prefix.append(n)
            elif q in nm:
                sub.append(n)
    return exact + prefix + sub


def pick_match(matches, current_path):
    """현재 위치가 후보 중에 있으면 그다음 것을 고른다 (반복 실행하면 순환)."""
    if not matches:
        return None
    cur = os.path.normcase(os.path.abspath(current_path))
    for i, n in enumerate(matches):
        if os.path.normcase(full_path(n)) == cur:
            return matches[(i + 1) % len(matches)]
    return matches[0]


def add_child(parent, name):
    node = Node(name, parent, parent.depth + 1)
    parent.children.append(node)
    parent.children.sort(key=_sort_key)
    return node


def remove_node(node):
    if node.parent is not None:
        node.parent.children.remove(node)


def rename_node(node, new_name):
    node.name = new_name
    if node.parent is not None:
        node.parent.children.sort(key=_sort_key)


def notify_added(path):
    """M 에서 디렉터리를 만들거나 복사했을 때 캐시를 갱신한다."""
    root_path = drive_root(path)
    if not has_tree(root_path):
        return
    try:
        root = get_tree(root_path)
        parent, ok = find_node(root, os.path.dirname(os.path.abspath(path)))
        if not ok:
            return
        name = os.path.basename(os.path.abspath(path))
        for c in parent.children:
            if c.name.lower() == name.lower():
                remove_node(c)
                break
        sub = scan(path, name=name)
        for n in preorder(sub):
            n.depth += parent.depth + 1
        sub.parent = parent
        parent.children.append(sub)
        parent.children.sort(key=_sort_key)
        save(root)
    except OSError:
        pass


def notify_removed(path):
    root_path = drive_root(path)
    if not has_tree(root_path):
        return
    try:
        root = get_tree(root_path)
        node, ok = find_node(root, path)
        if ok and node is not root:
            remove_node(node)
            save(root)
    except OSError:
        pass


# ---------------------------------------------------------------- 화면 배치

class Layout:
    """NCD 식 가로 트리 배치.

    첫째 자식은 부모와 같은 줄에, 나머지 자식은 아래 줄에 놓인다.
    깊이마다 고정된 열(x)을 쓰고, 열 너비는 그 깊이의 가장 긴 이름(최대 MAXW)이다.
    opened 를 주면 그 안에 든 노드만 펼쳐진 것으로 보고, 나머지의 자식은 숨긴다.
    """
    MAXW = 16

    def __init__(self, root, maxw=None, opened=None):
        self.root = root
        self.maxw = maxw or self.MAXW
        self.opened = opened
        self.heads = []      # 줄 번호 → 그 줄에서 시작하는 가장 얕은 노드
        self.order = []      # 보이는 노드들의 전위 순회 순서
        self.levels = []     # 깊이 → 그 깊이의 보이는 노드들 (위에서 아래 순서)
        widths = []
        stack = [root]
        while stack:
            n = stack.pop()
            n.idx = len(self.order)
            self.order.append(n)
            p = n.parent
            if p is None or p.children[0] is not n:
                n.row = len(self.heads)
                self.heads.append(n)
            else:
                n.row = p.row
            d = n.depth
            if d >= len(widths):
                widths.append(1)
                self.levels.append([])
            n.li = len(self.levels[d])
            self.levels[d].append(n)
            tw = text_width(n.name)
            if tw > widths[d]:
                widths[d] = min(tw, self.maxw)
            kids = self.kids(n)
            if kids:
                stack.extend(reversed(kids))
        self.w = widths
        self._level_rows = [[n.row for n in lv] for lv in self.levels]
        self.x = [0]
        for w in widths:
            self.x.append(self.x[-1] + w + 3)

    def is_open(self, node):
        return self.opened is None or node in self.opened

    def kids(self, node):
        """화면에 보이는 자식들 (접혀 있으면 빈 목록)."""
        return node.children if self.is_open(node) else []

    def folded(self, node):
        """자식이 있는데 접혀 있는가."""
        return bool(node.children) and not self.is_open(node)

    def jx(self, depth):
        """depth 노드의 자식 연결선(┬├└│)이 놓이는 x."""
        return self.x[depth] + self.w[depth] + 1

    @property
    def rows(self):
        return len(self.heads)

    def level_step(self, node, delta):
        """같은 깊이에서 delta 칸 위(-)/아래(+)의 노드. 끝을 넘으면 끝에 멈춘다."""
        lv = self.levels[node.depth]
        return lv[max(0, min(node.li + delta, len(lv) - 1))]

    def level_near(self, depth, row, down):
        """같은 깊이에서 row 줄 근처 노드: down 이면 row 이상 중 첫째, 아니면 row 이하 중 마지막."""
        lv, rows = self.levels[depth], self._level_rows[depth]
        if down:
            i = bisect.bisect_left(rows, row)
            return lv[min(i, len(lv) - 1)]
        i = bisect.bisect_right(rows, row) - 1
        return lv[max(i, 0)]


def search_nodes(nodes, prefix, start, include_start=True):
    """nodes(전위 순서 목록)에서 start 위치부터 이름이 prefix 로 시작하는 노드를 찾는다."""
    p = prefix.lower()
    total = len(nodes)
    first = 0 if include_start else 1
    for k in range(first, total + first):
        n = nodes[(start + k) % total]
        if n.parent is not None and n.name.lower().startswith(p):
            return n
    return None


def ancestors(node):
    """node 의 부모, 조부모, ... 루트까지."""
    out = []
    while node.parent is not None:
        node = node.parent
        out.append(node)
    return out
