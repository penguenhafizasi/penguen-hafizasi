"""akılda: ikinci beyin motoru."""
import re
import unicodedata
from pathlib import Path

FILES = ("ben", "kurallar", "son-oturum", "konular")
PER_FILE = 2000  # başlık, kırpma işareti ve ayraç dahil
TOTAL = 8000
SNIPPET = 800


def _fold(text: str) -> str:
    """Küçük harfe çevirir; I, İ, ı ve i tek harf olur (API == api)."""
    return unicodedata.normalize("NFC", text).replace("İ", "i").lower().replace("ı", "i")


STOPWORDS = set(_fold("""
ama ancak bana beni benim bile bir biraz birkaç böyle bunu bunun çok çünkü daha değil diye
fakat gibi göre hangi hem hep her hiç için ile ise kadar mısın misin nasıl neden nedir olan
olarak oldu olur onu onun sana seni senin şey şimdi şöyle sonra var veya yani yok
tamam evet hayır lütfen devam olsun yap yapalım istiyorum bak bakar lazım şunu bunlar the and for
""").split())


def load_memory(root: Path) -> str:
    """root/hafiza/ dosyalarını başlıklarıyla birleştirir; sonuç TOTAL'ı aşmaz."""
    limit = min(PER_FILE, TOTAL // len(FILES)) - 1  # -1: bölümler arası satır sonu
    sections = []
    for name in FILES:
        try:
            text = (root / "hafiza" / f"{name}.md").read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        section = f"## {name}\n{text.strip()}"
        if len(section) > limit:
            mark = f"\n(kırpıldı: hafiza/{name}.md)"
            section = section[:limit - len(mark)] + mark
        sections.append(section)
    return "\n".join(sections)


def words(text: str) -> set[str]:
    """Metnin kökleri: 3+ harfli, etkisiz olmayan sözcüklerin ilk 5 harfi."""
    return {w[:5] for w in re.findall(r"[^\W\d_]{3,}", _fold(text)) if w not in STOPWORDS}


def _score(query: set[str], text: str) -> int:
    """text içinde karşılığı olan sorgu kökü sayısı."""
    stems = words(text)
    return sum(
        any(q == s or (min(len(q), len(s)) >= 4 and (q.startswith(s) or s.startswith(q))) for s in stems)
        for q in query
    )


def search(root: Path, query: str, limit: int = 3) -> list[tuple[str, str]]:
    """root/bilgi/ notlarında arar: (göreli yol, ilgili parça), en iyisi önce."""
    wanted = words(query)
    hits = []
    # ponytail: her istemde tüm notlar okunur; binlerce notta yavaşlarsa indeks gerekir
    for path in (root / "bilgi").glob("**/*.md"):
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        score = _score(wanted, text)
        if score:
            hits.append((-score, path.relative_to(root).as_posix(), text))
    results = []
    for _, name, text in sorted(hits)[:limit]:
        # parça, en çok eşleşen cümleden ya da satırdan başlar
        best = max(re.finditer(r"(?m).+?(?:[.!?](?=\s)|$)", text), key=lambda m: _score(wanted, m.group()))
        results.append((name, text[best.start():].strip()[:SNIPPET]))
    return results
