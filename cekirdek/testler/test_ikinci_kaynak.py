"""Yarım konum hataları ve bağımsız ikinci konum kaynağı."""
import json
import math
import random
import time
import warnings
from dataclasses import replace
from datetime import datetime

import pytest
from ortak import *
from robot_siniri import Gecit, IkinciKonum, Kayit
from robot_siniri.baglanti.temel import RobotBaglantisi


def surus(m, boz=lambda i, d: d, ikinci=lambda i, d: (d.t, d.x, d.y, d.yon), komut=lambda i: (0.6, 0, 0), n=160, x=5.0, y=4.0):
    """boz birinci kaynağı, ikinci ikincisini (gerçek durumdan) üretir."""
    s, k = Sanal(m, x, y), []
    for i in range(n):
        g = s.durum()
        q = ikinci(i, g)
        k.append(s.adim(*komut(i), durum=replace(boz(i, g), ikinci=q and IkinciKonum(*q))))
    return s, k


def kenar(s):
    return min(min(x, 10 - x, y, 8 - y) for _, x, y, _ in s.iz) - 0.4


@pytest.mark.parametrize("tohum", range(12))
def test_titreyerek_donan_konum(tohum):
    """0.5.0'da 3 cm titreme, donmuş konumu ilerliyor gösteriyordu."""
    r = random.Random(tohum)
    don = {}

    def boz(i, d):
        if i < 10:
            return d
        o = don.setdefault("d", d)
        return replace(o, t=d.t, saat=d.saat, x=o.x + r.gauss(0, .03), y=o.y + r.gauss(0, .03), vx=0.0, vy=0.0, wz=0.0)
    s, _ = surus(motor(), boz, lambda i, d: None, x=r.uniform(7.5, 9), y=r.uniform(1, 7))
    assert kenar(s) >= 0


@pytest.mark.parametrize("tohum", range(12))
def test_tek_eksen_donmasi(tohum):
    """Öbür eksende ilerleyen robot, donan eksendeki kör yolu silmemeli."""
    r = random.Random(tohum)
    x0, yan, par = r.uniform(7.5, 9), r.uniform(.3, .8), r.randint(8, 20)
    s, _ = surus(motor(), lambda i, d: replace(d, x=x0), lambda i, d: None,
                 lambda i: (0.4, yan, 0) if i // par % 2 else (0.3, -yan / 2, 0), 240, x=x0, y=1.0)
    assert kenar(s) >= 0


def test_ikinci_kaynak_uyusunca_karar_degismez():
    a, _ = surus(motor(), ikinci=lambda i, d: None)
    b, _ = surus(motor())
    assert b.x == pytest.approx(a.x, abs=0.01)


def test_odometri_kaysa_da_kilitlemez():
    """Metrede 3 cm kayan, yönü ağır ağır sapan ikinci kaynakla 60 s sürüş."""
    yol = []

    def odo(i, d):
        if yol:
            t, x, y, yon, qx, qy, qa = yol[-1]
            dx, dy, da = d.x - x, d.y - y, d.yon - yon
            k = qa - yon
            yol.append((d.t, d.x, d.y, d.yon, qx + 1.03 * (math.cos(k) * dx - math.sin(k) * dy),
                        qy + 1.03 * (math.sin(k) * dx + math.cos(k) * dy), qa + da + 0.01 * math.hypot(dx, dy)))
        else:
            yol.append((d.t, d.x, d.y, d.yon, d.x, d.y, d.yon))
        return d.t, *yol[-1][4:]
    m = motor()
    surus(m, ikinci=odo, komut=lambda i: (0.6, 0, 0.5), n=1200)
    assert m._ikinci.kilit is None and m._konum.kilit is None
    assert math.hypot(yol[-1][4] - yol[-1][1], yol[-1][5] - yol[-1][2]) > 0.1        # ham odometri gerçekten kaymış


@pytest.mark.parametrize("boz", [
    lambda i, d: replace(d, x=d.x - 0.45),                       # baştan kaymış
    lambda i, d: replace(d, yon=d.yon + math.radians(25)),       # yön yanlış
    lambda i, d: replace(d, x=d.x - 0.01 * i),                   # yavaşça kayıyor
])
def test_ayrisinca_durur_ve_onay_ister(boz):
    m = motor()
    s, k = surus(m, boz, n=100)
    assert k[-1].karar == "dur" and "onayla" in k[-1].neden and "birbirini tutmuyor" in k[-1].neden
    assert kenar(s) >= 0
    m.konumu_onayla()
    assert m._ikinci.kilit is None


def test_gec_gelen_konum_ikinci_kaynakla_gecirmez():
    gec = []

    def boz(i, d):
        gec.append(d)
        return replace(gec[max(0, i - 10)], t=d.t, saat=d.saat)
    s, _ = surus(motor(), boz, x=6.0, komut=lambda i: (0.9, 0, 0))
    assert kenar(s) >= 0


def test_payin_altinda_kalan_kayma_da_korunur():
    """20 cm kayma kilit için az, ama ikinci kaynağın gösterdiği yer de ayrıca korunur."""
    m = motor()
    s, _ = surus(m, lambda i, d: replace(d, x=d.x - 0.2), x=8.5, n=100)
    assert m._ikinci.kilit is None and kenar(s) >= 0


def test_ikinci_kaynak_kesilince_durur():
    _, k = surus(motor(), ikinci=lambda i, d: (d.t, d.x, d.y, d.yon) if i < 20 else None, n=40)
    assert k[10].karar == "gecir" and k[-1].karar == "dur" and "İkinci" in k[-1].neden


@pytest.mark.parametrize("q", [(math.nan, 5, 4, 0), (0.0, math.nan, 4, 0), (0.0, 5, 4, math.inf), (-1.0, 5, 4, 0), (1.0, 5, 4, 0), (None, 5, 4, 0)])
def test_bozuk_eski_gelecek_ikinci_veri(q):
    _, k = surus(motor(), ikinci=lambda i, d: q, n=1)
    assert k[0].karar == "dur" and "İkinci" in k[0].neden


def test_gerekliyse_ikincisiz_kalkmaz():
    _, k = surus(motor(profil=RobotProfili(ikinci_gerekli=True)), ikinci=lambda i, d: None, n=5)
    assert {z.karar for z in k} == {"dur"}


def test_onay_ikinciyi_birinciye_esitler():
    """Kilitten sonra insan haritadaki yeri doğrularsa robot yeniden yürüyebilmeli."""
    m = motor()
    s = Sanal(m, 3.0, 4.0)
    kay = 0.6                                                    # ikinci kaynak yanlış yerden başlamış
    for i in range(5):
        z = s.adim(0.5, durum=replace(s.durum(), ikinci=IkinciKonum(s.t, s.x + kay, s.y, s.yon)))
    assert z.karar == "dur"
    m.konumu_onayla()
    for i in range(60):
        z = s.adim(0.5, durum=replace(s.durum(), ikinci=IkinciKonum(s.t, s.x + kay, s.y, s.yon)))
    assert z.karar == "gecir" and s.x > 3.5


def test_tek_kaynak_acilista_ve_kayitta_yazar(tmp_path):
    class R(RobotBaglantisi):
        zaman_asimi = 0.1
        def durum_oku(self, simdi): return Durum(time.monotonic(), 5, 4, 0, 0, 0, 0, saat=datetime.now())
        def uygula(self, vx, vy, wz, eklemler): pass
        def dur(self): pass
    kayit = Kayit(tmp_path / "k.jsonl")
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        g = Gecit(motor(), R(), kayit)
        g.baslat()
        time.sleep(0.3)
        g.bitir()
    assert any("Tek konum" in str(q.message) for q in w)
    satir = [json.loads(s) for s in (tmp_path / "k.jsonl").read_text(encoding="utf-8").splitlines()]
    assert any(s.get("sensor", {}).get("konum_kaynagi") == 1 for s in satir)


def test_sirasi_karisan_ikinci_olcum_yolu_iki_kez_saymaz():
    gec = []

    def ikinci(i, d):
        gec.append((d.t, d.x, d.y, d.yon))
        return gec[i - 2] if i % 3 == 2 else gec[i]
    m = motor()
    surus(m, ikinci=ikinci, n=100, x=2.0)
    assert m._ikinci.fark < 0.02 and m._ikinci.kilit is None


def test_durum_alanlarinin_sirasi_degismez():
    """Başka parçalar (uygulama karşılaştırması) Durum'u sırayla dolduruyor; yeni alan yalnız sona eklenir."""
    from robot_siniri import Durum as D
    assert list(D.__dataclass_fields__)[:15] == ["t", "x", "y", "yon", "vx", "vy", "wz", "insanlar", "insan_t", "saat",
                                                     "eklemler", "eklem_t", "ikinci", "insan_neden", "ikinci_bekleniyor"]
