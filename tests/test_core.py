import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dosutil import fs, tree  # noqa: E402
from dosutil.term import Screen, fit, text_width, truncate, truncate_left  # noqa: E402


def make_tree(base, spec):
    """spec: ['a', 'a/b', 'c'] 형식으로 디렉터리를 만든다."""
    for p in spec:
        os.makedirs(os.path.join(base, *p.split("/")), exist_ok=True)


class TermTests(unittest.TestCase):
    def test_width(self):
        self.assertEqual(text_width("abc"), 3)
        self.assertEqual(text_width("한글"), 4)
        self.assertEqual(text_width(fit("한글파일이름입니다", 9)), 9)
        self.assertEqual(truncate("한글파일", 5), "한글~")
        self.assertEqual(truncate_left(r"C:\very\long\path", 8), r"..g\path")

    def test_screen_wide_overwrite(self):
        s = Screen(20, 10, headless=True)
        s.begin()
        s.put(0, 0, "한글")
        s.put(1, 0, "x")              # 넓은 글자의 오른쪽 절반을 덮어씀
        s.flush()
        self.assertEqual(s.text_lines[0], " x글" + " " * 16)
        s.put_clipped(0, 1, "가나다", 7, 1, skip=1, width=4)
        s.flush()
        self.assertTrue(s.text_lines[1].startswith(" 나 "))
        self.assertEqual(text_width(s.text_lines[1]), 20)


class TreeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = self.tmp.name
        make_tree(self.base, ["DOS", "GAMES/DOOM", "GAMES/KEEN", "GAMES/KEEN/SAVE",
                              "WINDOWS/SYSTEM", "도구/한글"])
        os.environ["LOCALAPPDATA"] = os.path.join(self.base, "_cache")
        tree._TREES.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def test_scan_and_layout(self):
        root = tree.scan(self.base)
        names = [n.name for n in tree.preorder(root)][1:]
        self.assertEqual(names, ["DOS", "GAMES", "DOOM", "KEEN", "SAVE", "WINDOWS", "SYSTEM", "도구", "한글"])
        L = tree.Layout(root)
        rows = {n.name: n.row for n in L.order}
        # 첫째 자식은 부모와 같은 줄
        self.assertEqual(rows["DOS"], 0)
        self.assertEqual(rows["GAMES"], 1)
        self.assertEqual(rows["DOOM"], 1)
        self.assertEqual(rows["KEEN"], 2)
        self.assertEqual(rows["SAVE"], 2)
        self.assertEqual(rows["WINDOWS"], 3)
        self.assertEqual(rows["SYSTEM"], 3)
        self.assertEqual(rows["도구"], 4)
        self.assertEqual(L.rows, 5)
        self.assertEqual(tree.search_nodes(L.order, "ke", 0).name, "KEEN")

    def test_folding(self):
        root = tree.scan(self.base)
        by = {n.name: n for n in tree.preorder(root)}
        # 루트만 펼침: 1단계만 보인다
        L = tree.Layout(root, opened={root})
        self.assertEqual([n.name for n in L.order][1:], ["DOS", "GAMES", "WINDOWS", "도구"])
        self.assertEqual(L.rows, 4)
        self.assertTrue(L.folded(by["GAMES"]))
        self.assertFalse(L.folded(by["DOS"]))          # 자식이 없으면 접힘 표시 없음
        # GAMES 펼침: DOOM, KEEN 이 나타나고 KEEN 아래 SAVE 는 아직 숨김
        L = tree.Layout(root, opened={root, by["GAMES"]})
        self.assertEqual([n.name for n in L.order][1:], ["DOS", "GAMES", "DOOM", "KEEN", "WINDOWS", "도구"])
        self.assertTrue(L.folded(by["KEEN"]))
        self.assertEqual([n.name for n in L.levels[2]], ["DOOM", "KEEN"])
        self.assertEqual(L.level_step(by["KEEN"], 1).name, "KEEN")   # 접힌 SYSTEM 으로는 안 감
        # 접힌 곳까지 빠른 찾기 가능 (전체 목록 기준)
        allnodes = list(tree.preorder(root))
        self.assertEqual(tree.search_nodes(allnodes, "sa", 0).name, "SAVE")
        self.assertEqual([n.name for n in tree.ancestors(by["SAVE"])][:2], ["KEEN", "GAMES"])

    def test_same_level_moves(self):
        L = tree.Layout(tree.scan(self.base))
        by = {n.name: n for n in L.order}
        self.assertEqual([n.name for n in L.levels[1]], ["DOS", "GAMES", "WINDOWS", "도구"])
        self.assertEqual([n.name for n in L.levels[2]], ["DOOM", "KEEN", "SYSTEM", "한글"])
        # 위/아래: 같은 깊이에서 한 칸 (부모가 달라도 이어진다)
        self.assertEqual(L.level_step(by["KEEN"], 1).name, "SYSTEM")
        self.assertEqual(L.level_step(by["SYSTEM"], -1).name, "KEEN")
        self.assertEqual(L.level_step(by["GAMES"], 1).name, "WINDOWS")    # 사이의 DOOM/KEEN 은 건너뜀
        # 끝에서는 멈춘다
        self.assertEqual(L.level_step(by["DOS"], -1).name, "DOS")
        self.assertEqual(L.level_step(by["한글"], 1).name, "한글")
        # 쪽 이동: 목표 줄 근처의 같은 깊이 노드
        self.assertEqual(L.level_near(2, 0, down=True).name, "DOOM")
        self.assertEqual(L.level_near(2, 3, down=False).name, "SYSTEM")
        self.assertEqual(L.level_near(2, 99, down=True).name, "한글")
        self.assertEqual(L.level_near(2, -5, down=False).name, "DOOM")

    def test_cache_roundtrip_and_find(self):
        root = tree.scan(self.base)
        root.name = self.base
        tree.save(root)
        back = tree.load(self.base)
        self.assertEqual([(n.name, n.depth) for n in tree.preorder(back)],
                         [(n.name, n.depth) for n in tree.preorder(root)])
        node, ok = tree.find_node(back, os.path.join(self.base, "games", "keen"))
        self.assertTrue(ok)
        self.assertEqual(node.name, "KEEN")

    def test_matches_cycle(self):
        root = tree.scan(self.base)
        m = tree.find_matches(root, "s")
        self.assertEqual([n.name for n in m], ["SAVE", "SYSTEM", "DOS", "GAMES", "WINDOWS"])   # 앞부분 일치 → 포함
        first = tree.pick_match(m, self.base)
        self.assertEqual(first.name, "SAVE")
        nxt = tree.pick_match(m, tree.full_path(first))
        self.assertEqual(nxt.name, "SYSTEM")
        self.assertEqual([n.name for n in tree.find_matches(root, "games/keen")], ["KEEN"])
        self.assertEqual([n.name for n in tree.find_matches(root, "한")], ["한글"])

    def test_edit_nodes(self):
        root = tree.scan(self.base)
        dos, _ = tree.find_node(root, os.path.join(self.base, "DOS"))
        tree.add_child(dos, "BIN")
        tree.add_child(dos, "APPS")
        self.assertEqual([c.name for c in dos.children], ["APPS", "BIN"])
        tree.rename_node(dos.children[0], "ZZZ")
        self.assertEqual([c.name for c in dos.children], ["BIN", "ZZZ"])
        tree.remove_node(dos.children[0])
        L = tree.Layout(root)
        self.assertEqual([n.name for n in L.order][1:3], ["DOS", "ZZZ"])


class FsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def w(self, *p, data="x"):
        path = os.path.join(self.b, *p)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(data)
        return path

    def test_list_sort(self):
        self.w("b.txt", data="12345")
        self.w("a.exe")
        self.w("sub", "z.txt")
        ents = fs.sort_entries(fs.list_dir(self.b), 0)
        self.assertEqual([e.name for e in ents], ["..", "sub", "a.exe", "b.txt"])
        ents = fs.sort_entries(fs.list_dir(self.b), 2)
        self.assertEqual([e.name for e in ents][2:], ["b.txt", "a.exe"])

    def test_copy_move_merge(self):
        self.w("src", "1.txt")
        self.w("dst", "src", "2.txt")
        fs.copy_entry(os.path.join(self.b, "src"), os.path.join(self.b, "dst", "src"))
        self.assertEqual(sorted(os.listdir(os.path.join(self.b, "dst", "src"))), ["1.txt", "2.txt"])
        fs.move_entry(os.path.join(self.b, "src"), os.path.join(self.b, "dst", "src"))
        self.assertFalse(os.path.exists(os.path.join(self.b, "src")))
        self.assertTrue(fs.is_inside(os.path.join(self.b, "a", "b"), os.path.join(self.b, "a")))
        self.assertFalse(fs.is_inside(os.path.join(self.b, "ab"), os.path.join(self.b, "a")))

    def test_recycle(self):
        p = self.w("gone.txt")
        self.assertTrue(fs.recycle([p]))
        self.assertFalse(os.path.exists(p))

    def test_short_size(self):
        self.assertEqual(fs.short_size(1234), "1,234")
        self.assertEqual(fs.short_size(12_345_678), "12345678")
        self.assertTrue(len(fs.short_size(5 * 1024 ** 4)) <= 9)


if __name__ == "__main__":
    unittest.main()
