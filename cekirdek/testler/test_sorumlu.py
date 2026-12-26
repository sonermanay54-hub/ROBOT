"""sorumlu_baglantisi: sorumlunun telefonu susarsa dur, onaysız yeniden başlama."""
import math

import pytest
from ortak import *
from robot_siniri import Gecit, KuralHatasi, kurallari_coz
from robot_siniri.baglanti.temel import RobotBaglantisi


def sorumlu(sn=2.0, id="b1", etkin=True):
    return {"id": id, "tur": "sorumlu_baglantisi", "ad": "Sorumlu", "etkin": etkin,
            "en_cok_sessizlik": sn}


def sor(m, t, sira, vx=0.5):
    return m.karar_ver(t, Durum(t, 5, 4), Komut(vx, t=t, sira=sira))


@pytest.mark.parametrize("sessizlik,olur", [(0.0, True), (1.9, True), (1.999, True),
                                            (2.0, False), (2.001, False), (2.1, False)])
def test_sinirin_ici_ustu_disi(sessizlik, olur):
    m = motor(sorumlu())
    assert m.sorumlu_sinyali(10.0, 10.0, 1)
    k = sor(m, 10.0 + sessizlik, 1)
    assert (k.karar == "gecir") == olur
    if not olur:
        assert k.kural == ("b1",) and (k.vx, k.vy, k.wz) == (0, 0, 0)


def test_hic_sinyal_yoksa_durur_ilk_sinyalle_acilir():
    m = motor(sorumlu())
    assert sor(m, 0, 1).kural == ("b1",)
    assert m.sorumlu_sinyali(9, 9, 1)
    assert sor(m, 9, 2).karar == "gecir"


@pytest.mark.parametrize("t,sira", [
    (float("nan"), 2), (float("inf"), 2), (None, 2), ("11", 2), (True, 2),   # bozuk zaman
    (11.5, 1), (11.5, 0), (11.5, None), (11.5, 2.0), (11.5, True),           # tekrar, bozuk sıra
    (12.0, 2), (9.0, 2),                                                     # gelecekten, geriye giden
])
def test_gecersiz_sinyal_sessizligi_bozmaz(t, sira):
    m = motor(sorumlu())
    m.sorumlu_sinyali(10.0, 10.0, 1)
    assert not m.sorumlu_sinyali(11.5, t, sira)
    assert sor(m, 11.9, 1).karar == "gecir"      # önceki sinyal hâlâ geçerli
    assert sor(m, 12.1, 2).karar == "dur"


def test_gecikmis_sinyal_kendi_zamaniyla_sayilir():
    m = motor(sorumlu())
    m.sorumlu_sinyali(10.0, 10.0, 1)
    m.sorumlu_sinyali(11.9, 10.5, 2)
    assert sor(m, 12.4, 1).karar == "gecir"
    assert sor(m, 12.6, 2).karar == "dur"


def test_kilit_yeni_komut_veya_sinyalle_acilmaz():
    m = motor(sorumlu())
    m.sorumlu_sinyali(0, 0, 1)
    assert sor(m, 2.5, 1).karar == "dur"
    assert not m.sorumluyu_onayla(2.6)           # telefon hâlâ sessiz: onay geçmez
    for i in range(2, 6):
        assert m.sorumlu_sinyali(1.0 + i, 1.0 + i, i)
        assert sor(m, 1.0 + i, i).kural == ("b1",)
    assert m.sorumluyu_onayla(6.1)
    assert sor(m, 6.1, 9).karar == "gecir"
    assert sor(m, 8.2, 10).karar == "dur"        # onay sonsuz izin değildir


def test_kimse_karar_istemezken_susan_telefon_da_kilitler():
    m = motor(sorumlu())
    m.sorumlu_sinyali(0, 0, 1)
    m.sorumlu_sinyali(5, 5, 2)
    assert sor(m, 5, 1).karar == "dur"


def test_baska_kuralla_en_kisitlayici_kazanir():
    m = motor(sorumlu(3.0), sorumlu(1.0, "b2"), hiz(0.2))
    m.sorumlu_sinyali(0, 0, 1)
    k = sor(m, 0.9, 1)
    assert k.vx == pytest.approx(0.2) and k.kural == ("h1",)
    k = sor(m, 1.1, 2)
    assert k.karar == "dur" and k.kural == ("b2",)


@pytest.mark.parametrize("v", [0.3, 1.0])
def test_tam_hizda_durma_suresi(v):
    """Kural durmayı 2 s'de BAŞLATIR; tam durma gecikme + döngü + v/fren kadar sonradır."""
    s = Sanal(motor(sorumlu(), w=40.0), 2, 4)
    s.m.sorumlu_sinyali(0, 0, 1)
    for _ in range(100):
        s.adim(v)
    p = s.m.profil
    son = max(t for t, _, _, h in s.iz if h > 0.02)
    assert 2.0 < son <= 2.0 + p.gecikme + 2 * p.dongu + v / p.fren + 0.02
    assert max(h for t, _, _, h in s.iz if t < 1.9) == pytest.approx(v)


@pytest.mark.parametrize("kurallar", [(), (sorumlu(etkin=False),)])
def test_kapaliyken_davranis_degismez(kurallar):
    x, y = Sanal(motor(hiz(0.4), *kurallar), 2, 4), Sanal(motor(hiz(0.4)), 2, 4)
    for i in range(100):
        a, b = x.adim(1.0), y.adim(1.0)
        assert a == b and a.vx == pytest.approx(0.4)


KOTU = {
    "sifir": sorumlu(0), "eksi": sorumlu(-1), "cok kisa": sorumlu(0.49), "cok uzun": sorumlu(10.1),
    "yazi": sorumlu("2"), "bool": sorumlu(True), "null": sorumlu(None),
    "fazla alan": {**sorumlu(), "sure": 2}, "nan": sorumlu(float("nan")),
    "eksik alan": {k: v for k, v in sorumlu().items() if k != "en_cok_sessizlik"},
}


@pytest.mark.parametrize("ad", KOTU)
def test_bozuk_kural(ad):
    with pytest.raises(KuralHatasi, match="en_cok_sessizlik|alan|NaN"):
        kurallari_coz(dosya(KOTU[ad]))


def test_uc_degerler_kabul():
    for sn in (0.5, 2, 10):
        kurallari_coz(dosya(sorumlu(sn)))


class Sahte(RobotBaglantisi):
    def __init__(self):
        self.t, self.son = 0.0, None
        self.x, self.v, self.once = 2.0, 0.0, 0.0

    def durum_oku(self, simdi):
        self.x += self.v * (simdi - self.once)
        self.once, self.v = simdi, self.son if isinstance(self.son, float) else 0.0
        return Durum(simdi, self.x, 4, vx=self.v)

    def uygula(self, vx, vy, wz, eklemler):
        self.son = vx

    def dur(self):
        self.son = "dur"


def test_gecit_uzerinden():
    b = Sahte()
    g = Gecit(motor(sorumlu()), b, saat=lambda: b.t)
    sira = iter(range(1, 1000))

    def git(bitis, sinyal):
        while b.t < bitis - 1e-9:
            b.t = round(b.t + 0.05, 6)
            n = next(sira)
            if sinyal:
                g.sorumlu_sinyali(n)
            g.komut_ver(0.5, sira=n)
            k = g.adim()
        return k

    assert git(3.0, True).karar == "gecir"
    assert git(4.9, False).karar == "gecir"
    assert git(5.1, False).kural == ("b1",) and b.son == "dur"
    g.sorumluyu_onayla()
    assert git(5.2, False).karar == "dur"        # telefon yokken onay işe yaramaz
    assert git(6.0, True).karar == "dur"         # telefon döndü ama onay yok
    g.sorumlu_sinyali(1)                         # eski sinyalin tekrarı
    g.sorumluyu_onayla()
    assert g.adim().karar == "dur"               # onaydan önceki komut canlanmaz
    assert git(6.1, True).karar == "gecir" and b.son == 0.5
