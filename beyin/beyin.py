"""akılda: ikinci beyin motoru."""
from pathlib import Path

FILES = ("ben", "kurallar", "son-oturum", "konular")
PER_FILE = 2000  # başlık, kırpma işareti ve ayraç dahil
TOTAL = 8000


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
