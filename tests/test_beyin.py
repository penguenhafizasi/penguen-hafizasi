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


class SearchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def note(self, name, text, encoding="utf-8"):
        path = self.root / "bilgi" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding=encoding)

    def paths(self, query):
        return [p for p, _ in beyin.search(self.root, query)]

    def test_turkish_case(self):
        self.assertEqual(beyin.words("İNGİLİZCE SINAVI"), beyin.words("ingilizce sınavı"))

    def test_dotless_i_folded(self):
        self.assertEqual(beyin.words("API Instagram"), beyin.words("api instagram"))

    def test_prefix_needs_four_letters(self):
        self.note("ders.md", "ders")
        self.note("kod.md", "kod")
        self.assertEqual(self.paths("dersler"), ["bilgi/ders.md"])
        self.assertEqual(self.paths("kodlar"), [])

    def test_filler_words(self):
        self.assertEqual(beyin.words(
            "tamam evet hayır HAYIR lütfen devam olsun yap yapalım istiyorum "
            "bak bakar lazım şunu bunlar the and for mısın"), set())

    def test_suffix(self):
        self.note("okul.md", "sınav tarihi haziranda")
        self.assertEqual(self.paths("sınavlar"), ["bilgi/okul.md"])

    def test_ranking_and_limit(self):
        for name in ("d", "c", "b"):
            self.note(f"{name}.md", "sınav notu")
        self.note("z.md", "sınav tarihi")
        self.assertEqual(self.paths("sınav tarihi"), ["bilgi/z.md", "bilgi/b.md", "bilgi/c.md"])

    def test_no_match(self):
        self.assertEqual(self.paths("sınav"), [])  # bilgi/ yok
        self.note("okul.md", "sınav tarihi")
        self.assertEqual(self.paths("kedi maması"), [])

    def test_stopwords_do_not_match(self):
        self.note("a.md", "bir şey için daha çok ama nasıl ve neden")
        self.assertEqual(self.paths("bana bir kedi için daha çok ama nasıl"), [])

    def test_relevant_part_and_limit(self):
        self.note("uzun.md", "sınav girişi\n\n" + "dolgu " * 500 + "\n\nsınav tarihi haziran\n\n" + "son " * 500)
        [(_, part)] = beyin.search(self.root, "sınav tarihi")
        self.assertTrue(part.startswith("sınav tarihi haziran"), part[:50])
        self.assertEqual(len(part), 800)

    def test_relevant_sentence_in_long_line(self):
        self.note("tek.md", "Dolgu cümlesi. " * 100 + "Sınav tarihi haziran.")
        self.assertEqual(beyin.search(self.root, "sınav"), [("bilgi/tek.md", "Sınav tarihi haziran.")])

    def test_turkish_file_name_nested_bom_and_unreadable(self):
        self.note("şule öz/ğü İ.md", "sınav İngilizce", encoding="utf-8-sig")
        (self.root / "bilgi" / "klasor.md").mkdir()  # okunamaz: atlanır
        self.assertEqual(beyin.search(self.root, "İNGİLİZCE"), [("bilgi/şule öz/ğü İ.md", "sınav İngilizce")])


if __name__ == "__main__":
    unittest.main()
