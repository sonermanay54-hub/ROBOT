"""Örnek kayıtlar üretir. HEPSİ BENZETİM: gerçek robot, kişi veya olay yok.

Çekirdeğin gerçek karar motoru ve test robotu (cekirdek/testler/ortak.py) kullanılır.
"""
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BU = Path(__file__).resolve().parent
sys.path[:0] = [str(BU), str(BU.parent / "cekirdek" / "testler")]
import ortak                                                      # noqa: E402
from robot_siniri import Insan, Motor                             # noqa: E402
from muhur import kisa_kod, muhur_al                              # noqa: E402
from rapor import kod_coz, rapor                                  # noqa: E402
from zengin_kayit import ZenginKayit                              # noqa: E402

KURAL = (BU.parent / "cekirdek" / "ornekler" / "fuar.json").read_bytes()
GUN = datetime(2026, 12, 25, 14, 0, 0, tzinfo=timezone(timedelta(hours=3)))


def senaryo(klasor: Path) -> list[dict]:
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / "olaylar.jsonl"
    yol.unlink(missing_ok=True)
    (klasor / "kurallar.json").write_bytes(KURAL)
    muhurler = []
    m = Motor.metinden(KURAL, ortak.PROFIL)
    r = ortak.Sanal(m, x=1.5, y=6.5)
    r.saat0 = GUN.replace(tzinfo=None)
    ek = 0.0                                        # program kapalıyken geçen süre
    oturum = {"robot": "Stand robotu 1", "model": "Benzetim robotu", "yazilim": "robot-siniri 0.2 (benzetim)",
              "kural_ozet": m.kural_ozeti, "onaylayan": "stand sorumlusu", "ornek": True}
    kayit = ZenginKayit(yol, oturum, duvar=lambda: GUN + timedelta(seconds=r.t + ek))

    def git(hedef, sure, insan=None, hiz=0.8, kac=None):
        """hedefe sürer; komutu veren kumanda sınırları bilmez."""
        son = r.t + sure
        while r.t < son:
            ins = insan(r.t) if insan else []
            r.insanlar = tuple(ins)
            if hedef is None:
                v = w = 0.0
            else:
                a = math.atan2(hedef[1] - r.y, hedef[0] - r.x) - r.yon
                a = math.atan2(math.sin(a), math.cos(a))
                u = math.dist(hedef, (r.x, r.y))
                if kac is None and u < 0.25:
                    return
                w = max(-0.9, min(0.9, 1.6 * a))
                v = hiz if abs(a) < 0.5 else 0.0
            d, t = r.durum(), r.t
            k = r.adim(v, 0.0, w)
            kayit.ekle(t, ortak.Komut(v, 0.0, w), k, (d.x, d.y), durum=d)

    git((6.5, 6.5), 14)                             # serbest gezinti, hız kuralı kısar
    git((8.5, 4.5), 10)
    git((1.5, 1.0), 22, kac=1)                      # kumanda mutfağa sürer, katman durdurur
    muhurler.append(muhur_al(yol) | {"saat": (GUN + timedelta(seconds=r.t)).isoformat(timespec="seconds")})
    git((7.5, 5.5), 7)
    t0 = r.t                                        # bir ziyaretçi robota doğru yürür
    yon = math.atan2(5.5 - r.y, 7.5 - r.x)
    bx, by = r.x + 6.0 * math.cos(yon), r.y + 6.0 * math.sin(yon)

    def ziyaretci(t):
        g = min(2.9, 0.8 * (t - t0)) if t < t0 + 13 else max(0.0, 2.9 - 0.9 * (t - t0 - 13))
        return [Insan(bx - g * math.cos(yon), by - g * math.sin(yon), 0.8)]
    git((7.5, 5.5), 9, ziyaretci, kac=1)
    kayit.olay("isaret", r.t)                       # görevli "olay oldu" düğmesine basar
    git((7.5, 5.5), 12, ziyaretci, kac=1)
    kayit.kapat()                                   # program çöker: kapanış satırı yok
    ek = 14.0
    r.v, r.w = [0.0, 0.0], 0.0
    kayit = ZenginKayit(yol, oturum, duvar=lambda: GUN + timedelta(seconds=r.t + ek))
    r.m = Motor.metinden(KURAL, ortak.PROFIL)
    r.kuyruk = [(-1.0, (0.0, 0.0, 0.0))]
    r.insanlar = ()
    git((5.5, 6.8), 10)
    r.kuyruk = [(r.t, (0.0, 0.0, 0.0))]
    git(None, 1.5)
    son, x = r.t + 5, r.x                           # komut yok; robot katmanın görmediği yoldan yürür
    from robot_siniri.motor import DUR, Karar
    while r.t < son:
        r.v = [0.0, 0.0]
        r.x += 0.02 * math.cos(2.8)
        r.y += 0.02 * math.sin(2.8)
        d = r.durum(vx=0.4)
        kayit.ekle(r.t, ortak.Komut(), Karar(DUR, 0.0, 0.0, 0.0, ("_sistem",), "Yeni komut gelmiyor"), (d.x, d.y), durum=d)
        r.t += 0.05
    kayit.olay("kapanis", r.t)
    kayit.kapat()
    muhurler.append(muhur_al(yol) | {"saat": (GUN + timedelta(seconds=r.t + ek)).isoformat(timespec="seconds")})
    (klasor / "muhurler.jsonl").write_text("".join(json.dumps(x) + "\n" for x in muhurler), encoding="utf-8")
    return muhurler


def main():
    k = BU / "ornek"
    muh = senaryo(k)
    ham = (k / "olaylar.jsonl").read_bytes()
    simdi = GUN + timedelta(hours=1)
    html, s = rapor(ham, KURAL, muh, simdi=simdi)
    (k / "ornek-rapor.html").write_text(html, encoding="utf-8")
    print("sağlam:", s["durum"], s["satir"], "satır,", s["bosluk"], "boşluk,", s["celiski"])
    # Oynanmış kopya: "dur" satırlarından ikisi silinir, olay işaretinin nedeni değiştirilir
    l = ham.splitlines(keepends=True)
    i = next(j for j, x in enumerate(l) if b'"isaret"' in x)
    l[i] = l[i].replace("İnsan ".encode(), "İnsan 9".encode(), 1)
    del l[i - 2:i]
    (k / "olaylar-oynanmis.jsonl").write_bytes(b"".join(l))
    html, s = rapor(b"".join(l), KURAL, muh, dosya_adi="olaylar-oynanmis.jsonl", simdi=simdi)
    (k / "ornek-rapor-oynanmis.html").write_text(html, encoding="utf-8")
    print("oynanmış:", s["durum"], [x[:2] for x in s["sorunlar"]], s["muhur"]["sorunlar"])
    assert kod_coz(kisa_kod(muh[-1]))["satir"] == muh[-1]["satir"]


if __name__ == "__main__":
    main()
