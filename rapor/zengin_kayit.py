"""Önerilen ek alanları yazan kayıt. Çekirdeğin Kayit sınıfını genişletir, onu değiştirmez.

Eski okuyucular bu dosyaları okur: yeni alanlar yalnız ektir, zincir hesabı aynıdır.
Ad, yüz, görüntü ve insanların konumu YAZILMAZ; yalnız sayı ve en yakın uzaklık yazılır.
"""
from __future__ import annotations

import math
import secrets
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cekirdek"))
from robot_siniri.kayit import Kayit                    # noqa: E402
from robot_siniri.motor import DUR, Durum, Karar, Komut   # noqa: E402

GOVDE = 0.65        # robot yarıçapı + insan yarıçapı (SPEC v0.2)


class ZenginKayit(Kayit):
    """oturum: robot (takma ad), model, yazilim, kural_ozet, onaylayan (kişi adı değil, görev)."""

    def __init__(self, yol, oturum: dict, duvar=lambda: datetime.now().astimezone(), **ek):
        super().__init__(yol, **ek)
        self._oturum = {"no": secrets.token_hex(4), **oturum}
        self._duvar, self._ilk, self._sonuncu = duvar, True, None

    def ekle(self, t, istenen, karar, konum, ek=None, durum: Durum | None = None) -> bool:
        self._sonuncu = (istenen, karar, konum, durum)
        anahtar = (karar.karar, karar.kural, karar.alarm)
        if (self.aralik > 0 and not ek and not self._ilk and self._son and self._son[0] == anahtar
                and 0 <= t - self._son[1] < self.aralik):
            self._tekrar += 1
            return False
        tam = {"saat": self._duvar().isoformat(timespec="milliseconds")}
        if self._ilk:
            tam["oturum"] = self._oturum
        if durum is not None:
            tam["olculen"] = {"hiz": math.hypot(durum.vx, durum.vy), "yon": durum.yon}
            l = durum.insanlar
            tam["sensor"] = {
                "konum_yas": t - durum.t,
                "insan": "yok" if l is None else "var",        # algılama çalışıyor mu
                "insan_yas": None if durum.insan_t is None else t - durum.insan_t,
                "insan_sayisi": None if l is None else len(l),
                "en_yakin": min((max(0.0, math.hypot(i.x - durum.x, i.y - durum.y) - GOVDE) for i in l), default=None) if l else None,
            }
        yazildi = super().ekle(t, istenen, karar, konum, {**tam, **(ek or {})})
        self._ilk = False
        return yazildi

    def olay(self, tur: str, t: float, kural_ozet: str | None = None) -> None:
        """tur: isaret | acil_dur | devam | kapanis | kural_degisti (yeni kural_ozet ile)"""
        if tur == "kural_degisti" and not kural_ozet:
            raise ValueError("kural değişince yeni dosyanın özeti de yazılmalı")
        bos = (Komut(), Karar(DUR, 0.0, 0.0, 0.0, ("_sistem",), "Henüz karar yok"), None, None)
        i, k, p, d = self._sonuncu or bos
        self.ekle(t, i, k, p, {"olay": tur, **({"kural_ozet": kural_ozet} if kural_ozet else {})}, d)
