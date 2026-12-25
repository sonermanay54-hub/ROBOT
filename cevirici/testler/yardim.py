import json
import math
import random
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from robot_cevirici.ortak import kurallari_coz  # noqa: E402
from robot_siniri import geometri as g  # noqa: E402

ACI, YARICAPLAR = 240, (0, .2, .4, .6, .8, .9, .97, .9999)
VERI = Path(__file__).parent / "veri"


def dosya(*kurallar, G=10.0, D=8.0):
    ks = []
    for i, k in enumerate(kurallar):
        ks.append({"id": f"k{i}", "ad": f"kural {i}", "etkin": True, **k})
    return kurallari_coz(json.dumps({"surum": "0.1", "mekan": {"ad": "deneme", "genislik": G, "derinlik": D}, "kurallar": ks}))


def yasak(*c, **e):
    return {"tur": "yasak_alan", "cokgen": [list(p) for p in c], **e}


def izinli(*c, **e):
    return {"tur": "izinli_alan", "cokgen": [list(p) for p in c], **e}


def hiz(v):
    return {"tur": "hiz_siniri", "azami_hiz": v}


def kutu(a, b, c, d):
    return (a, b), (c, b), (c, d), (a, d)


def rastgele_cokgen(r: random.Random, x, y, buyuk):
    """Merkez çevresinde açıya göre sıralı köşeler: kendini kesmez, içbükey olabilir."""
    n = r.randint(3, 8)
    ac = sorted(r.uniform(0, 2 * math.pi) for _ in range(n))
    c = [(round(x + r.uniform(.3, 1) * buyuk * math.cos(a), 3), round(y + r.uniform(.3, 1) * buyuk * math.sin(a), 3)) for a in ac]
    return c if g.basit_mi(c) and g.alan(c) > 0.01 else rastgele_cokgen(r, x, y, buyuk)


def rastgele_kurallar(r):
    k = [yasak(*rastgele_cokgen(r, r.uniform(0, 10), r.uniform(0, 8), r.uniform(.1, 2))) for _ in range(r.randint(0, 3))]
    k += [izinli(*rastgele_cokgen(r, r.uniform(3, 7), r.uniform(3, 5), r.uniform(3, 6))) for _ in range(r.randint(0, 2))]
    return dosya(*k)


def dogru_mu(ks, p, yari, birlesim=False):
    """Bağımsız hakem: robot gövdesi (daire) p'de dururken sabit alan kurallarına uyuyor mu?"""
    def ic(c):
        return g.icinde(p, c) and min(g.nokta_dogru_uzakligi(p, a, b) for a, b in g.kenarlar(c)) >= yari
    if not ic(kutu(0, 0, ks.genislik, ks.derinlik)):
        return False
    iz = [k.veri["cokgen"] for k in ks.etkinler("izinli_alan")]
    if iz and not birlesim and not any(map(ic, iz)):
        return False
    if iz and birlesim:      # çevredeki noktaların her biri herhangi bir izinli alanda olsun
        for i in range(ACI):
            for o in YARICAPLAR:
                q = (p[0] + o * yari * math.cos(i * 2 * math.pi / ACI), p[1] + o * yari * math.sin(i * 2 * math.pi / ACI))
                if not any(g.icinde(q, c) for c in iz):
                    return False
    return all(not g.icinde(p, k.veri["cokgen"]) and
               min(g.nokta_dogru_uzakligi(p, a, b) for a, b in g.kenarlar(k.veri["cokgen"])) >= yari
               for k in ks.etkinler("yasak_alan"))
