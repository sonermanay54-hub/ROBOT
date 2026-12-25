"""Kural dosyasını (kurallar.json) okur ve denetler.

İlke: emin olunmayan dosya kabul edilmez. Yanlış yazılmış bir alan adı bile ret
sebebidir, çünkü sessizce atlanan kural, konulmamış kuraldır.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from .geometri import alan, basit_mi

DOSYA_SURUMU = "0.1"
EN_BUYUK_DOSYA = 1_000_000   # bayt
EN_COK_KURAL = 200
EN_COK_KOSE = 200
EN_COK_TOPLAM_KOSE = 1000


class KuralHatasi(ValueError):
    """Kural dosyası kabul edilmedi."""


ALANLAR = {
    "yasak_alan": {"cokgen"},
    "izinli_alan": {"cokgen"},
    "hiz_siniri": {"azami_hiz"},
    "insan_mesafesi": {"yavasla", "dur"},
    "saat": {"baslangic", "bitis"},
    "eklem_siniri": {"eklem", "en_az", "en_cok"},
    "sorumlu_baglantisi": {"en_cok_sessizlik"},
}
ORTAK = {"id", "tur", "ad", "etkin"}


@dataclass(frozen=True)
class Kural:
    id: str
    tur: str
    ad: str
    etkin: bool
    veri: dict = field(hash=False)


@dataclass(frozen=True)
class KuralSeti:
    mekan_ad: str
    genislik: float
    derinlik: float
    kurallar: tuple[Kural, ...]
    ozet: str                       # dosyanın sha256 özeti, kayda yazılır

    def etkinler(self, tur: str) -> list[Kural]:
        return [k for k in self.kurallar if k.etkin and k.tur == tur]


def _sayi(v, ad, en_az=-1e4, en_cok=1e4) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise KuralHatasi(f"{ad}: sayı olmalı")
    try:
        v = float(v)
    except OverflowError:
        raise KuralHatasi(f"{ad}: sayı çok büyük") from None
    if not math.isfinite(v) or not en_az <= v <= en_cok:
        raise KuralHatasi(f"{ad}: {en_az:g} ile {en_cok:g} arasında olmalı")
    return v


def _metin(v, ad, en_uzun=100) -> str:
    if not isinstance(v, str) or not v.strip() or len(v) > en_uzun:
        raise KuralHatasi(f"{ad}: 1 ile {en_uzun} karakter arası yazı olmalı")
    return v


def _saat(v, ad) -> int:
    """"HH:MM" yazısını günün dakikasına çevirir."""
    if (not isinstance(v, str) or len(v) != 5 or v[2] != ":"
            or not (v[:2] + v[3:]).isascii() or not (v[:2] + v[3:]).isdigit()):
        raise KuralHatasi(f"{ad}: SS:DD biçiminde olmalı, örneğin 22:00")
    s, d = int(v[:2]), int(v[3:])
    if s > 23 or d > 59:
        raise KuralHatasi(f"{ad}: böyle bir saat yok")
    return s * 60 + d


def _alanlar(nesne, beklenen: set, ad: str) -> None:
    if not isinstance(nesne, dict):
        raise KuralHatasi(f"{ad}: nesne olmalı")
    eksik, fazla = beklenen - nesne.keys(), nesne.keys() - beklenen
    if eksik:
        raise KuralHatasi(f"{ad}: eksik alan {sorted(eksik)}")
    if fazla:
        raise KuralHatasi(f"{ad}: bilinmeyen alan {sorted(fazla)}")


def _kural(ham, sira: int) -> Kural:
    yer = f"kural {sira + 1}"
    if not isinstance(ham, dict):
        raise KuralHatasi(f"{yer}: nesne olmalı")
    tur = ham.get("tur")
    if not isinstance(tur, str) or tur not in ALANLAR:
        raise KuralHatasi(f"{yer}: bilinmeyen kural türü {tur!r}")
    _alanlar(ham, ORTAK | ALANLAR[tur], yer)
    kid = _metin(ham["id"], f"{yer} id", 60)
    if kid.startswith("_"):
        raise KuralHatasi(f"{yer}: id alt çizgiyle başlayamaz")
    ad = _metin(ham["ad"], f"{yer} ad")
    if not isinstance(ham["etkin"], bool):
        raise KuralHatasi(f"{yer} etkin: true veya false olmalı")

    if "cokgen" in ALANLAR[tur]:
        c = ham["cokgen"]
        if not isinstance(c, list) or not 3 <= len(c) <= EN_COK_KOSE:
            raise KuralHatasi(f"{yer}: çokgen 3 ile {EN_COK_KOSE} köşe arası olmalı")
        koseler = []
        for n in c:
            if not isinstance(n, list) or len(n) != 2:
                raise KuralHatasi(f"{yer}: her köşe [x, y] olmalı")
            koseler.append((_sayi(n[0], f"{yer} x"), _sayi(n[1], f"{yer} y")))
        if not basit_mi(koseler) or alan(koseler) < 1e-4:
            raise KuralHatasi(f"{yer}: çokgen kendini kesiyor veya alanı yok")
        veri = {"cokgen": tuple(koseler)}
    elif tur == "hiz_siniri":
        veri = {"azami_hiz": _sayi(ham["azami_hiz"], f"{yer} azami_hiz", 0.0, 20.0)}
    elif tur == "insan_mesafesi":
        dur = _sayi(ham["dur"], f"{yer} dur", 0.0, 100.0)
        yavasla = _sayi(ham["yavasla"], f"{yer} yavasla", 0.0, 100.0)
        if not 0.0 < dur < yavasla:
            raise KuralHatasi(f"{yer}: 0 < dur < yavasla olmalı")
        veri = {"dur": dur, "yavasla": yavasla}
    elif tur == "saat":
        b, s = _saat(ham["baslangic"], f"{yer} baslangic"), _saat(ham["bitis"], f"{yer} bitis")
        if b == s:
            raise KuralHatasi(f"{yer}: başlangıç ve bitiş aynı olamaz")
        veri = {"baslangic": b, "bitis": s}
    elif tur == "sorumlu_baglantisi":
        veri = {"en_cok_sessizlik": _sayi(ham["en_cok_sessizlik"], f"{yer} en_cok_sessizlik", 0.5, 10.0)}
    else:
        en_az = _sayi(ham["en_az"], f"{yer} en_az", -360.0, 360.0)
        en_cok = _sayi(ham["en_cok"], f"{yer} en_cok", -360.0, 360.0)
        if en_az >= en_cok:
            raise KuralHatasi(f"{yer}: en_az, en_cok değerinden küçük olmalı")
        veri = {"eklem": _metin(ham["eklem"], f"{yer} eklem"), "en_az": en_az, "en_cok": en_cok}
    return Kural(kid, tur, ad, ham["etkin"], veri)


def _tek_anahtar(ciftler):
    d = {}
    for k, v in ciftler:
        if k in d:
            raise KuralHatasi(f"aynı alan iki kez yazılmış: {k}")
        d[k] = v
    return d


def _sabit_yok(ad):
    raise KuralHatasi(f"{ad} sayı olarak kabul edilmez")


def kurallari_coz(ham: bytes | str) -> KuralSeti:
    """JSON metnini denetlenmiş kurala çevirir. Sorun varsa KuralHatasi verir."""
    if isinstance(ham, str):
        ham = ham.encode("utf-8", "surrogatepass")
    if len(ham) > EN_BUYUK_DOSYA:
        raise KuralHatasi("dosya çok büyük")
    try:
        d = json.loads(ham.decode("utf-8-sig"),
                       object_pairs_hook=_tek_anahtar, parse_constant=_sabit_yok)
    except KuralHatasi:
        raise
    except (ValueError, RecursionError) as h:
        raise KuralHatasi(f"dosya okunamadı: {type(h).__name__}") from None
    _alanlar(d, {"surum", "mekan", "kurallar"}, "dosya")
    if d["surum"] != DOSYA_SURUMU:
        raise KuralHatasi(f"sürüm {d['surum']!r} desteklenmiyor, {DOSYA_SURUMU} olmalı")
    _alanlar(d["mekan"], {"ad", "genislik", "derinlik"}, "mekan")
    if not isinstance(d["kurallar"], list) or len(d["kurallar"]) > EN_COK_KURAL:
        raise KuralHatasi(f"kurallar: en çok {EN_COK_KURAL} kurallık liste olmalı")
    kurallar = tuple(_kural(k, i) for i, k in enumerate(d["kurallar"]))
    if sum(len(k.veri.get("cokgen", ())) for k in kurallar) > EN_COK_TOPLAM_KOSE:
        raise KuralHatasi(f"alanlarda toplam en çok {EN_COK_TOPLAM_KOSE} köşe olabilir")
    idler = [k.id for k in kurallar]
    if len(set(idler)) != len(idler):
        raise KuralHatasi("aynı id iki kuralda var")
    return KuralSeti(
        _metin(d["mekan"]["ad"], "mekan ad"),
        _sayi(d["mekan"]["genislik"], "genislik", 0.5, 1000.0),
        _sayi(d["mekan"]["derinlik"], "derinlik", 0.5, 1000.0),
        kurallar, hashlib.sha256(ham).hexdigest(),
    )


def kurallari_yukle(yol) -> KuralSeti:
    try:
        with open(Path(yol), "rb") as f:
            ham = f.read(EN_BUYUK_DOSYA + 1)
    except OSError as h:
        raise KuralHatasi(f"dosya açılamadı: {type(h).__name__}") from None
    return kurallari_coz(ham)
