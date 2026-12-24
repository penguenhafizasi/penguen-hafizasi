import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "beyin"))
import beyin


class LoadMemoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "hafiza").mkdir()

    def write(self, name, text, encoding="utf-8"):
        (self.root / "hafiza" / f"{name}.md").write_text(text, encoding=encoding)

    def test_load_order_and_headers(self):
        for name in beyin.FILES:
            self.write(name, f"{name} içeriği")
        out = beyin.load_memory(self.root)
        positions = [out.index(f"## {n}\n{n} içeriği") for n in ("ben", "kurallar", "son-oturum", "konular")]
        self.assertEqual(positions, sorted(positions))

    def test_missing_file_skipped(self):
        self.write("ben", "Şule, sınav İngilizce", encoding="utf-8-sig")
        self.assertEqual(beyin.load_memory(self.root), "## ben\nŞule, sınav İngilizce")

    def test_budget(self):
        for name in beyin.FILES:
            self.write(name, "BAŞ" + "x" * 50_000 + "SON")
        out = beyin.load_memory(self.root)
        self.assertLessEqual(len(out), 8000)
        for name in beyin.FILES:
            self.assertIn(f"## {name}\nBAŞ", out)
            self.assertIn(f"(kırpıldı: hafiza/{name}.md)", out)
        self.assertNotIn("SON", out)


if __name__ == "__main__":
    unittest.main()
