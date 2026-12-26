import math
from datetime import datetime, timedelta

import pytest
from ortak import *
from robot_siniri import geometri as g

K = lambda vx=0.0, vy=0.0, wz=0.0, t=0.0, sira=1, **e: Komut(vx, vy, wz, t, sira, e.get("eklemler", {}))


def test_bos_alanda_gecer():
    k = motor().karar_ver(0, Durum(0, 5, 4), K(0.5))
    assert (k.karar, k.vx) == ("gecir", 0.5)


@pytest.mark.parametrize("kot", [float("nan"), float("inf"), -float("inf"), None, "1", True, 1e300])
def test_sayi_olmayan_komut_durur(kot):
    for a in ("vx", "vy", "wz"):
        k = motor().karar_ver(0, Durum(0, 5, 4), K(**{a: kot}))
        assert k.karar == "dur" and k.vx == k.vy == k.wz == 0


def test_sinirli_hiz_yonu_korur():
    k = motor(hiz(0.5)).karar_ver(0, Durum(0, 5, 4), K(0.6, 0.8, 0.4))
    assert k.karar == "yavaslat" and k.kural == ("h1",)
    assert (k.vx, k.vy, k.wz) == pytest.approx((0.3, 0.4, 0.2))


def test_hiz_sifir_siniri_durdurur():
    assert motor(hiz(0)).karar_ver(0, Durum(0, 5, 4), K(0.5)).karar == "dur"


def test_en_kisitlayici_kazanir():
    assert motor(hiz(0.5), hiz(0.2, "h2")).karar_ver(0, Durum(0, 5, 4), K(1.0)).vx == pytest.approx(0.2)


@pytest.mark.parametrize("aci", [i * math.pi / 8 for i in range(16)])
@pytest.mark.parametrize("w", [0.0, 1.0, -1.0])
def test_mekan_ve_yasak_alana_carpmaz(aci, w):
    c = [[6, 3], [8, 3], [8, 5], [6, 5]]
    s = Sanal(motor(yasak(c)), 4.0, 4.0, aci)
    for _ in range(400):
        s.adim(1.0, 0.0, w)
    for _, x, y, _ in s.iz:
        assert 0.4 <= x <= 9.6 and 0.4 <= y <= 7.6
        assert not g.icinde((x, y), c) and g.bolge_sinir_uzakligi([(x, y)], c) >= 0.4


def test_ince_duvari_hizla_atlamaz():
    s = Sanal(motor(yasak([[5, 0], [5.02, 0], [5.02, 8], [5, 8]])), 3, 4)
    for _ in range(300):
        s.adim(1.0)
    assert max(p[1] for p in s.iz) <= 4.6


def test_duvar_dibinden_uzaklasabilir():
    s = Sanal(motor(), 5, 4)
    for _ in range(200):
        s.adim(1.0)
    x = s.x
    for _ in range(60):
        s.adim(-0.5)
    assert s.x < x - 0.5


def test_yasak_alanin_icinde_durur():
    k = motor(yasak([[0, 0], [5, 0], [5, 5], [0, 5]])).karar_ver(0, Durum(0, 2, 2), K(0.5))
    assert k.karar == "dur" and k.kural == ("y1",)


def test_mekan_disinda_durur():
    assert motor().karar_ver(0, Durum(0, 11, 2), K(-0.5)).kural == ("_mekan",)


def test_iki_izinli_alan_ust_uste_binince_gecilir():
    a, b = [[0, 2], [6, 2], [6, 6], [0, 6]], [[3, 2], [10, 2], [10, 6], [3, 6]]
    s = Sanal(motor(izinli(a), izinli(b, "i2")), 1, 4)
    for _ in range(400):
        s.adim(0.5)
    assert s.x > 8.5


def test_ayrik_izinli_alana_gecemez():
    a, b = [[0, 0], [4, 0], [4, 8], [0, 8]], [[5, 0], [10, 0], [10, 8], [5, 8]]
    s = Sanal(motor(izinli(a), izinli(b, "i2")), 1, 4)
    for _ in range(300):
        s.adim(1.0)
    assert s.x < 3.6


def test_insana_kendisi_yaklasmaz():
    s = Sanal(motor(insan()), 2, 4)
    s.insanlar = (Insan(8, 4),)
    for _ in range(400):
        s.adim(1.0)
    assert max(8 - p[1] - 0.65 for p in s.iz) and min(8 - p[1] - 0.65 for p in s.iz) >= 1.0


@pytest.mark.parametrize("vh", [0.5, 1.0, 1.6])
@pytest.mark.parametrize("bilinen", [True, False])
def test_yuruyen_insan_dur_mesafesine_girdiginde_robot_durmus(vh, bilinen):
    s = Sanal(motor(insan()), 2, 4)
    for i in range(300):
        hx = 9.5 - vh * s.t
        s.insanlar = (Insan(hx, 4, vh if bilinen else None),)
        s.adim(1.0)
        if hx - s.x - 0.65 < 1.0:
            assert math.hypot(*s.v) < 0.02
            return
    pytest.fail("insan hiç yaklaşmadı")


def test_insandan_uzaklasabilir():
    d = Durum(0, 5, 4, insanlar=(Insan(6.9, 4),), insan_t=0)
    assert motor(insan()).karar_ver(0, d, K(-0.2)).karar == "gecir"
    assert motor(insan()).karar_ver(0, d, K(0.2)).karar == "dur"


def test_insan_verisi_eksik_veya_eski():
    m = motor(insan())
    assert m.karar_ver(0, Durum(0, 5, 4), K(0.5)).karar == "dur"
    assert m.karar_ver(1, Durum(1, 5, 4, insanlar=(), insan_t=0.4), K(0.5, t=1, sira=2)).karar == "dur"
    assert m.karar_ver(2, Durum(2, 5, 4, insanlar=(), insan_t=2), K(0.5, t=2, sira=3)).karar == "gecir"
    assert m.karar_ver(2.1, Durum(2.1, 5, 4, insanlar=(), insan_t=1.9), K(0.5, t=2.1, sira=4)).karar == "dur"


def test_veri_ve_komut_zamani():
    d = Durum(10, 5, 4)
    assert motor().karar_ver(10.6, d, K(0.5, t=10.6)).karar == "dur"
    assert motor().karar_ver(10, Durum(11, 5, 4), K(0.5, t=10)).karar == "dur"
    assert motor().karar_ver(10, d, K(0.5, t=9.5)).karar == "dur"
    assert motor().karar_ver(10, d, K(0.5, t=11)).karar == "dur"
    assert motor().karar_ver(10, d, Komut(0.5, t=10)).karar == "dur"
    assert motor().karar_ver(10, d, Komut(0.5, sira=1)).karar == "dur"


def test_tekrar_edilen_komut():
    m = motor()
    assert m.karar_ver(0, Durum(0, 5, 4), K(0.5, sira=5)).karar == "gecir"
    assert m.karar_ver(0.1, Durum(0.1, 5, 4), K(0.5, t=0.1, sira=5)).karar == "dur"
    assert m.karar_ver(0.2, Durum(0.2, 5, 4), K(0.5, t=0.2, sira=4)).karar == "dur"
    assert m.karar_ver(0.3, Durum(0.3, 5, 4), K(0.5, t=0.3, sira=6)).karar == "gecir"


def test_geri_giden_durum_ve_sicrama():
    m = motor()
    m.karar_ver(1, Durum(1, 5, 4), K(0.5, t=1, sira=1))
    assert m.karar_ver(1.1, Durum(0.9, 5, 4), K(0.5, t=1.1, sira=2)).karar == "dur"
    assert m.karar_ver(1.2, Durum(1.2, 8, 4), K(0.1, t=1.2, sira=3)).karar == "dur"
    assert m.karar_ver(1.3, Durum(1.3, 8, 4), K(0.1, t=1.3, sira=4)).karar == "dur"
    assert m.karar_ver(2.3, Durum(2.3, 8, 4), K(0.1, t=2.3, sira=5)).karar == "gecir"


@pytest.mark.parametrize("an,olur", [("21:59:50", True), ("21:59:59.500", False), ("22:00:00", False),
                                     ("03:00:00", False), ("07:59:59", False), ("08:00:00", True)])
def test_saat_gece_yarisini_asar(an, olur):
    z = datetime.fromisoformat("2026-12-25T" + an)
    k = motor(saat("22:00", "08:00")).karar_ver(0, Durum(0, 5, 4, saat=z), K(0.5))
    assert (k.karar == "gecir") == olur


def test_saat_degistirilirse_kilitlenir():
    m = motor(saat("22:00", "08:00"))
    z = datetime(2026, 12, 25, 21, 0)
    assert m.karar_ver(0, Durum(0, 5, 4, saat=z), K(0.1, sira=1)).karar == "gecir"
    z2 = datetime(2026, 12, 25, 12, 0)
    for i in range(1, 5):
        assert m.karar_ver(i, Durum(i, 5, 4, saat=z2), K(0.5, t=i, sira=i + 1)).karar == "dur"
    m.saati_onayla()
    assert m.karar_ver(5, Durum(5, 5, 4, saat=z2), K(0.1, t=5, sira=9)).karar == "gecir"


def test_saat_bilinmiyorsa_durur():
    assert motor(saat("22:00", "08:00")).karar_ver(0, Durum(0, 5, 4), K(0.5)).karar == "dur"


def _eklem(m, bas, hedef, n=100):
    a = bas
    for i in range(n):
        t = i * 0.05
        k = m.karar_ver(t, Durum(t, 5, 4, eklemler={OMUZ: a}, eklem_t=t),
                        K(t=t, sira=i, eklemler={OMUZ: hedef}))
        a = k.eklemler.get(OMUZ, a)
    return a, k


def test_eklem_sinirlari():
    assert _eklem(motor(eklem(-45, 90)), 0, -170)[0] == pytest.approx(-42)
    assert _eklem(motor(eklem(-45, 90)), 0, 170)[0] == pytest.approx(87)
    assert _eklem(motor(eklem(-45, 90)), 0, 30)[0] == pytest.approx(30)
    a, k = _eklem(motor(eklem(-45, 90), eklem(-20, 10, id="e2")), 0, -170)
    assert a == pytest.approx(-17) and k.kural == ("e1", "e2")


def test_sinir_disindaki_eklem_zorla_oynatilmaz():
    assert _eklem(motor(eklem(-45, 90)), -100, -100)[0] == pytest.approx(-100)
    assert _eklem(motor(eklem(-45, 90)), -100, -150)[0] == pytest.approx(-100)
    assert _eklem(motor(eklem(-45, 90)), -100, 0)[0] == pytest.approx(0)


def test_eklem_hatalari():
    d = Durum(0, 5, 4, eklemler={OMUZ: 0}, eklem_t=0)
    assert motor(eklem(-45, 90)).karar_ver(0, d, K(eklemler={"yok": 1})).karar == "dur"
    assert motor(eklem(-45, 90)).karar_ver(0, d, K(eklemler={OMUZ: float("nan")})).karar == "dur"
    assert motor(eklem(-45, 90)).karar_ver(0, Durum(0, 5, 4), K(eklemler={OMUZ: 50})).eklemler == {}
    assert motor(eklem(-45, 90, "olmayan")).karar_ver(0, d, K(0.1)).karar == "dur"
    assert motor(eklem(-45, 0), eklem(10, 90, id="e2")).karar_ver(0, d, K(0.1)).karar == "dur"


def test_alarm_robot_kendi_hareket_ederse():
    m, alarm = motor(), None
    for i in range(40):
        t = i * 0.05
        k = m.karar_ver(t, Durum(t, 3 + 0.4 * t, 4, vx=0.4), K(0.0, t=t, sira=i))
        alarm = alarm or k.alarm
    assert alarm


def test_uyan_robot_alarm_vermez():
    s = Sanal(motor(insan()), 2, 4)
    s.insanlar = (Insan(9, 4),)
    for i in range(300):
        assert s.adim(1.0 if i % 60 < 40 else -0.8, 0, 0.5).alarm is None


def test_gecersiz_yeni_kural_eskisini_de_kapatir():
    m = motor()
    assert not m.kurallari_degistir(None, "bozuk")
    assert m.karar_ver(0, Durum(0, 5, 4), K(0.5)).karar == "dur"


def test_ic_hata_durdurur():
    k = motor().karar_ver(0, None, K(0.5))
    assert k.karar == "dur"
    k = motor(insan()).karar_ver(0, Durum(0, 5, 4, insanlar=(1, 2), insan_t=0), K(0.5))
    assert k.karar == "dur"
