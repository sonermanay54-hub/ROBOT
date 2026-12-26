"""Konum taze damgalı ama yanlışsa robot durmalı; sağlam robot boş yere durmamalı. Uçtan uca denemede bulundu."""
import math
import random
import threading
import time
import warnings
from dataclasses import replace

import pytest
from ortak import *
from robot_siniri import Gecit, Kayit, dogrula
from robot_siniri.baglanti.temel import RobotBaglantisi


def sur(m, n, vx=0.6, wz=0.0, boz=lambda i, d: d, x=2.0, **k):
    """n döngü sürer; motorun gördüğü durum boz() ile değiştirilir."""
    s = Sanal(m, x, 4.0, **k)
    kararlar = []
    for i in range(n):
        kararlar.append(s.adim(vx(i) if callable(vx) else vx, 0.0, wz(i) if callable(wz) else wz, durum=boz(i, s.durum())))
    return s, kararlar


@pytest.mark.parametrize("hiz_dogru", [True, False])
def test_donuk_konum_kilitler(hiz_dogru):
    m, don = motor(yasak([[6, 3], [8, 3], [8, 5], [6, 5]])), {}

    def boz(i, d):
        if i < 20:
            return d
        o = don.setdefault("d", d)
        d = replace(d, x=o.x, y=o.y, yon=o.yon)
        return d if hiz_dogru else replace(d, vx=0.0, vy=0.0, wz=0.0)
    s, k = sur(m, 200, boz=boz)
    assert "onayla" in k[-1].neden and k[-1].karar == "dur"
    assert s.x - don["d"].x < 1.2                    # yakalanana ve durana kadar gidilen yol
    assert s.x < 6 - 0.4


@pytest.mark.parametrize("hata", [-math.pi, -math.pi / 2, math.radians(30), math.pi / 3])
@pytest.mark.parametrize("hiz_donuk", [True, False])
def test_yanlis_yon_kilitler(hata, hiz_donuk):
    def boz(i, d):
        c, q = math.cos(hata), math.sin(hata)
        v = (c * d.vx + q * d.vy, -q * d.vx + c * d.vy) if hiz_donuk else (d.vx, d.vy)
        return replace(d, yon=d.yon + hata, vx=v[0], vy=v[1])
    s, k = sur(motor(w=20), 200, boz=boz)
    assert "onayla" in k[-1].neden and s.x - 2.0 < 2.5


@pytest.mark.parametrize("ad,vx,wz,ek", [
    ("duruyor", 0.0, 0.0, {}),
    ("yerinde doner", 0.0, lambda i: 0.8 if i % 80 < 40 else -0.8, {}),
    ("dur kalk", lambda i: 0.8 if i % 40 < 25 else 0.0, 0.0, {}),
    ("ileri geri", lambda i: 0.8 if i % 60 < 30 else -0.8, 0.0, {}),
    ("agir kalkar", 0.6, 0.0, {"hizlanma": 0.8}),
    ("viraj", 0.6, 0.5, {}),
])
def test_saglam_robot_kilitlenmez(ad, vx, wz, ek):
    r = random.Random(ad)
    g = lambda: r.gauss(0, 0.007)
    _, k = sur(motor(w=40, d=40), 300, vx, wz, lambda i, d: replace(d, x=d.x + g(), y=d.y + g(), yon=d.yon + g()), x=5.0, **ek)
    assert not [q.neden for q in k if "onayla" in q.neden]


def test_kilidi_yalniz_onay_acar():
    m = motor(w=20)
    s, k = sur(m, 80, boz=lambda i, d: replace(d, x=2.0, vx=0.0))
    for _ in range(100):
        son = s.adim(0.5)
        assert son.karar == "dur"                    # konum düzeldi, robot yine durur
    assert "onayla" in son.neden
    m.konumu_onayla()
    assert s.adim(0.5).karar == "gecir"


def test_kor_yol_paya_eklenir():
    m = motor(yasak([[4, 3], [6, 3], [6, 5], [4, 5]]))
    s, _ = sur(m, 10, x=2.0)
    once = m.karar_ver(s.t, s.durum(), Komut(1.0, 0, 0, s.t, 900))
    m._konum.kayip = 0.5
    d = s.durum()
    sonra = m._olcek(s.t, d, Komut(1.0, 0, 0, s.t, 901), 0.0)
    assert once.vx > 0.9 and sonra[0] < 0.9


def test_neden_en_yakin_kisi():
    m = motor(insan())
    s = Sanal(m, 5.0, 4.0)
    s.insanlar = (Insan(7.4, 4.0, 0.0), Insan(5.0, 6.0, 0.0, pay=0.3))
    assert "1,1 m" in s.adim(0.5).neden              # 2 - 0,40 - 0,25 - 0,3; ilk sıradaki kişi değil


class Takilan(RobotBaglantisi):
    def __init__(self):
        self.iz, self.n, self.t0, self.birak = [], 0, time.monotonic(), threading.Event()

    def durum_oku(self, simdi):
        return Durum(simdi, 5, 4)

    def uygula(self, *a):
        self.n += 1
        if self.n == 3:
            self.takildi = time.monotonic()
            self.birak.wait(3.0)
        self.iz.append("uygula")

    def dur(self):
        self.iz.append(time.monotonic())


def test_takilan_baglanti_durdurmayi_bekletmez():
    r = Takilan()
    with pytest.warns(UserWarning, match="DOĞRULANMADI"):
        gt = Gecit(motor(), r)
        gt.baslat()
    for _ in range(20):
        gt.komut_ver(0.3)
        time.sleep(0.02)
    b = time.monotonic()
    gt.durdur()
    assert time.monotonic() - b < 0.4                # düğme takılan gönderimi beklemez
    ilk = next(t for t in r.iz if t != "uygula" and t > r.takildi)
    assert ilk - r.takildi < 0.3                     # bekçi de beklemez
    r.birak.set()
    time.sleep(0.15)
    gt.bitir()
    assert r.iz[-1] != "uygula"                      # geç kalan komutun ardından yine "dur"


def test_zaman_asimi_bilinince_uyarmaz():
    r = Takilan()
    r.zaman_asimi = 0.5
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        gt = Gecit(motor(profil=RobotProfili(ikinci_gerekli=True)), r)
        gt.baslat()
        gt.bitir()
    assert gt.uyarilar == ()  or gt.uyarilar == []


def test_kayit_govdeyi_profilden_alir_ve_payi_duser(tmp_path):
    import json
    m = motor(insan(), profil=RobotProfili(erisim=0.85))
    r = Takilan()
    r.durum_oku = lambda t: Durum(t, 2, 4, insanlar=(Insan(6.0, 4.0, 0.0, pay=0.2),), insan_t=t)
    r.uygula = lambda *a: None
    gt = Gecit(m, r, Kayit(tmp_path / "o.jsonl"))
    gt.komut_ver(0.3)
    gt.adim()
    gt.konumu_onayla()
    gt.bitir()
    l = [json.loads(x) for x in (tmp_path / "o.jsonl").read_text(encoding="utf-8").splitlines()]
    assert dogrula(tmp_path / "o.jsonl")["gecerli"]
    assert next(q["sensor"]["en_yakin"] for q in l if "sensor" in q) == pytest.approx(4 - 0.85 - 0.25 - 0.2, abs=0.01)
    assert "konum_onayi" in [q.get("olay") for q in l]


@pytest.mark.parametrize("kes", ["acil", "komut gelmiyor"])
@pytest.mark.parametrize("sure", [0.2, 0.45, 0.6, 1.0, 1.5, 3.0, 10.0])
@pytest.mark.parametrize("vx,wz", [(0.8, 0.0), (0.5, 0.8), (0.0, 0.9)])
def test_durup_devam_edince_kilitlenmez(kes, sure, vx, wz):
    """Durdur düğmesi ya da susan kumanda sırasında motora ölçüm gitmez; dönüşte sağlam robot kilitlenmesin."""
    class Bag(RobotBaglantisi):
        zaman_asimi, h = 0.5, (0.0, 0.0, 0.0)
        durum_oku = lambda self, t: s.durum()

        def uygula(self, x, y, w, e):
            self.h = (x, y, w)

        def dur(self):
            self.h = (0.0, 0.0, 0.0)
    m, b = motor(w=30, d=30), Bag()
    s = Sanal(m, 15, 15)
    gt, sira = Gecit(m, b, saat=lambda: s.t), 0

    def tur(ver):
        nonlocal sira
        sira += 1
        if ver:
            gt.komut_ver(vx=vx, wz=wz, sira=sira)
        k = gt.adim()
        s.kuyruk.append((s.t + s.gecikme, b.h))
        for _ in range(5):
            s._fizik()
        return k
    for _ in range(3):
        for _ in range(40):
            assert "onayla" not in tur(True).neden
        if kes == "acil":
            gt.durdur()
        for _ in range(round(sure / 0.05)):
            tur(False)
        if kes == "acil":
            gt.devam()
    assert tur(True).karar == "gecir"


def test_olcum_blogunun_ortasinda_donma():
    """Donmadan önceki ilerleme, donduktan sonra biriken kör yolu silmemeli (0.4.0 duvarı 2 cm geçmişti)."""
    r = random.Random(5)
    for _ in range(60):
        an, vx, x0, x = r.uniform(0.5, 2.5), r.uniform(0.6, 1.0), r.uniform(6, 7.5), None
        s = Sanal(motor(), x0, 4.0)
        for _ in range(130):
            if x is None and s.t >= an:
                x = s.x
            s.adim(vx, durum=s.durum() if x is None else s.durum(x=x, vx=0.0, vy=0.0))
        assert s.x <= 10 - 0.4 - 0.05


def test_esit_kurallarda_sira_sabit():
    s = Sanal(motor(hiz(0.4, "b"), insan(), hiz(0.4, "a")), 2, 4)
    s.insanlar = (Insan(9, 4, 0.0),)
    assert s.adim(0.8).kural == ("b", "a")          # dosyadaki sıra


def _don_ve_sur(m, x0, y0, komut, an, n=240, hizlanma=2.0):
    """Konum ve yön an saniyesinde donar, hız sıfır bildirilir. Robotun GERÇEK yolunu döndürür."""
    s, don = Sanal(m, x0, y0, hizlanma=hizlanma), None
    for i in range(n):
        if don is None and s.t >= an:
            don = dict(x=s.x, y=s.y, yon=s.yon, vx=0.0, vy=0.0, wz=0.0)
        s.adim(*komut(i), durum=s.durum(**(don or {})))
    return [(x, y) for _, x, y, _ in s.iz]


@pytest.mark.parametrize("y0", [0.41, 0.5, 0.6, 0.9])
@pytest.mark.parametrize("an", [0.0, 0.7, 1.3])
@pytest.mark.parametrize("komut", [lambda i: (0.8, 0, 0), lambda i: (0.6, -0.1, 0.1), lambda i: (0.8 if i % 14 < 8 else 0.0, 0, 0)])
def test_duvar_dibinde_donan_robot_obur_duvari_gecmez(y0, an, komut):
    """0.4.1'de yandaki duvarın eşiği öndeki duvara da uygulanıyordu; robot 46 cm taşmıştı."""
    yol = _don_ve_sur(motor(), 8.6, y0, komut, an)
    assert min(min(10 - x, y) for x, y in yol) >= 0.4 - 0.005


@pytest.mark.parametrize("kural,x0,y0", [
    (izinli([[0, 0], [6, 0], [6, 8], [0, 8]]), 5.0, 0.45),
    (yasak([[6, 0], [7, 0], [7, 8], [6, 8]]), 5.0, 0.45),
    (yasak([[4, 4.5], [6, 4.5], [6, 0], [7, 0], [7, 6], [4, 6]]), 5.0, 4.05),
])
def test_alan_kosesinde_donma(kural, x0, y0):
    for an in (0.0, 0.6, 1.1):
        yol = _don_ve_sur(motor(kural), x0, y0, lambda i: (0.7, 0, 0), an)
        assert max(x for x, _ in yol) <= 6 - 0.4 + 0.005


def test_donmusken_ileri_geri_butcesi_biter():
    m = motor(w=30, d=30)
    _don_ve_sur(m, 15, 15, lambda i: (0.6 if i % 20 < 10 else -0.6, 0, 0), 0.0)
    assert m._konum.kilit


@pytest.mark.parametrize("x0,y0,vx,vy", [(0.42, 0.42, 0.5, 0.0), (0.42, 0.42, 0.4, 0.4), (0.42, 4, 0.5, 0.0), (5, 7.58, 0.6, 0.0)])
@pytest.mark.parametrize("hizlanma", [0.8, 2.0])
def test_sinir_dibindeki_saglam_robot_gidebilir(x0, y0, vx, vy, hizlanma):
    s = Sanal(motor(), x0, y0, hizlanma=hizlanma)
    for _ in range(60):
        s.adim(-vx, -vy)                             # önce sınıra yaslan
    x1, y1 = s.x, s.y
    for _ in range(60):
        s.adim(vx, vy)
    assert math.dist((s.x, s.y), (x1, y1)) > 0.6
