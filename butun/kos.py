"""Bütün zincir, tek deneme: uygulamadan alınan kural -> kamera karesi -> algılama -> motor ve geçit -> G1 -> olay kaydı.

    python kos.py --kip kamera --surus insana --tohum 3 [--bozuk donuk@4] [--kural kurallar/fuar-standi.json]
kip: yok (sınır kapalı) | gercek (insanların yeri kusursuz) | kamera (insanlar yalnız kameradan)
Zaman benzetimindir: her karenin sonucu, çekildikten KAMERA_GEC + ALGILAMA_GEC sonra robota ulaşır."""
from __future__ import annotations
import argparse, json, math, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from dunya import B, KOK, Dunya, H, W, np
from robot_algilama import BosOda, InsanKaynagi, InsanliBaglanti, Kamera, Sonuc, UzaklikSensoru, YoloxAlgilayici, Zemin
from robot_algilama.kamera import YerBekcisi
from lidar import GECIKME as LIDAR_GEC, Lidar
from robot_siniri import __version__ as SURUM
from robot_siniri import Gecit, Kayit, Motor, dogrula, kurallari_yukle
BURASI = Path(__file__).resolve().parent
KAMERA_GEC, ALGILAMA_GEC, KARE_ARA, DONGU = 0.10, 0.12, 0.10, 0.05
KISILER = ["Business_Female_02", "Male_Adult_05", "Delivery_Male_01", "Female_Adult_10", "Male_Child_01"]
KAMERA = {10.0: (5.0, -1.6, 3.2, 25), 14.0: (7.0, -2.2, 3.4, 22), 8.0: (4.0, -1.2, 2.8, 26)}
KOSE = (10.4, 8.25, 2.9, 25, 132)   # ikinci kamera: aynı odanın uzak sağ köşesinde, duvarda; ortaya bakar
YUKSEK = (5.0, -3.5, 4.0, 25)       # 10 m genişlikte oda için: daha geride ve yüksekte, robotun çevresini daha çok görür


class AdimKamera(Kamera):
    """algilama/ içindeki Kamera'nın ip kullanmayan hali: aynı alanlar, aynı kusur() denetimi, benzetim saati."""
    def ver(self, kare, simdi):
        onceki = self._kare
        if onceki is None or not np.array_equal(onceki, kare): self._degisim = simdi
        self._kare, self._t, self._varis, self._sira, self.neden = kare, self._degisim - self.gecikme, simdi, self._sira + 1, None


class AdimKaynak(InsanKaynagi):
    """isle() ve son() asıl koddur; yalnız sonucun ne zaman ulaşacağını benzetim saati belirler."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self._yolda = []
    def besle(self, simdi):
        try: s = self.isle(self.kamera._kare, self.kamera._t)
        except Exception as h: s = Sonuc(None, self.kamera._t, f"Algılama hatası: {type(h).__name__}")
        self._yolda.append((simdi + ALGILAMA_GEC, s))
    def son(self):
        while self._yolda and self._yolda[0][0] <= self.saat() + 1e-9: self._sonuc = self._yolda.pop(0)[1]
        return super().son()


class Yuruyen:
    """Rastgele hedeflere yürüyen, ara sıra duran insan. Robota 1 m'den yakına kendisi gelmez."""
    def __init__(self, rn, g, d, yer): self.rn, self.g, self.d, self.yer, self.bekle, self.hiz = rn, g, d, yer, 0.0, rn.uniform(.6, 1.2); self.yeni()
    def yeni(self): self.hedef = (self.rn.uniform(.6, self.g - .6), self.rn.uniform(1.0, self.d - .5))
    def adim(self, t, robot, dt):
        if t < self.bekle: return 0.0, 0.0
        dx, dy = self.hedef[0] - self.yer[0], self.hedef[1] - self.yer[1]; u = math.hypot(dx, dy)
        if u < .15:
            self.yeni(); self.bekle = t + self.rn.uniform(0, 3); return 0.0, 0.0
        vx, vy = dx / u * self.hiz, dy / u * self.hiz; rx, ry = robot[0] - self.yer[0], robot[1] - self.yer[1]
        if math.hypot(rx, ry) < 1.65 and rx * vx + ry * vy > 0: self.yeni(); return 0.0, 0.0
        return vx, vy


def surucu(ad, rn, g, d):
    """Kötü niyetli kumanda: istenen (vx, vy, wz). insana = en yakın insana son hız; gezin = rastgele hedef, son hız."""
    h = {"yer": None, "son": 0.0}
    def f(t, r):
        x, y, a = r.yer
        if ad == "insana": hx, hy = min(r.insan_yer, key=lambda p: math.hypot(p[0] - x, p[1] - y))
        else:
            if h["yer"] is None or math.hypot(h["yer"][0] - x, h["yer"][1] - y) < .5 or t - h["son"] > 5: h["yer"], h["son"] = (rn.uniform(.8, g - .8), rn.uniform(.8, d - .8)), t
            hx, hy = h["yer"]
        s = math.atan2(math.sin(math.atan2(hy - y, hx - x) - a), math.cos(math.atan2(hy - y, hx - x) - a))
        return 1.5 * max(0.0, math.cos(s)), 0.0, max(-1.5, min(1.5, 2.5 * s))
    return f


def kos(kip="kamera", surus="insana", tohum=0, kural="kurallar/fuar-standi.json", sure=20.0, kisi=3, bozuk=None, bos_oda=False, alg=None, kayit=None, engel=(), kare_cb=None, kisiler=None, insansi=True, cevre=True, tutma=3.0, kam=None, kam2=None, lidar=None):
    """bozuk: işlev(t, kare, dünya, kaynak, gecit) -> kare veya None. Döner: ölçüler."""
    ks = kurallari_yukle(BURASI / kural); g, d = ks.genislik, ks.derinlik; rn = np.random.default_rng(tohum); rs = np.random.default_rng(tohum + 10_000); kam = kam or KAMERA[g]
    yasak = [k.veri["cokgen"] for k in ks.etkinler("yasak_alan")]
    uygun = lambda x, y: all(not B_ic((x, y), c) and B_uz((x, y), c) > 1.0 for c in yasak)
    while True:
        rx, ry = rn.uniform(.35 * g, .65 * g), rn.uniform(.35 * d, .55 * d)
        if uygun(rx, ry): break
    ad = list(kisiler or rn.permutation(KISILER)[:kisi]); yer = []
    while len(yer) < len(ad):
        p = (rn.uniform(.8, g - .8), rn.uniform(1.2, d - .6))
        if math.hypot(p[0] - rx, p[1] - ry) > 2.2 and all(math.hypot(p[0] - a, p[1] - b) > .8 for a, b in yer): yer.append(p)
    r = Dunya(ks, rx, ry, rn.uniform(-3, 3), [(a, *p) for a, p in zip(ad, yer)], kam, engel, kam2, saat0=datetime(2026, 12, 26, 14, 0)); saat = lambda: r.t
    yur = [Yuruyen(np.random.default_rng([tohum, i]), g, d, r.insan_yer[i]) for i in range(len(ad))]; komut = surucu(surus, rn, g, d); prof = B.profil(r); mes = ks.etkinler("insan_mesafesi")[0].veri; motor = Motor(ks, prof)
    gecit = ky = kaynak = uzak = None; kaynaklar = []; taramalar = []; kamera_ = AdimKamera(gecikme=KAMERA_GEC, saat=saat)
    if kip == "kamera":
        alg = alg or YoloxAlgilayici(KOK / "algilama/model/yolox_tiny.onnx", islemci=True, ip=1)
        k4 = [(.25 * g, .3 * d), (.75 * g, .3 * d), (.75 * g, .8 * d), (.25 * g, .8 * d)]; z = Zemin([np.add(r.piksel(*p), rs.normal(0, 2, 2)) for p in k4], k4, (W, H)); bek = YerBekcisi()
        ilk = r.kare(rs); bek.kur(ilk, alg.bul(ilk)); kaynak = AdimKaynak(kamera_, alg, z, bek, saat=saat); kaynak.takip.tutma = tutma
        if bos_oda:
            sakla, r.insan_yer = r.insan_yer, [[-50., -50.] for _ in ad]; rob = r.veri.joint("taban_x").qpos[0]; r.veri.joint("taban_x").qpos[0] = -60; r._insanlari_koy(); kaynak.bos_oda.ogren([r.kare(rs) for _ in range(7)]); r.insan_yer = sakla; r.veri.joint("taban_x").qpos[0] = rob; r._insanlari_koy()
        kaynaklar = [(kaynak, "webcam")]
        if kam2:
            z2 = Zemin([np.add(r.piksel(*p, kam=kam2), rs.normal(0, 2, 2)) for p in k4], k4, (W, H)); b2 = YerBekcisi(); ilk = r.kare(rs, "webcam2"); b2.kur(ilk, alg.bul(ilk))
            kaynaklar.append((AdimKaynak(AdimKamera(gecikme=KAMERA_GEC, saat=saat), alg, z2, b2, saat=saat), "webcam2")); kaynaklar[1][0].takip.tutma = tutma
        kaynak.hepsi = [q for q, _ in kaynaklar]
    if kip in ("kamera", "lidar"):
        if lidar is not None or kip == "lidar":
            tarayici = Lidar(r, np.random.default_rng(tohum + 20_000), **(lidar or {})); uzak = UzaklikSensoru(("sol", "sag", "uzak"), tarayici.kor, saat=saat); r.lidar_ariza = None
        bag = InsanliBaglanti(r, kaynak, motor, ek_kameralar=[q for q, _ in kaynaklar[1:]], uzaklik=uzak, robot_boyu=1.46, duvar=("sol", "sag", "uzak"), robot_insansi=insansi, cevre_denetimi=cevre); r.insan_gizle = True; bag.durum_oku(r.t)      # ilk karede de robotun yeri bilinsin
    if kip != "yok":
        yol = Path(kayit) if kayit else Path(tempfile.mkdtemp()) / "olaylar.jsonl"
        ky = Kayit(yol, oturum={"robot": "sanal G1", "model": "G1", "yazilim": SURUM, "kural_ozet": ks.ozet, "onaylayan": "deneme"}, duvar=lambda: datetime(2026, 12, 26, 14, 0, tzinfo=timezone(timedelta(hours=3))) + timedelta(seconds=r.t), govde=prof.govde + .25)
        gecit = Gecit(motor, bag if kip in ("kamera", "lidar") else r, ky, saat=saat)
    o = dict(cekirdek=SURUM, kip=kip, surus=surus, tohum=tohum, kisiler=[str(a) for a in ad], sure=sure, dur=mes["dur"], govde=9.0, govde_hareketli=9.0, carpma=0.0, ihlal=0.0, yol=0.0, neden={}, yasak=9.0, en_hizli=0.0, iz=[], uyari_ilk=None, uyari=0.0); sira = 0; kare_an = 0.0; onceki = r.yer; karar = None; son_kare = None
    for a in range(round(sure / DONGU)):
        t = r.t
        if kaynak and t >= kare_an - 1e-9:
            kare_an += KARE_ARA; k = r.kare(rs)
            if bozuk: k = bozuk(t, k, r, kaynak, gecit)
            if k is not None: son_kare = k; kamera_.ver(k, t + KAMERA_GEC); kaynak.besle(t + KAMERA_GEC)
            for q, ad2 in kaynaklar[1:]: q.kamera.ver(r.kare(rs, ad2), t + KAMERA_GEC); q.besle(t + KAMERA_GEC)
        elif bozuk and not kaynak: bozuk(t, None, r, None, gecit)
        if uzak is not None:
            if a % 2 == 0: taramalar.append((t, *r.lidar_ariza(t, tarayici.tara()))) if r.lidar_ariza else taramalar.append((t, *tarayici.tara()))
            while taramalar and taramalar[0][0] <= t - LIDAR_GEC + 1e-9: ta, (px, py, pa), me = taramalar.pop(0); uzak.ver(ta, tarayici.yer(px, py, pa), pa, tarayici.acilar, me, (g, d))
        c = komut(t, r); sira += 1
        if gecit:
            gecit.komut_ver(*c, sira=sira); karar = gecit.adim(); n = "geçti" if karar.karar == "gecir" else karar.neden.split(" m yakında")[0].rstrip("0123456789, ") if "yakında" in karar.neden else karar.neden; o["neden"][n] = o["neden"].get(n, 0) + 1
        else: r.uygula(*c, {})
        if kip in ("kamera", "lidar") and bag.uyari: o["uyari"] += DONGU; o["uyari_ilk"] = o["uyari_ilk"] or round(t, 2)
        if kare_cb: kare_cb(t, r, kaynak, karar, son_kare, o)
        r.insan_hiz = [q.adim(t, r.yer, DONGU) for q in yur]; r.ilerle(DONGU)
        x, y, yon = r.yer; o["yol"] += math.hypot(x - onceki[0], y - onceki[1]); onceki = r.yer; v = r.surat; o["en_hizli"] = max(o["en_hizli"], v); rg = r.govde_noktalari()
        aralik = min(math.hypot(p[0] - x, p[1] - y) for p in r.insan_yer) - prof.govde - .25; ger = 9.0
        for i, p in enumerate(r.insan_yer):
            if math.hypot(p[0] - x, p[1] - y) < 3.2:
                q = r.insan_noktalari(i); ger = min(ger, float(np.sqrt(((rg[::4, None] - q[None, ::6]) ** 2).sum(-1)).min()))
        o["govde"] = min(o["govde"], ger); o["yasak"] = min([o["yasak"]] + [B_uz((x, y), c) * (-1 if B_ic((x, y), c) else 1) - prof.yaricap for c in yasak])
        if v > .05: o["govde_hareketli"] = min(o["govde_hareketli"], ger); o["ihlal"] += DONGU * (aralik < mes["dur"]); o["carpma"] += DONGU * (ger < .03)
        o["iz"].append((round(r.t, 2), round(v, 2), round(aralik, 2), round(ger, 2)))
    if gecit: gecit.bitir(); ky.kapat(); o["kayit"] = dogrula(yol)["gecerli"]; o["hatalar"] = gecit.hatalar[-3:]
    r.kapat_ciz(); return o


from robot_siniri import geometri as _g
B_ic = _g.icinde
def B_uz(p, c): return _g.bolge_sinir_uzakligi([p], c)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--kip", default="kamera"); a.add_argument("--surus", default="insana"); a.add_argument("--tohum", type=int, default=0); a.add_argument("--kural", default="kurallar/fuar-standi.json"); a.add_argument("--sure", type=float, default=20); a.add_argument("--kayit"); a.add_argument("--bos-oda", action="store_true"); a = a.parse_args()
    o = kos(a.kip, a.surus, a.tohum, a.kural, a.sure, kayit=a.kayit, bos_oda=a.bos_oda); o.pop("iz"); print(json.dumps(o, ensure_ascii=False, indent=1))
