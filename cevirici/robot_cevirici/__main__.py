"""Örnek:  python -m robot_cevirici --kurallar kurallar.json --hedef nav2 --cikis cikti --harita harita.yaml

Çıkış kodu: 0 = her kural aynen taşındı, 3 = zayıflayan ya da kaybolan kural var, 2 = çeviri yapılmadı.
"""
import argparse
import json
import sys
from pathlib import Path

from . import markalar, nav2, rmf, spot, temi, valetudo, vda5050
from .ortak import CeviriHatasi, KuralHatasi, RobotProfili, Yerlesim, kurallari_yukle

VAR = ("nav2", "vda5050", "rmf", "valetudo", "temi", "spot")


def _json(y):
    return json.loads(Path(y).read_text(encoding="utf-8")) if y else None


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="robot_cevirici", description="Tek kural dosyasını robotun kendi ayarına çevirir.")
    a.add_argument("--kurallar")
    a.add_argument("--hedef", help=f"{', '.join(VAR)} ya da --liste'deki bir marka")
    a.add_argument("--cikis", help="yeni dosyaların yazılacağı klasör")
    a.add_argument("--liste", action="store_true", help="marka tablosunu göster")
    a.add_argument("--yerlesim", nargs=3, type=float, metavar=("X", "Y", "DERECE"), help="mekanın (0,0) köşesi robot haritasında nerede")
    a.add_argument("--iki-nokta", nargs=8, type=float, metavar=("MX1", "MY1", "HX1", "HY1", "MX2", "MY2", "HX2", "HY2"),
                   help="iki noktanın önce mekandaki, sonra robot haritasındaki yeri")
    a.add_argument("--yaricap", type=float, default=0.40)
    a.add_argument("--azami-hiz", type=float, default=1.0)
    a.add_argument("--fren", type=float, default=0.8)
    a.add_argument("--yanal", action="store_true", help="robot yana da gidebiliyor")
    a.add_argument("--harita", help="nav2, vda5050: Nav2 harita YAML dosyası")
    a.add_argument("--yol", help="rmf: yol (nav graph) dosyası")
    a.add_argument("--kat")
    a.add_argument("--filo", default="filo")
    a.add_argument("--factsheet", help="vda5050: robotun factsheet dosyası")
    a.add_argument("--mevcut", help="valetudo: robottaki mevcut liste (GET cevabı)")
    a.add_argument("--sarj", nargs=2, type=float, help="valetudo: şarj yeri, cm")
    n = a.parse_args(argv)
    if n.liste:
        print(markalar.tablo())
        return 0
    if not (n.kurallar and n.hedef):
        a.error("--kurallar ve --hedef gerekli")
    try:
        ks = kurallari_yukle(n.kurallar)
        birim = {"olcek": 100.0, "y_asagi": True} if n.hedef == "valetudo" else {}
        if n.iki_nokta:
            p = n.iki_nokta
            yer = Yerlesim.iki_noktadan(p[0:2], p[2:4], p[4:6], p[6:8], **birim)
        elif n.yerlesim:
            yer = Yerlesim(*n.yerlesim, **birim)
        elif n.hedef in VAR:
            raise CeviriHatasi("mekanın robot haritasındaki yeri verilmedi (--iki-nokta ya da --yerlesim). "
                               "Yanlış yerde duran sınır, olmayan sınırdan kötüdür")
        else:
            yer = None
        profil = RobotProfili(yaricap=n.yaricap, azami_hiz=n.azami_hiz, fren=n.fren)
        sinir = nav2.harita_sinirlari(n.harita) if n.harita else None
        if n.hedef == "nav2":
            s = nav2.cevir(ks, yer, profil, harita=sinir, yanal=n.yanal)
        elif n.hedef == "vda5050":
            s = vda5050.cevir(ks, yer, harita=sinir, factsheet=_json(n.factsheet))
        elif n.hedef == "rmf":
            import yaml
            if not n.yol:
                raise CeviriHatasi("--yol gerekli")
            s = rmf.cevir(ks, yaml.safe_load(Path(n.yol).read_text(encoding="utf-8")), yer, profil, n.filo, n.kat)
        elif n.hedef == "valetudo":
            s = valetudo.cevir(ks, yer, _json(n.mevcut), sarj=n.sarj)
        elif n.hedef == "temi":
            s = temi.cevir(ks, yer)
        elif n.hedef == "spot":
            s = spot.cevir(ks, yer)
        else:
            s = markalar.cevir(ks, n.hedef)
    except (CeviriHatasi, KuralHatasi, OSError, KeyError, IndexError, TypeError, AttributeError, ValueError) as h:
        print(f"ÇEVİRİ YAPILMADI: {h}", file=sys.stderr)
        return 2
    print(s.metin())
    if n.cikis:
        c = Path(n.cikis)
        c.mkdir(parents=True, exist_ok=True)
        for ad, veri in s.dosyalar.items():
            (c / ad).write_bytes(veri)
        (c / "KAYIPLAR.txt").write_text(s.metin(), encoding="utf-8")
        print(f"Dosyalar: {c}")
    return 0 if s.eksiksiz else 3


if __name__ == "__main__":
    sys.exit(main())
