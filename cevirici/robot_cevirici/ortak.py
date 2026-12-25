"""Bütün çeviricilerin ortak parçaları: yerleşim, sonuç ve kayıp listesi.

Ana kural: hiçbir kural sessizce düşmez. Her çeviri, dosyadaki HER kural için bir satır
döndürür; eksik satır programlama hatasıdır ve çeviri iptal olur.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

CEKIRDEK = Path(__file__).resolve().parents[2] / "cekirdek"
try:
    import robot_siniri  # noqa: F401
except ImportError:
    sys.path.insert(0, str(CEKIRDEK))

from robot_siniri.kurallar import Kural, KuralHatasi, KuralSeti, kurallari_coz, kurallari_yukle  # noqa: E402,F401
from robot_siniri.motor import INSAN_HIZI_BILINMIYOR, INSAN_YARICAPI, RobotProfili  # noqa: E402,F401

AYNI, ZAYIF, YOK, KAPALI = "ayni", "zayif", "yok", "kapali"
DURUM_ADI = {AYNI: "TAŞINDI", ZAYIF: "ZAYIFLADI", YOK: "KAYBOLDU", KAPALI: "kapalı kural"}
MEKAN = "_mekan"     # mekanın dış sınırı da bir kuraldır (SPEC: her zaman ayrıca izinli alan)


def temiz(m: str) -> str:
    """Kural adı rapora satır ekleyemesin, dosyaya yazılamayan karakter taşımasın."""
    return "".join(c if c.isprintable() else " " for c in str(m)).strip() or "(adsız)"


class CeviriHatasi(ValueError):
    """Çeviri yapılmadı; yanlış dosya üretmektense hiç üretmiyoruz."""


@dataclass(frozen=True)
class Yerlesim:
    """Mekan koordinatından robotun haritasına geçiş.

    x, y: mekanın (0,0) köşesinin hedef haritadaki yeri (hedefin biriminde).
    derece: mekanın +x yönünün haritadaki açısı (saat yönünün tersi, y yukarı bakışla).
    olcek: 1 metre hedefte kaç birim (Valetudo santimetre kullanır: 100).
    y_asagi: hedef haritada y aşağı mı artıyor?
    """
    x: float = 0.0
    y: float = 0.0
    derece: float = 0.0
    olcek: float = 1.0
    y_asagi: bool = False

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.x, self.y, self.derece, self.olcek)) or self.olcek <= 0:
            raise CeviriHatasi("yerleşim değerleri geçersiz")

    def ileri(self, p):
        c, s = _cs(self.derece)
        u, v = self.olcek * (c * p[0] - s * p[1]), self.olcek * (s * p[0] + c * p[1])
        return (self.x + u, self.y + (-v if self.y_asagi else v))

    def geri(self, q):
        c, s = _cs(self.derece)
        u, v = (q[0] - self.x) / self.olcek, (q[1] - self.y) / self.olcek
        if self.y_asagi:
            v = -v
        return (c * u + s * v, -s * u + c * v)

    @classmethod
    def iki_noktadan(cls, m1, h1, m2, h2, olcek=1.0, y_asagi=False, tolerans=0.03, en_cok_fark=0.15):
        """Mekandaki iki noktanın robot haritasındaki yerinden hesaplar.

        İki uzunluk birbirini tutmuyorsa (varsayılan %3, en çok 15 cm) ölçü yanlıştır, kabul edilmez.
        """
        dm = (m2[0] - m1[0], m2[1] - m1[1])
        dh = ((h2[0] - h1[0]) / olcek, (h2[1] - h1[1]) / olcek * (-1 if y_asagi else 1))
        lm, lh = math.hypot(*dm), math.hypot(*dh)
        if lm < 1.0:
            raise CeviriHatasi("iki nokta arası en az 1 m olmalı")
        if abs(lh - lm) > min(tolerans * lm, en_cok_fark):
            raise CeviriHatasi(f"ölçüler tutmuyor: mekanda {lm:.2f} m, robot haritasında {lh:.2f} m")
        aci = math.degrees(math.atan2(dh[1], dh[0]) - math.atan2(dm[1], dm[0]))
        g = cls(0, 0, aci, olcek, y_asagi).ileri(m1)
        return cls(h1[0] - g[0], h1[1] - g[1], aci, olcek, y_asagi)


def _cs(derece):
    # 90'ın katlarında tam değer: yoksa düz dikdörtgen bir hücre taşar.
    d = round(derece % 360.0, 9) % 360.0
    tam = {0.0: (1.0, 0.0), 90.0: (0.0, 1.0), 180.0: (-1.0, 0.0), 270.0: (0.0, -1.0)}
    return tam.get(d) or (math.cos(math.radians(d)), math.sin(math.radians(d)))


@dataclass(frozen=True)
class Satir:
    id: str
    ad: str
    tur: str
    durum: str
    neden: str


@dataclass
class Sonuc:
    hedef: str
    dosyalar: dict = field(default_factory=dict)      # ad -> bytes
    satirlar: list = field(default_factory=list)
    kosullar: list = field(default_factory=list)      # kullanıcının yapması/bilmesi gerekenler

    def ekle(self, kural, durum, neden):
        if isinstance(kural, Kural):
            self.satirlar.append(Satir(kural.id, temiz(kural.ad), kural.tur, durum, neden))
        else:
            self.satirlar.append(Satir(MEKAN, "Mekanın dış sınırı", "mekan", durum, neden))

    @property
    def eksiksiz(self) -> bool:
        return all(s.durum in (AYNI, KAPALI) for s in self.satirlar)

    def metin(self) -> str:
        say = {d: sum(s.durum == d for s in self.satirlar) for d in DURUM_ADI}
        yaz = [f"Hedef: {self.hedef}",
               f"{say[AYNI]} kural taşındı, {say[ZAYIF]} zayıfladı, {say[YOK]} KAYBOLDU."
               + (f" {say[KAPALI]} kural zaten kapalıydı." if say[KAPALI] else ""), ""]
        if say[YOK]:
            yaz += ["DİKKAT: Kaybolan kuralları bu robot UYGULAMAZ.", ""]
        for d in (YOK, ZAYIF, AYNI, KAPALI):
            for s in self.satirlar:
                if s.durum == d:
                    yaz.append(f"[{DURUM_ADI[d]}] {s.ad} ({s.tur}, {temiz(s.id)}): {s.neden}")
        if self.kosullar:
            yaz += ["", "Bilmen ve yapman gerekenler:"] + [f"- {k}" for k in self.kosullar]
        yaz += ["", "Bu bir prototiptir, sertifikalı güvenlik ürünü değildir. Hiçbir çeviri gerçek robotta denenmedi."]
        return "\n".join(yaz) + "\n"


GENEL_NEDEN = {
    "hiz_siniri": "Bu biçimde genel hız sınırı yok.",
    "insan_mesafesi": "Bu biçim insanı ayırt edemiyor.",
    "saat": "Bu biçimde 'şu saatlerde kımıldama' ayarı yok. Dışarıdan bir zamanlayıcı ya da bizim geçit gerekir.",
    "eklem_siniri": "Bu biçimde kol veya eklem sınırı yok.",
    "sorumlu_baglantisi": "Bu biçimde sorumlunun telefonu susunca durma ayarı yok.",
    "yasak_alan": "Bu biçimde yasak alan yok.",
    "izinli_alan": "Bu biçimde izinli alan yok.",
}


def tamamla(sonuc: Sonuc, ks: KuralSeti) -> Sonuc:
    """Kapalı kuralları yazar, çeviricinin ele almadığı her kuralı KAYBOLDU diye işaretler."""
    var = [s.id for s in sonuc.satirlar]
    for k in ks.kurallar:
        if k.id not in var:
            if k.etkin:
                sonuc.ekle(k, YOK, GENEL_NEDEN[k.tur])
            else:
                sonuc.ekle(k, KAPALI, "Dosyada kapalı, çevrilmedi.")
    if MEKAN not in var:
        sonuc.ekle(None, YOK, "Bu biçimde dış sınır yok.")
    beklenen = sorted([k.id for k in ks.kurallar] + [MEKAN])
    if sorted(s.id for s in sonuc.satirlar) != beklenen:
        raise AssertionError("kural listesi ile sonuç tutmuyor")
    for s in sonuc.satirlar:
        if s.id != MEKAN and not next(k for k in ks.kurallar if k.id == s.id).etkin and s.durum != KAPALI:
            raise AssertionError("kapalı kural çevrilmiş")
    return sonuc


def en_dusuk_hiz(ks: KuralSeti):
    h = [k.veri["azami_hiz"] for k in ks.etkinler("hiz_siniri")]
    return min(h) if h else None


def asagi(v: float, basamak: int) -> float:
    """Hızı AŞAĞI yuvarlar: çeviri hiçbir zaman kuraldan hızlısına izin vermesin."""
    k = 10 ** basamak
    return math.floor(v * k + 1e-9) / k


def tr(v: float, basamak=2) -> str:
    return f"{v:.{basamak}f}".rstrip("0").rstrip(".").replace(".", ",") or "0"
