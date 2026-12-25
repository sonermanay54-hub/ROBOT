"""Çeviricisi olmayan markalar: hangi kuralın neden taşınmadığını söyler."""
import json
from pathlib import Path

from .ortak import YOK, CeviriHatasi, Sonuc, tamamla

LISTE = json.loads((Path(__file__).parent / "markalar.json").read_text(encoding="utf-8"))
NEDEN = {
    "elle": "Yalnız üreticinin kendi uygulamasında elle ayarlanabiliyor. Bu program ayarlamadı.",
    "yok": "Okuduğumuz resmi belgede böyle bir ayar yok. Bizim geçit gerekir.",
    "bilinmiyor": "Açık belge bulamadık, var saymıyoruz.",
    "uygulanmaz": "Bu robotta böyle bir eklem yok.",
    "api": "Robotun ayarı var ama çevirisini henüz yazmadık.",
    "kismi": "Robotta buna yakın, daha zayıf bir ayar var ama çevirisini yazmadık.",
}


def cevir(ks, marka):
    m = LISTE["markalar"].get(marka)
    if m is None:
        raise CeviriHatasi(f"{marka} listede yok. Olanlar: {', '.join(LISTE['markalar'])}")
    s = Sonuc(m["ad"] + " (çeviri dosyası üretilmedi)")
    for k in ks.kurallar:
        if k.etkin:
            s.ekle(k, YOK, NEDEN[m[k.tur]])
    s.ekle(None, YOK, NEDEN[m["yasak_alan"]])
    s.kosullar += [m["not"], f"Kaynak ({LISTE['okuma_tarihi']}): {m['kaynak'] or 'yok'}"]
    return tamamla(s, ks)


def tablo() -> str:
    tur = ["yasak_alan", "izinli_alan", "hiz_siniri", "insan_mesafesi", "saat", "eklem_siniri"]
    im = {"api": "evet", "kismi": "kısmen", "elle": "elle", "yok": "yok", "bilinmiyor": "?", "uygulanmaz": "-"}
    y = ["| Robot | yasak alan | izinli alan | hız | insan mesafesi | saat | eklem | Kaynak |", "|---|---|---|---|---|---|---|---|"]
    for m in LISTE["markalar"].values():
        kay = f"[kaynak]({m['kaynak']})" if m["kaynak"] else "bulunamadı"
        y.append(f"| {m['ad']} | " + " | ".join(im[m[t]] for t in tur) + f" | {kay} |")
    return "\n".join(y)
