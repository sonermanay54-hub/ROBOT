"""Kurcalanınca belli olan olay kaydı (olaylar.jsonl).

Her satır bir öncekinin özetini taşır. Ortadan satır silmek, eklemek veya
değiştirmek zinciri bozar.

Zincirin TEK BAŞINA yakalayamadığı iki şey:
  - Dosyanın sonundan satır silmek
  - Dosyayı baştan aşağı yeniden üretmek
İkisi için "mühür" gerekir: satır sayısı ve son özet BAŞKA bir yerde saklanmalı.
Anahtar verilirse mühür imzalanır. Kayıtta görüntü, ad ve yüz bilgisi yoktur.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import secrets
import threading
from datetime import datetime
from pathlib import Path

from .motor import Karar, Komut

SIFIR = "0" * 64
ALANLAR = ("t", "karar", "kural", "neden", "istenen", "uygulanan", "konum")


def _sade(v):
    if isinstance(v, bool) or v is None or isinstance(v, (str, int)):
        return v
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            return str(v)                     # NaN komut da kayda geçsin, yazı olarak
        v = round(v, 4)
        return int(v) if v == int(v) else v
    if isinstance(v, dict):
        return {str(k): _sade(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_sade(x) for x in v]
    return str(v)[:100]


def kanonik(satir: dict) -> bytes:
    d = {k: v for k, v in satir.items() if k != "ozet"}
    return json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8", "backslashreplace")


def ozetle(satir: dict) -> str:
    return hashlib.sha256(kanonik(satir)).hexdigest()


class KayitHatasi(Exception):
    pass


def _tek_anahtar(ciftler):
    d = dict(ciftler)
    if len(d) != len(ciftler):
        raise ValueError("aynı alan iki kez")
    return d


class Kayit:
    """aralik: karar değişmese de en geç kaç saniyede bir yazılsın. 0 = her karar.

    oturum: {"robot": takma ad, "model", "yazilim", "kural_ozet", "onaylayan": görev}.
    Kişi adı yazmayın. Her açılışın ilk satırına konur.
    """

    def __init__(self, yol, aralik: float = 1.0, diske_zorla: bool = False,
                 oturum: dict | None = None, duvar=lambda: datetime.now().astimezone(), govde: float | None = None):
        self.yol, self.aralik, self.zorla = Path(yol), aralik, diske_zorla
        self._oturum = {"no": secrets.token_hex(4), **(oturum or {})}
        self._duvar = duvar
        self.govde = govde      # robot + insan yarıçapı. None ise geçit, robotun profilinden yazar
        self._ilk = True
        self._sonuncu = None
        self._kilit = threading.RLock()
        self.son_ozet, self.satir = SIFIR, 0
        self._son = None
        self._tekrar = 0
        if self.yol.exists() and self.yol.stat().st_size:
            r = dogrula(self.yol)
            if not r["gecerli"]:
                raise KayitHatasi(f"var olan kayıt bozuk (satır {r['satir']}): {r['sorun']}. "
                                  "Dosyayı saklayın, yeni adla başlatın")
            self.son_ozet, self.satir = r["son_ozet"], r["satir"]
        self._f = open(self.yol, "ab", buffering=0)

    def ekle(self, t, istenen, karar, konum, ek: dict | None = None, durum=None) -> bool:
        """Yazdıysa True. Yazma hatası dışarı çıkar; geçit bunu "dur" sayar."""
        with self._kilit:
            return self._ekle(t, istenen, karar, konum, ek, durum)

    def _ekle(self, t, istenen, karar, konum, ek, durum) -> bool:
        self._sonuncu = (istenen, karar, konum, durum)
        anahtar = (karar.karar, karar.kural, karar.alarm)
        if (self.aralik > 0 and not ek and self._son is not None and self._son[0] == anahtar
                and 0 <= t - self._son[1] < self.aralik
                and math.hypot(karar.vx - self._son[2], karar.vy - self._son[3]) < 0.1):
            self._tekrar += 1
            return False
        satir = {
            "t": t, "karar": karar.karar, "kural": list(karar.kural), "neden": karar.neden,
            "istenen": {"vx": istenen.vx, "vy": istenen.vy, "wz": istenen.wz},
            "uygulanan": {"vx": karar.vx, "vy": karar.vy, "wz": karar.wz},
            "konum": list(konum) if konum else None,
            "saat": self._duvar().isoformat(timespec="milliseconds"),
        }
        if self._ilk:
            satir["oturum"] = self._oturum
        if durum is not None:
            satir.update(self._olcum(t, durum))
        if istenen.eklemler:
            satir["eklem"] = {"istenen": istenen.eklemler, "uygulanan": karar.eklemler}
        if self._tekrar:
            satir["tekrar"] = self._tekrar
        if karar.alarm:
            satir["alarm"] = karar.alarm
        satir.update(ek or {})
        satir = _sade(satir)
        satir["onceki_ozet"] = self.son_ozet
        satir["ozet"] = ozetle(satir)
        veri = json.dumps(satir, ensure_ascii=False, separators=(", ", ": "))
        ham = veri.encode("utf-8", "backslashreplace") + b"\n"
        bas = os.fstat(self._f.fileno()).st_size
        try:
            if self._f.write(ham) != len(ham):
                raise OSError("disk dolu, satır tam yazılamadı")
            if self.zorla:
                os.fsync(self._f.fileno())
        except OSError:
            self._f.truncate(bas)       # yarım satır zinciri bozmasın
            raise
        self.son_ozet, self.satir = satir["ozet"], self.satir + 1
        self._son, self._tekrar, self._ilk = (anahtar, t, karar.vx, karar.vy), 0, False
        return True

    def _olcum(self, t, d) -> dict:
        """Ölçümlerin özeti. İnsanların konumu YAZILMAZ, yalnız sayı ve en yakın uzaklık."""
        try:
            kisiler = d.insanlar
            govde = 0.65 if self.govde is None else self.govde      # geçitsiz kullanımda SPEC değeri
            uzak = [math.hypot(i.x - d.x, i.y - d.y) - i.pay - govde for i in kisiler or ()]
            return {
                "olculen": {"hiz": None if d.vx is None or d.vy is None else math.hypot(d.vx, d.vy),
                            "yon": d.yon},
                "sensor": {
                    "konum_yas": t - d.t,
                    "konum_kaynagi": 1 if d.ikinci is None else 2,
                    **({} if d.ikinci is None else {"ikinci_yas": t - d.ikinci.t}),
                    "insan": "yok" if kisiler is None else "var",      # algılama çalışıyor mu
                    "insan_yas": None if d.insan_t is None else t - d.insan_t,
                    "insan_sayisi": None if kisiler is None else len(kisiler),
                    "en_yakin": max(0.0, min(uzak)) if uzak else None,
                },
            }
        except Exception:       # noqa: BLE001 - bozuk ölçüm kaydı engellemesin
            return {"sensor": {"bozuk": True}}

    def olay(self, tur: str, t: float, kural_ozet: str | None = None) -> None:
        """tur: isaret | acil_dur | devam | kapanis | kural_degisti (yeni kural_ozet ile)"""
        with self._kilit:
            bos = (Komut(), Karar("dur", 0.0, 0.0, 0.0, ("_sistem",), "Henüz karar yok"), None, None)
            i, k, p, d = self._sonuncu or bos
            ek = {"olay": tur}
            if kural_ozet:
                ek["kural_ozet"] = kural_ozet
            self._ekle(t, i, k, p, ek, d)

    def muhur(self, anahtar: bytes | None = None) -> dict:
        """Bunu kayıttan AYRI yerde sakla (telefon, e-posta, başka bilgisayar)."""
        m = {"satir": self.satir, "son_ozet": self.son_ozet}
        if anahtar:
            m["imza"] = _imza(m, anahtar)
        return m

    def kapat(self):
        self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.kapat()


def _imza(m, anahtar):
    return hmac.new(anahtar, f"{m['satir']}:{m['son_ozet']}".encode(), hashlib.sha256).hexdigest()


def dogrula(yol, muhur: dict | None = None, anahtar: bytes | None = None) -> dict:
    """{"gecerli", "satir", "son_ozet", "sorun"}. satir: sorunun satırı veya toplam."""
    onceki, n, muhurdeki = SIFIR, 0, None
    son = lambda ok, sorun=None: {"gecerli": ok, "satir": n, "son_ozet": onceki, "sorun": sorun}
    if muhur is not None:
        if anahtar and not hmac.compare_digest(str(muhur.get("imza", "")), _imza(muhur, anahtar)):
            return son(False, "mührün imzası tutmuyor")
    with open(yol, "rb") as f:
        for ham in f:
            n += 1
            if not ham.endswith(b"\n"):
                return son(False, "son satır yarım kalmış")
            try:
                s = json.loads(ham.decode("utf-8"), object_pairs_hook=_tek_anahtar)
                eksik = [a for a in ALANLAR if a not in s]
                verilen, hesap = s["ozet"], ozetle(s)
            except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                return son(False, "satır okunamıyor")
            if eksik:
                return son(False, f"eksik alan {eksik}")
            if s.get("onceki_ozet") != onceki:
                return son(False, "önceki satırla bağ kopuk: satır silinmiş, eklenmiş veya yeri değişmiş")
            if verilen != hesap:
                return son(False, "satırın içeriği değiştirilmiş")
            onceki = hesap
            if muhur is not None and n == muhur.get("satir"):
                muhurdeki = onceki
    if muhur is not None and muhur.get("satir", 0) > 0 and muhurdeki != muhur.get("son_ozet"):
        return son(False, "mühürle uyuşmuyor: sondan satır silinmiş veya dosya yeniden yazılmış")
    return son(True)
