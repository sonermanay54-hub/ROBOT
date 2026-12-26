"""python -m pytest testler   Gerçek kamera ve gerçek insan gerekmez."""
import json, math, sys, threading, time, urllib.error, urllib.request
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from robot_algilama import (AlgilayiciHatasi, BosOda, InsanKaynagi, InsanliBaglanti, Kamera, Kutu, Takip,
                            VekilAlgilayici, YoloxAlgilayici, Zemin, ZeminHatasi, kare_kusuru)
from robot_algilama.baglanti import KENARLAR
from robot_algilama.kamera import YerBekcisi
from robot_algilama.sunucu import Ekran, SanalRobot, gecikme_hesapla
from robot_siniri import DUR, GECIR, Gecit, Motor, kurallari_coz

W, H = 960, 540
C, EGIM, F = np.array([4.0, -0.3, 2.3]), math.radians(24), 685.5
R = np.array([[1, 0, 0], [0, -math.sin(EGIM), -math.cos(EGIM)], [0, math.cos(EGIM), -math.sin(EGIM)]])


def px(x, y, z=0.0):
    p = R @ (np.array([x, y, z]) - C)
    return F * p[0] / p[2] + W / 2, F * p[1] / p[2] + H / 2


KOSE = [(2, 2.5), (6, 2.5), (6, 6), (2, 6)]
ZEMIN = Zemin([px(*k) for k in KOSE], KOSE, (W, H))
RS = np.random.default_rng(3)
ODA = cv2.GaussianBlur(cv2.resize(RS.integers(40, 220, (54, 96, 3), dtype=np.uint8), (W, H), interpolation=cv2.INTER_NEAREST), (5, 5), 0)


def insan(x, y, boy=1.75, ayak=True, gizli=0.0):
    """Zemindeki insanın görüntüdeki kutusu; gizli: alttan kapatılan yükseklik, m."""
    u, ust = px(x, y, boy)
    _, alt = px(x, y, gizli)
    return Kutu(u - 40, ust, u + 40, min(H, alt), 0.9, ayak)


def oda():
    return np.clip(ODA.astype(int) + RS.integers(-2, 3, ODA.shape), 0, 255).astype(np.uint8)


# ---- zemin ----------------------------------------------------------------------
def test_zemin_geri_donusum_ve_kamera_yeri():
    for x, y in [(1, 2), (4, 4), (7, 7.5)]:
        assert math.dist(ZEMIN.zemine(*px(x, y)), (x, y)) < 1e-4
        assert math.dist(ZEMIN.piksele(x, y), px(x, y)) < 1e-3
    assert np.allclose(ZEMIN.kamera_yeri, C, atol=1e-3)
    assert abs(ZEMIN.boy((3, 5), px(3, 5, 1.6)[1]) - 1.6) < 1e-3


def test_ufkun_ustu_zemin_degil_ve_arkasi_gorunmez():
    assert ZEMIN.zemine(W / 2, -400) is None
    assert not ZEMIN.gorunuyor(4, -3) and not ZEMIN.gorunuyor(4, -0.3) and ZEMIN.gorunuyor(4, 4)


@pytest.mark.parametrize("p,m", [
    ([(0, 0), (10, 0), (10, 10)], [(0, 0), (1, 0), (1, 1)]),
    ([px(2, 3), px(3, 3), px(4, 3), px(5, 3)], [(2, 3), (3, 3), (4, 3), (5, 3)]),
    ([px(*k) for k in (KOSE[0], KOSE[2], KOSE[1], KOSE[3])], [KOSE[0], KOSE[2], KOSE[1], KOSE[3]]),
    ([px(*k) for k in KOSE], KOSE[::-1]),
    ([px(*k) for k in KOSE], [(math.nan, 1)] + KOSE[1:]),
])
def test_bozuk_kurulum_reddedilir(p, m):
    with pytest.raises(ZeminHatasi):
        Zemin(p, m, (W, H))


def test_hata_payi_uzakta_buyur():
    a, b = ZEMIN.hata_payi(*px(4, 2.5)), ZEMIN.hata_payi(*px(4, 7.5))
    assert 0.25 <= a < b < 1.0


def test_ayak_gorunuyorsa_tek_yer():
    y = ZEMIN.yerler(insan(4, 5))
    assert len(y) == 1 and math.dist((y[0].x, y[0].y), (4, 5)) < 0.01


@pytest.mark.parametrize("ayak", [False, None])
def test_ayak_gizliyse_gercek_yer_adaylar_arasinda(ayak):
    k = insan(4, 4.5, gizli=0.9, ayak=ayak)
    assert ZEMIN.zemine((k.x1 + k.x2) / 2, k.y2)[1] > 6.5       # yalnız kutunun altına bakmak 2 m yanıltır
    y = ZEMIN.yerler(k)
    assert min(math.dist((n.x, n.y), (4, 4.5)) for n in y) < 0.25


def test_goruntunun_altindan_kesilen_insan():
    y = ZEMIN.yerler(insan(4, 1.0))
    assert min(math.dist((n.x, n.y), (4, 1.0)) - n.pay for n in y) < 0.25


# ---- kare ve kamera --------------------------------------------------------------
def test_kare_kusurlari():
    assert kare_kusuru(oda()) is None
    for k in (None, np.zeros((H, W, 3), np.uint8), np.full((H, W, 3), 255, np.uint8), np.full((H, W, 3), 120, np.uint8)):
        assert kare_kusuru(k)


class Sahte:
    """VideoCapture yerine geçer."""
    def __init__(self, uret): self.uret = uret
    def isOpened(self): return True
    def release(self): pass
    def read(self):
        time.sleep(0.02)
        k = self.uret()
        return k is not None, k


def bekle(kosul, sure=4.0):
    son = time.monotonic() + sure
    while time.monotonic() < son:
        if kosul():
            return True
        time.sleep(0.02)
    return False


def test_kopan_donan_ve_geri_gelen_kamera():
    hal = {"k": oda}
    sabit = oda()
    kam = Kamera(ac=lambda: Sahte(lambda: hal["k"]())).baslat()
    try:
        assert bekle(lambda: kam.kusur() is None)
        hal["k"] = lambda: None
        assert bekle(lambda: kam.kusur() == "Kamera koptu", 1.5)
        hal["k"] = oda
        assert bekle(lambda: kam.kusur() is None)
        hal["k"] = lambda: sabit
        assert bekle(lambda: kam.kusur() == "Görüntü donmuş", 2.5)
    finally:
        kam.bitir()


def test_takilan_surucu_de_kopma_sayilir():
    kilit = threading.Event()
    hal = {"takil": False}

    def uret():
        if hal["takil"]:
            kilit.wait(5)
        return oda()
    kam = Kamera(ac=lambda: Sahte(uret)).baslat()
    try:
        assert bekle(lambda: kam.kusur() is None)
        hal["takil"] = True
        assert bekle(lambda: kam.kusur() is not None, 1.5)
    finally:
        kilit.set()
        kam.bitir()


def test_kamera_kayarsa_anlasilir():
    b = YerBekcisi()
    assert b.kur(oda())
    kapali = oda()
    k = insan(4, 5)
    kapali[int(k.y1):int(k.y2), int(k.x1):int(k.x2)] = 12
    assert b.denetle(oda(), 0.0) is None and b.denetle(kapali, 10.0, [k]) is None and not b.supheli
    kayik = cv2.warpAffine(oda(), np.float32([[1, 0, 25], [0, 1, 10]]), (W, H), borderMode=cv2.BORDER_REFLECT)
    assert b.denetle(kayik, 11.0) is None and "kaymış" in b.denetle(kayik, 11.1)


def test_dogrulanamayan_yer_sonunda_durdurur():
    b = YerBekcisi()
    b.kur(oda())
    duz = np.full((H, W, 3), 128, np.uint8)
    assert not YerBekcisi().kur(duz)
    assert b.denetle(duz, 0.0) is None and "doğrulanamıyor" in b.denetle(duz, 6.0)


# ---- kaynak ----------------------------------------------------------------------
class SabitKamera:
    def __init__(self): self.k = None
    def kusur(self): return self.k


def kaynak(kutular, zemin=ZEMIN, **ek):
    return InsanKaynagi(SabitKamera(), VekilAlgilayici(lambda kare: kutular), zemin, **ek)


def test_kimse_yok_ile_bilinmiyor_farkli():
    s = kaynak([])
    assert s.isle(oda(), 1.0).insanlar == ()
    assert s.isle(np.zeros((H, W, 3), np.uint8), 1.1).insanlar is None
    assert kaynak([], zemin=None).isle(oda(), 1.0).insanlar is None
    assert kaynak([]).isle(cv2.resize(oda(), (640, 480)), 1.0).insanlar is None


def test_yeri_bulunamayan_insan_yok_sayilmaz():
    s = kaynak([Kutu(400, 0, 480, 1, 0.9, True)])
    z = s.zemin
    if not z.yerler(Kutu(400, 0, 480, 1, 0.9, True)):
        assert s.isle(oda(), 1.0).insanlar is None


def test_takip_kisa_kacirmayi_kapatir_sonra_birakir():
    t, k = Takip(tutma=3.0), insan(4, 5)
    y = ZEMIN.yerler(k)
    for i in range(4):
        t.guncelle(i * 0.1, [(k, y)])
    (tutulan,) = t.guncelle(1.3, [])
    assert tutulan[1] and tutulan[0][0].pay > y[0].pay + 0.9
    assert t.guncelle(3.4, []) == []


def test_takip_tek_karelik_yanilgiyi_uzun_tutmaz():
    t, k = Takip(), insan(4, 5)
    t.guncelle(0.0, [(k, ZEMIN.yerler(k))])
    assert len(t.guncelle(0.4, [])) == 1 and t.guncelle(0.6, []) == []


def test_iki_kisi_birlesmez():
    t = Takip()
    a, b = insan(3, 5), insan(5, 5)
    t.guncelle(0.0, [(a, ZEMIN.yerler(a)), (b, ZEMIN.yerler(b))])
    assert len(t.guncelle(0.1, [(b, ZEMIN.yerler(b))])) == 2


def test_bos_oda_bilinmeyen_cismi_gorur():
    b = BosOda()
    b.ogren([oda() for _ in range(5)])
    assert b.bak(oda(), [], ZEMIN) == ([], None)
    k = insan(4, 5)
    kare = oda()
    kare[int(k.y1):int(k.y2), int(k.x1):int(k.x2)] = 12
    (c,), _ = b.bak(kare, [], ZEMIN)
    assert c.tur == "bilinmeyen" and min(math.dist((n.x, n.y), (4, 5)) for n in ZEMIN.yerler(c)) < 0.4
    assert b.bak(kare, [k], ZEMIN)[0] == []
    assert b.bak(np.roll(oda(), 150, 1), [], ZEMIN)[1]          # kamera başka yere bakıyor
    kare = oda()
    kare[330:390, 380:640] = 12                                 # yerde yatan: alçak ama geniş
    assert b.bak(kare, [], ZEMIN)[0]


# ---- çekirdekle birlikte -----------------------------------------------------------
KURAL = json.dumps({"surum": "0.1", "mekan": {"ad": "Oda", "genislik": 8.0, "derinlik": 8.0}, "kurallar": [
    {"id": "k4", "tur": "insan_mesafesi", "ad": "Uzak dur", "etkin": True, "yavasla": 1.2, "dur": 0.5},
    {"id": "k5", "tur": "hiz_siniri", "ad": "Yavaş", "etkin": True, "azami_hiz": 0.4}]})


def karar(k, robot=(4.0, 4.5), yon=0.0, kural=KURAL, **ek):
    r, m = SanalRobot(*robot), Motor.metinden(kural)
    r.yon = yon
    b = InsanliBaglanti(r, k, m, **{"duvar": KENARLAR, **ek})
    b.durum_oku(time.monotonic())               # robotun yeri bilinsin
    k._sonuc = k.isle(oda(), time.monotonic())
    g = Gecit(m, b)
    g.komut_ver(vx=0.4, sira=1)
    return g.adim(), b


def test_motor_kimse_yokken_gecirir_insan_varken_durur():
    assert karar(kaynak([]))[0].karar == GECIR
    c, _ = karar(kaynak([insan(5.2, 4.5)]))
    assert c.karar == DUR and c.kural == ("k4",)


def test_motor_kamera_kopunca_durur():
    k = kaynak([])
    k.kamera.k = "Kamera koptu"
    c, b = karar(k)
    assert c.karar == DUR and b.neden == "Kamera koptu" and c.neden == "Kamera koptu"


def test_motor_eski_kareyle_durur():
    k = kaynak([])
    k._sonuc = k.isle(oda(), time.monotonic() - 1.0)
    m = Motor.metinden(KURAL)
    g = Gecit(m, InsanliBaglanti(SanalRobot(4, 4.5), k, m, duvar=KENARLAR))
    g.komut_ver(vx=0.4, sira=1)
    assert g.adim().karar == DUR


def test_gorunmeyen_yerde_robot_durur():
    c, b = karar(kaynak([]), robot=(0.6, 0.6))
    assert c.karar == DUR and "çevresini" in b.neden


def robot_kutusu(tur="insan", x=4, y=4.5):
    return Kutu(*ZEMIN.govde_kutusu(x, y, 0.22, 1.30), 0.8, True, tur)


def test_insansi_robot_kendini_insan_sanmaz_ama_yanindakini_gorur():
    kendi = robot_kutusu()
    assert karar(kaynak([kendi]))[0].karar == DUR
    assert karar(kaynak([kendi]), robot_insansi=True)[0].karar == GECIR
    assert karar(kaynak([kendi, insan(4.9, 4.5)]), robot_insansi=True)[0].karar == DUR


def test_bacagi_kesik_ve_cift_robot_kutusu_da_robottur():
    x1, y1, x2, y2 = ZEMIN.govde_kutusu(4, 4.5, 0.30, 1.30)
    kesik = Kutu(x1 + 15, y1, x2 - 15, y1 + 0.55 * (y2 - y1), 0.6, False)
    assert karar(kaynak([kesik, robot_kutusu()]), robot_insansi=True)[0].karar == GECIR


def test_robot_yurudukten_sonra_eski_goruntusu_insan_olarak_tutulmaz():
    k = kaynak([])
    r = SanalRobot(4.0, 4.5)
    b = InsanliBaglanti(r, k, Motor.metinden(KURAL), duvar=KENARLAR, robot_insansi=True)
    for i in range(30):
        t = i * 0.1
        r.x = 4.0 + 0.04 * i
        b.durum_oku(t)
        k.algilayici = VekilAlgilayici(lambda kare, x=r.x, i=i: [] if i % 5 == 4 else [robot_kutusu(x=x)])
        assert k.isle(oda(), t).insanlar == ()


@pytest.mark.parametrize("ayak", [True, False, None])
@pytest.mark.parametrize("uzak", [0.3, 0.7, 1.0, 1.3])
@pytest.mark.parametrize("tur", ["insan", "bilinmeyen"])
def test_robota_yakin_kisi_robot_sanilip_silinmez(uzak, ayak, tur):
    k = insan(4 + uzak, 4.5, ayak=ayak)
    k = Kutu(k.x1, k.y1, k.x2, k.y2, k.puan, None if tur == "bilinmeyen" else ayak, tur)
    assert karar(kaynak([k]), robot_insansi=True)[0].karar == DUR


@pytest.mark.parametrize("yukseklik", [1.7, 1.9])
def test_alcak_kamerada_ayagi_gizli_insanin_tek_yanlis_yeri_olmaz(yukseklik):
    def q(x, y, z=0.0):
        p = R @ (np.array([x, y, z]) - [4, -0.3, yukseklik])
        return F * p[0] / p[2] + W / 2, F * p[1] / p[2] + H / 2
    z = Zemin([q(*k) for k in KOSE], KOSE, (W, H))
    u, ust = q(4, 3.5, 1.75)
    y = z.yerler(Kutu(u - 40, max(0, ust), u + 40, q(4, 3.5, 0.9)[1], 0.9, False))
    assert y == [] or min(math.dist((n.x, n.y), (4, 3.5)) for n in y) < 0.3
    u, ust = q(4, 5.5, 1.75)       # başı da görünüyor
    assert z.yerler(Kutu(u - 40, 5, u + 40, q(4, 5.5, 0.9)[1], 0.9, False)) == []


def test_takipte_baskasi_kacan_kisinin_izini_calmaz():
    t, a, b = Takip(), insan(5, 4.9), insan(4.9, 7.4)
    for i in range(4):
        t.guncelle(i * 0.1, [(a, ZEMIN.yerler(a))])
    s = t.guncelle(1.4, [(b, ZEMIN.yerler(b))])
    assert any(math.dist((n.x, n.y), (5, 4.9)) < 0.2 for y, *_ in s for n in y) and len(s) == 2


def test_insan_izi_cisme_dusmez_ve_zaman_geri_giderse_pay_eksilmez():
    t, a = Takip(), insan(4, 5)
    y = ZEMIN.yerler(a)
    for i in range(4):
        t.guncelle(i * 0.1, [(a, y)])
    s = t.guncelle(0.4, [(Kutu(a.x1, a.y1, a.x2, a.y2, 0, None, "bilinmeyen"), y)])
    assert {k.tur for *_, k in s} == {"insan", "bilinmeyen"}
    assert all(n.pay >= y[0].pay for yer, *_ in t.guncelle(0.1, []) for n in yer)


def test_kurulum_degisince_eski_sonuc_silinir():
    k = kaynak([insan(4, 5)])
    k._sonuc = k.isle(oda(), time.monotonic())
    assert k.son().insanlar
    k.kurulum(ZEMIN)
    assert k.son().insanlar is None


def test_takilan_algilayicinin_eski_sonucu_bilinmiyor_olur():
    k = kaynak([])
    k._sonuc = k.isle(oda(), time.monotonic() - 0.7)
    assert k.son().insanlar is None


def test_onde_duran_insan_robot_kutusuyla_birlikte_atilmaz():
    """Dış inceleme 4: robotla kamera arasındaki kişi."""
    for boy in (1.2, 1.4, 1.6):
        for y in (3.4, 3.6, 3.8):
            assert karar(kaynak([robot_kutusu(), insan(4, y, boy=boy)]), robot_insansi=True)[0].karar == DUR
            assert karar(kaynak([insan(4, y, boy=boy)]), robot_insansi=True)[0].karar == DUR


def test_kural_calisirken_degisince_cevre_de_degisir():
    """Dış inceleme 2: eski mekan ve dur değeri kullanılmaz."""
    k, r, m = kaynak([]), SanalRobot(4.0, 4.5), Motor.metinden(KURAL)
    b = InsanliBaglanti(r, k, m, duvar=KENARLAR)
    k._sonuc = k.isle(oda(), time.monotonic())
    assert b.durum_oku(time.monotonic()).insanlar == ()
    d = json.loads(KURAL)
    d["kurallar"][0].update(yavasla=6.0, dur=4.0)
    m.kurallari_degistir(kurallari_coz(json.dumps(d)))
    assert b.durum_oku(time.monotonic()).insanlar is None


def test_acik_kenarin_disi_da_gorunmeli():
    """Dış inceleme 6."""
    dar = json.loads(KURAL)
    dar["mekan"]["genislik"] = 6.6
    dar = json.dumps(dar)
    assert ZEMIN.gorunuyor(6.6, 4.0) and karar(kaynak([]), robot=(6.0, 4.0), kural=dar)[0].karar != DUR
    c, b = karar(kaynak([]), robot=(6.0, 4.0), kural=dar, duvar=())
    assert c.karar == DUR and "çevresini" in b.neden


def test_robotun_kendi_gordugu_insan_atilmaz():
    """Dış inceleme 7."""
    from dataclasses import replace
    from robot_siniri import Insan
    k, r, m = kaynak([]), SanalRobot(4.0, 4.5), Motor.metinden(KURAL)
    asil = r.durum_oku
    r.durum_oku = lambda s: replace(asil(s), insanlar=(Insan(5.0, 4.5),), insan_t=s)
    k._sonuc = k.isle(oda(), time.monotonic())
    assert len(InsanliBaglanti(r, k, m, duvar=KENARLAR).durum_oku(time.monotonic()).insanlar) == 1


def test_surekli_yeniden_baglanan_kamera_eski_kareyi_tazelemez():
    """Dış inceleme 3: her açılışta aynı bekletilmiş kare gelip kopuyor."""
    eski = oda()

    class Tek(Sahte):
        n = 0
        def read(self):
            self.n += 1
            time.sleep(0.02)
            return self.n == 1, eski if self.n == 1 else None
    kam = Kamera(ac=lambda: Tek(None)).baslat()
    try:
        assert bekle(lambda: kam._t is not None)
        time.sleep(0.6)
        for _ in range(100):
            assert kam.kusur() is not None
            time.sleep(0.02)
    finally:
        kam.bitir()


# ---- gecikme, sunucu, model ---------------------------------------------------------
def test_gecikme_hesabi():
    parlak = [(t / 30, 200.0 if (t / 30 - 0.12) % 1.4 >= 0.7 else 20.0) for t in range(30 * 9)]
    s = gecikme_hesapla(parlak, [0.7 + 1.4 * i for i in range(6)])
    assert len(s) == 6 and 0.11 <= min(s) and max(s) <= 0.12 + 1 / 30 + 0.01
    assert gecikme_hesapla([(t / 30, 50.0) for t in range(200)], [1.0, 2.0]) == []


def test_sunucu_kurulum_ve_yabanci_istek(tmp_path):
    kam = Kamera(ac=lambda: Sahte(oda))
    e = Ekran(VekilAlgilayici(), 0, tmp_path / "kurulum.json", kapi=0, kamera=kam)
    threading.Thread(target=e.calis, daemon=True).start()
    kok = f"http://127.0.0.1:{e.kapi}"

    def iste(yol, govde=None, **b):
        r = urllib.request.Request(kok + yol, None if govde is None else json.dumps(govde).encode(), b)
        return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=5)
    try:
        assert bekle(lambda: e.kaynak.son_kare is not None)
        g = {"pikseller": [[u / W, v / H] for u, v in (px(*k) for k in KOSE)], "metreler": KOSE, "mekan": [8, 8]}
        for b in ({}, {"X-Robot-Siniri": "1", "Host": "kotu.example"}):
            with pytest.raises(urllib.error.HTTPError) as h:
                iste("/kur", g, **b)
            assert h.value.code == 403
        assert json.load(iste("/kur", g, **{"X-Robot-Siniri": "1"})) == {"uyari": []}
        assert bekle(lambda: json.load(iste("/durum.json"))["biliniyor"])
        with pytest.raises(urllib.error.HTTPError):
            iste("/../sunucu.py")
        kayit = (tmp_path / "kurulum.json").read_text()
        assert set(json.loads(kayit)) == {"pikseller", "metreler", "boyut", "mekan", "gecikme", "duvar"}
        assert [p.name for p in tmp_path.iterdir()] == ["kurulum.json"]
        e2 = Ekran(VekilAlgilayici(), 0, tmp_path / "kurulum.json", kapi=0, kamera=Kamera(ac=lambda: Sahte(oda)))
        try:        # yeniden açılınca kullanıcı onaylamadan eski kurulum kullanılmaz
            assert bekle(lambda: e2.kaynak.son_kare is not None and not e2.kamera.kusur())
            assert e2.durum()["biliniyor"] is False and e2.durum()["onay"]
            e2.onayla()
            assert bekle(lambda: e2.durum()["biliniyor"])
        finally:
            e2.bitir()
    finally:
        e.sunucu.shutdown()
        e.bitir()


def test_bozuk_model_reddedilir(tmp_path):
    f = tmp_path / "yolox_tiny.onnx"
    f.write_bytes(b"bozuk")
    with pytest.raises(AlgilayiciHatasi):
        YoloxAlgilayici(f)


def test_gercek_model_bos_goruntude_insan_bulmaz():
    m = Path(__file__).resolve().parents[1] / "model" / "yolox_tiny.onnx"
    if not m.is_file():
        pytest.skip("model yok")
    assert YoloxAlgilayici(m, islemci=True).bul(np.full((H, W, 3), 120, np.uint8)) == []


def test_bos_oda_denetimi_robotun_tabanini_insan_saymaz_ama_yandakini_sayar():
    b = ZEMIN.govde_kutusu(4, 4.5, 0.40, 1.35)
    en, boy = b[2] - b[0], b[3] - b[1]
    taban = Kutu(b[0] + 0.1 * en, b[1] + 0.75 * boy, b[2] - 0.1 * en, b[3], 0.0, None, "bilinmeyen")
    yanda = Kutu(b[0] - 0.4 * en, b[1] + 0.5 * boy, b[0] + 0.4 * en, b[3], 0.0, None, "bilinmeyen")
    ustte = Kutu(b[0] + 0.1 * en, b[1] - 0.3 * boy, b[2] - 0.1 * en, b[3], 0.0, None, "bilinmeyen")
    assert karar(kaynak([robot_kutusu(), taban]), robot_insansi=True)[0].karar == GECIR
    assert karar(kaynak([taban]), robot_insansi=True)[0].karar == DUR      # robot görünmüyorsa parça kalır
    assert karar(kaynak([robot_kutusu(), yanda]), robot_insansi=True)[0].karar == DUR
    assert karar(kaynak([robot_kutusu(), ustte]), robot_insansi=True)[0].karar == DUR


# ---- uzaklık sensörü ---------------------------------------------------------
def tarama(cisimler=(), yer=(4.0, 4.0), oda=(8.0, 7.5), n=360, menzil=8.0):
    """Dört duvarlı odada kusursuz tarama. cisimler: (x, y, yarıçap[, döndürmez])"""
    a = np.arange(n) * 2 * math.pi / n
    m = []
    for q in a:
        c, s = math.cos(q), math.sin(q)
        u = min([(oda[0] - yer[0]) / c if c > 1e-9 else -yer[0] / c if c < -1e-9 else 99.0,
                 (oda[1] - yer[1]) / s if s > 1e-9 else -yer[1] / s if s < -1e-9 else 99.0])
        for x, y, r, *koyu in cisimler:
            dx, dy = x - yer[0], y - yer[1]
            b, h = dx * c + dy * s, abs(dy * c - dx * s)
            if b > 0 and h < r and b - math.sqrt(r * r - h * h) < u:
                u = float("nan") if koyu else b - math.sqrt(r * r - h * h)
        m.append(u if u < menzil else float("nan"))
    return a, np.array(m)


def sensor(cisimler=(), t=1.0, **k):
    from robot_algilama import UzaklikSensoru
    s = UzaklikSensoru(KENARLAR, saat=lambda: t)
    rn = np.random.default_rng(0)
    for i in range(3):
        a, m = tarama(cisimler, **k)
        s.ver(t - 0.2 + 0.1 * i, k.get("yer", (4.0, 4.0)), 0.0, a, m + rn.normal(0, 0.01, len(m)), (8.0, 7.5))
    return s


def sensorlu(kisiler, cisimler, robot=(4.0, 4.0)):
    k = kaynak(kisiler)
    b = InsanliBaglanti(SanalRobot(*robot), k, Motor.metinden(KURAL), duvar=KENARLAR, uzaklik=sensor(cisimler, t=1.0, yer=robot))
    b._gecmis.clear()
    k._sonuc = k.isle(oda(), 1.0)
    k.kamera.kusur = lambda: None
    k.saat = lambda: 1.0
    return b, b.durum_oku(1.0)


def test_sensor_cismi_bulur_ve_yalniz_kaniti_olan_yeri_bos_sayar():
    s = sensor([(5.5, 4.0, 0.08)])
    assert s.durum()[0] is None
    assert min(math.hypot(n.x - 5.5, n.y - 4.0) for n in s.cisimler()) < 0.15
    bos = s.bos_mu([(4.0, 6.0), (5.5, 4.0), (7.0, 4.0)])        # açık yer, cismin yeri, cismin arkası
    assert list(bos) == [True, False, False]


def test_isini_dondurmeyen_cisim_bos_sayilmaz():
    s = sensor([(5.5, 4.0, 0.15, "koyu")])
    assert not s.bos_mu([(5.5, 4.0)])[0]


def test_sensor_susunca_donunca_ya_da_ortulunce_bilinmiyor():
    from robot_algilama import UzaklikSensoru
    a, m = tarama()
    s = UzaklikSensoru(KENARLAR, saat=lambda: 1.0)
    assert s.durum()[0]
    for i in range(4):
        s.ver(0.7 + 0.1 * i, (4, 4), 0.0, a, m, (8.0, 7.5))
    assert "donmuş" in s.durum()[0]
    s.ver(1.0, (4, 4), 0.0, a, np.full(360, np.nan), (8.0, 7.5))
    assert "görmüyor" in s.durum()[0]
    yarim = m + 0.01
    yarim[:100] = np.nan
    s.ver(1.0, (4, 4), 0.0, a, yarim, (8.0, 7.5))
    assert "kapalı" in s.durum()[0]
    s = sensor()
    s.saat = lambda: 9.0
    assert "yeni veri" in s.durum()[0]


def test_kor_kamera_varken_sensorun_gordugu_insan_sayilir():
    _, d = sensorlu([], [(5.2, 4.0, 0.08)])
    assert d.insanlar and min(math.hypot(i.x - 5.2, i.y - 4.0) for i in d.insanlar) < 0.15


def test_kameranin_gordugu_insani_sensor_yok_sayamaz():
    _, d = sensorlu([insan(5.0, 4.5)], [])          # sensör boş diyor, kamera şu an görüyor
    assert any(math.hypot(i.x - 5.0, i.y - 4.5) < 0.6 for i in d.insanlar)


def test_sensor_bozulunca_kamera_calissa_da_durur():
    b, d = sensorlu([], [])
    assert d.insanlar == ()
    b.uzaklik.saat = lambda: 9.0
    assert b.durum_oku(1.0).insanlar is None


def test_ikinci_kamera_kopunca_bilinmiyor():
    a, k = kaynak([]), kaynak([])
    b = InsanliBaglanti(SanalRobot(4.0, 4.0), a, Motor.metinden(KURAL), duvar=KENARLAR, ek_kameralar=[k])
    for q in (a, k):
        q._sonuc, q.saat = q.isle(oda(), 1.0), lambda: 1.0
        q.kamera.kusur = lambda: None
    assert b.durum_oku(1.0).insanlar == ()
    k.kamera.kusur = lambda: "Kamera koptu"
    assert b.durum_oku(1.0).insanlar is None


def test_robotun_kendi_yeri_olasi_insan_yeri_sayilmaz():
    b, _ = sensorlu([], [])
    from robot_algilama import Nokta
    kayip = [([Nokta(4.0, 5.2, 1.3)], True, None)]          # az önce kaybolmuş, geniş daire robotu da kapsıyor
    assert b._birlestir(1.0, [kayip], b.ic.durum_oku(1.0)) == ()
