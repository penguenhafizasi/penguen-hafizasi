<img src="assets/logo.png" alt="Penguen Hafızası logosu" width="240">

# Penguen Hafızası

Yapay zekâ ajanın için Türkçe bir ikinci beyin ve bir katalog. **Penguen Hafızası** yapımı.

## İki bölüm

- **[beyin/](beyin/)**: Claude Code, Codex ve Antigravity için hafıza klasörü. Oturum açılırken `hafiza/` yüklenir, her mesajda `bilgi/` notlarında yerel arama yapılır, gerekirse ajandan oturum özeti istenir. Yalnız Python standart kütüphanesi kullanır; ağ ve model çağrısı yapmaz.
- **Katalog**: [repolar](katalog/repolar.md), [skill'ler](katalog/skiller.md), [plugin'ler](katalog/pluginler.md). Yalnız link ve kısa açıklama.

## Kurulum

Python 3.11 veya üstü gerekir. Ajanına deponun adresiyle birlikte şunu yaz:

> Bu depoyu indir, `beyin/` klasörünü bana ikinci beyin olarak kur ve `kur` komutunu çalıştır.

Elle kurmak istersen:

```
cd beyin
py -3 beyin.py kur
```

(macOS ve Linux'ta `py -3` yerine `python3`.)

Sonra ajanını `beyin/` klasöründe aç.

- `kur`, hook ayarlarını bu bilgisayarın yollarıyla yazar. Klasörü taşırsan yeniden çalıştır.
- Elle değiştirip kendi ayarını eklediğin bir hook dosyasının üzerine yazmaz; hata verir ve hiçbir dosyaya dokunmaz.
- Codex yeni hook'ları sen onaylamadan çalıştırmaz: Codex içinde `/hooks` ile onayla.

## Uyarı: notların kişiseldir

`hafiza/` ve `bilgi/` dosyaları git tarafından izlenir. Doldurduğun `beyin/` klasörünü herkese açık bir depoya gönderirsen **kişisel notlarını yayınlamış olursun**. Kendi kopyanı gizli tut.

## Neler denenmedi

| Ne | Durum |
|---|---|
| Claude Code ile hafıza yükleme (2.1.354, Windows, 24.12.2026) | çalıştı |
| Codex ile canlı kullanım | denenmedi |
| Oturum sonu özeti (Stop hook) | denenmedi |
| Antigravity CLI ile hafıza yükleme (1.6.0, Windows, 24.12.2026) | çalıştı |
| macOS ve Linux | denenmedi |
| Katalogdaki repo, skill ve plugin'ler | denenmedi |

Otomatik testler var (`beyin/` içinden `py -3 -m unittest discover -s ../tests -v`), ama canlı bir istemcide denemenin yerini tutmaz.

## Lisans

[MIT](LICENSE). Katalogda link verilen projeler kendi lisanslarına tabidir.

Bu deponun fork'unu kendi notların için kullanma: herkese açık bir deponun fork'u gizli yapılamaz. Kendi gizli depona kopyala.
