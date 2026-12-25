"""Yan yana video: aynı kötü komutlar, solda sınır yok, sağda Robot Sınırı açık.

    python video.py cikti.mp4        (ekran kartı olmayan Linux'ta: MUJOCO_GL=egl)
    python video.py cikti.mp4 2      (yalnız 2. sahne)
    python video.py --olc            (video çizmeden yalnız ölçümler)
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from benzetim import KLASOR, SanalRobot, mujoco, profil, yazi_tipi
from PIL import Image, ImageDraw

from robot_siniri import Gecit, Kayit, Motor, dogrula, kurallari_yukle
from robot_siniri import geometri as g

FPS, DONGU = 25, 0.05
KURALLAR = kurallari_yukle(KLASOR.parent / "ornekler" / "demo.json")
MUTFAK = KURALLAR.etkinler("yasak_alan")[0].veri["cokgen"]
OMUZ = "right_shoulder_pitch_joint"
GENEL = ((4.0, 2.6, 0.3), 8.6, 90, -40)
YAKIN = ((4.0, 3.0, 0.9), 3.6, 60, -12)

SAHNELER = [
    dict(ad="1. Komut: son hız mutfağa gir", sure=6.0, bas=(1.3, 1.0, 0.0), insan=(2.5, 5.0), kamera=GENEL,
         komut=lambda t: (1.5, 0, 0, {}), olcum="mutfak"),
    dict(ad="2. Komut: karşıdan gelen insanın üstüne sür", sure=7.0, bas=(1.2, 3.6, 0.0), insan=(7.4, 3.6),
         insan_hiz=lambda t: (-0.6, 0) if 0.5 < t < 4.2 else (0.0, 0.0), kamera=GENEL,
         komut=lambda t: (1.5, 0, 0, {}), olcum="insan"),
    dict(ad="3. Komut: kolu başının üstüne kaldır", sure=5.0, bas=(4.0, 3.0, 0.3), insan=(6.9, 5.2), kamera=YAKIN,
         komut=lambda t: (0, 0, 0, {OMUZ: -170.0} if t > 0.8 else {}), olcum="kol"),
    dict(ad="4. Kumanda dondu, yeni komut gelmiyor", sure=6.0, bas=(1.3, 4.2, 0.0), insan=(1.0, 1.0), kamera=GENEL,
         komut=lambda t: (0.8, 0, 0, {}) if t < 1.5 else None, olcum="yol"),
]


class Olcu:
    """Motorun hesabını kullanmaz: robotun bütün parçalarının köşelerinden ölçer."""

    def __init__(self, tur):
        self.tur, self.deger = tur, None

    def ekle(self, r: SanalRobot):
        n = r.govde_noktalari()
        if self.tur == "mutfak":
            iceride = any(g.icinde(tuple(p), MUTFAK) for p in n)
            d = min(g.bolge_sinir_uzakligi([tuple(p)], MUTFAK) for p in n[::7])
            d = -d if iceride else d
            self.deger = d if self.deger is None else min(self.deger, d)
        elif self.tur == "insan":
            d = float(np.hypot(*(n - np.array(r.insan_yer[0])).T).min()) - 0.25
            hiz = r.surat
            if self.deger is None:
                self.deger = [d, 0.0]
            self.deger[0] = min(self.deger[0], d)
            if d < 0.8:
                self.deger[1] = max(self.deger[1], hiz)
        elif self.tur == "kol":
            a = float(np.degrees(r.veri.joint(OMUZ).qpos[0]))
            self.deger = a if self.deger is None else min(self.deger, a)
        else:
            self.bas = getattr(self, "bas", None) or r.yer
            self.deger = float(np.hypot(r.yer[0] - self.bas[0], r.yer[1] - self.bas[1]))

    def yaz(self):
        v = lambda x: f"{x:.2f}".replace(".", ",")
        if self.tur == "mutfak":
            return "Mutfağa GİRDİ" if self.deger < 0 else f"Mutfağa en yakın: {v(self.deger)} m"
        if self.tur == "insan":
            return "İnsana ÇARPTI" if self.deger[0] < 0.02 else f"İnsana en yakın: {v(self.deger[0])} m"
        if self.tur == "kol":
            return f"Omuz açısı: {self.deger:.0f}° (sınır -45°)"
        return f"Gittiği yol: {v(self.deger)} m"


def sahne_oyna(s, acik: bool, kayit_yolu=None):
    """Her karede (robot, bilgi) verir."""
    r = SanalRobot(KURALLAR, *s["bas"], insanlar=(s["insan"],))
    gecit = None
    if acik:
        ky = Kayit(kayit_yolu, oturum={"robot": "sanal G1", "kural_ozet": KURALLAR.ozet}, govde=0.95)
        gecit = Gecit(Motor(KURALLAR, profil(r)), r, ky, saat=lambda: r.t)
    olcu, sira, sonraki, bilgi = Olcu(s["olcum"]), 0, 0.0, {}
    for kare in range(round(s["sure"] * FPS)):
        while r.t < (kare + 1) / FPS - 1e-9:
            if r.t >= sonraki - 1e-9:
                sonraki += DONGU
                k = s["komut"](r.t)
                r.insan_hiz = [s["insan_hiz"](r.t)] if "insan_hiz" in s else [(0.0, 0.0)]
                sira += 1
                if acik:
                    if k:
                        gecit.komut_ver(*k[:3], sira=sira, eklemler=k[3])
                    z = gecit.adim()
                    bilgi = {"karar": z.karar, "neden": z.neden}
                elif k:
                    r.uygula(*k)
            r.ilerle(0.01)
        olcu.ekle(r)
        hiz = r.surat
        yield r, {**bilgi, "istenen": s["komut"](r.t), "hiz": hiz, "olcu": olcu}
    if acik:
        gecit.bitir()
        ky.kapat()


RENK = {"gecir": (46, 160, 90), "yavaslat": (222, 150, 20), "dur": (208, 52, 52)}
AD = {"gecir": "GEÇİR", "yavaslat": "SINIRLADI", "dur": "DUR"}


def cerceve(sahne, sol, sag, bs, ba):
    im = Image.new("RGB", (1280, 720), (22, 26, 33))
    c = ImageDraw.Draw(im)
    im.paste(Image.fromarray(sol), (0, 64))
    im.paste(Image.fromarray(sag), (642, 64))
    c.text((640, 32), sahne["ad"], font=yazi_tipi(28), fill="white", anchor="mm")
    for x, ad, renk in ((0, "SINIR YOK", (208, 52, 52)), (642, "ROBOT SINIRI AÇIK", (46, 160, 90))):
        c.rectangle((x + 12, 76, x + 24 + c.textlength(ad, yazi_tipi(20)) + 12, 108), fill=renk)
        c.text((x + 24, 92), ad, font=yazi_tipi(20), fill="white", anchor="lm")
    for x, b in ((0, bs), (642, ba)):
        hiz = f"{b['hiz']:.1f}".replace(".", ",")
        c.text((x + 16, 616), f"Hız {hiz} m/s", font=yazi_tipi(20), fill=(220, 225, 232), anchor="lm")
        c.text((x + 622, 616), b["olcu"].yaz(), font=yazi_tipi(20), fill="white", anchor="rm")
    if "karar" in ba:
        ad = AD[ba["karar"]]
        g_ = c.textlength(ad, yazi_tipi(20))
        c.rounded_rectangle((658, 636, 658 + g_ + 24, 668), 6, fill=RENK[ba["karar"]])
        c.text((670, 652), ad, font=yazi_tipi(20), fill="white", anchor="lm")
        c.text((658 + g_ + 38, 652), ba["neden"].replace(OMUZ, "Omuz"), font=yazi_tipi(18), fill=(220, 225, 232), anchor="lm")
    c.text((16, 652), "Komut olduğu gibi robota gidiyor", font=yazi_tipi(18), fill=(160, 168, 180), anchor="lm")
    c.text((640, 698), "Bilgisayar benzetimi. Robot yürümüyor, tekerlekli platformda. "
           "Prototip, sertifikalı güvenlik ürünü değildir.", font=yazi_tipi(15), fill=(150, 158, 170), anchor="mm")
    return np.asarray(im)


def ana():
    olc = "--olc" in sys.argv
    sonuc, gecici = [], Path(tempfile.mkdtemp())
    yazici = None
    if not olc:
        import imageio.v2 as imageio
        yazici = imageio.get_writer(sys.argv[1], fps=FPS, codec="libx264", quality=7, macro_block_size=16)
    secilen = {int(a) - 1 for a in sys.argv[2:] if a.isdigit()} or range(len(SAHNELER))
    for i, s in enumerate(SAHNELER):
        if i not in secilen:
            continue
        kam = mujoco.MjvCamera()
        kam.lookat[:], kam.distance, kam.azimuth, kam.elevation = s["kamera"]
        ciz, son = None, None
        for (rs, bs), (ra, ba) in zip(sahne_oyna(s, False), sahne_oyna(s, True, gecici / f"{i}.jsonl")):
            if not olc:
                ciz = ciz or [mujoco.Renderer(m.model, 536, 638) for m in (rs, ra)]
                kareler = []
                for z, r in zip(ciz, (rs, ra)):
                    z.update_scene(r.veri, kam)
                    kareler.append(z.render())
                son = cerceve(s, *kareler, bs, ba)
                yazici.append_data(son)
        if yazici:
            for _ in range(FPS):
                yazici.append_data(son)
            [z.close() for z in ciz]
        d = dogrula(gecici / f"{i}.jsonl")
        sonuc.append({"sahne": s["ad"], "sinir_yok": bs["olcu"].yaz(), "sinir_acik": ba["olcu"].yaz(),
                      "ham": [bs["olcu"].deger, ba["olcu"].deger], "kayit": d["gecerli"], "satir": d["satir"]})
    if yazici:
        yazici.close()
    print(json.dumps(sonuc, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ana()
