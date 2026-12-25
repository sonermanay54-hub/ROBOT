import json

import pytest
from ortak import *
from robot_siniri import Gecit, Kayit, dogrula
from robot_siniri.baglanti.temel import RobotBaglantisi


class Sahte(RobotBaglantisi):
    def __init__(self):
        self.t, self.cagri, self.bozuk = 0.0, [], None

    def durum_oku(self, simdi):
        if self.bozuk == "oku":
            raise OSError("kablo")
        return Durum(simdi, 5, 4)

    def uygula(self, vx, vy, wz, eklemler):
        if self.bozuk == "yaz":
            raise OSError("kablo")
        self.cagri.append((vx, vy, wz))

    def dur(self):
        self.cagri.append("dur")


@pytest.fixture
def g_():
    b = Sahte()
    return Gecit(motor(hiz(0.5)), b, saat=lambda: b.t), b


def yaz(yol, n=20):
    m = motor(hiz(0.5))
    with Kayit(yol, aralik=0) as ky:
        for i in range(n):
            t = i * 0.05
            k = Komut(0.1 * (i % 9), t=t, sira=i)
            ky.ekle(t, k, m.karar_ver(t, Durum(t, 5, 4), k), (5, 4))
        return ky.muhur(b"gizli")


def test_kayit_saglam_ve_devam(tmp_path):
    y = tmp_path / "o.jsonl"
    yaz(y); m = yaz(y)
    r = dogrula(y, m, b"gizli")
    assert r["gecerli"] and r["satir"] == 40


def test_kurcalama(tmp_path):
    y = tmp_path / "o.jsonl"
    m = yaz(y)
    asil = y.read_bytes().splitlines(keepends=True)
    for i in range(20):
        for degisik in ([*asil[:i], *asil[i + 1:]],
                        [*asil[:i], asil[i].replace(b'"konum": [5, 4]', b'"konum": [6, 4]'), *asil[i + 1:]],
                        [*asil[:i], asil[i], asil[i], *asil[i + 1:]]):
            y.write_bytes(b"".join(degisik))
            assert not dogrula(y, m)["gecerli"]
            if i < 19:
                assert not dogrula(y)["gecerli"]
    y.write_bytes(b"".join(asil[:-3]))
    assert dogrula(y)["gecerli"]            # bilinen sınır: mühürsüz görülmez
    assert not dogrula(y, m)["gecerli"]
    m2 = dict(m, satir=17)
    assert not dogrula(y, m2, b"gizli")["gecerli"]


def test_nan_komut_kayda_gecer(tmp_path):
    y = tmp_path / "o.jsonl"
    with Kayit(y) as ky:
        k = Komut(float("nan"), t=0, sira=1)
        ky.ekle(0, k, motor().karar_ver(0, Durum(0, 5, 4), k), (5, 4))
    assert dogrula(y)["gecerli"]
    json.loads(y.read_text(encoding="utf-8"), parse_constant=lambda s: pytest.fail(s))


def test_bozuk_kaydin_ustune_yazilmaz(tmp_path):
    y = tmp_path / "o.jsonl"
    y.write_text("çöp\n", encoding="utf-8")
    with pytest.raises(Exception):
        Kayit(y)


def test_gecit_akisi(g_):
    g, b = g_
    assert g.adim().karar == "dur"
    g.komut_ver(1.0, sira=1)
    assert g.adim().vx == pytest.approx(0.5)
    b.t = 0.2
    assert g.adim().vx == pytest.approx(0.5)     # kısa süre yinelenir
    b.t = 0.5
    assert g.adim().karar == "dur"               # komut kesildi
    g.komut_ver(1.0, sira=1)
    assert g.adim().karar == "dur"               # aynı sıra numarası


def test_durdur_dugmesi(g_):
    g, b = g_
    g.komut_ver(0.3, sira=1); g.durdur()
    assert g.adim().kural == ("_kullanici",) and b.cagri[-1] == "dur"
    g.devam()
    assert g.adim().karar == "dur"
    g.komut_ver(0.3, sira=2)
    assert g.adim().karar == "gecir"


def test_baglanti_ve_kayit_bozulursa(g_):
    g, b = g_
    b.bozuk = "oku"; g.komut_ver(0.3, sira=1)
    assert g.adim().karar == "dur" and g.hatalar
    b.bozuk = "yaz"; b.t = 1; g.komut_ver(0.3, sira=2); g.adim()
    assert b.cagri[-1] == "dur"
    b.bozuk = None; b.t = 2

    class Dolu:
        def ekle(self, *a, **k):
            raise OSError("disk dolu")
    g.kayit = Dolu(); g.komut_ver(0.3, sira=3)
    assert g.adim().karar == "dur" and b.cagri[-1] == "dur"


def test_bekci_takilan_donguyu_durdurur():
    import time
    b = Sahte()
    g = Gecit(motor(), b)
    b.durum_oku = lambda simdi: time.sleep(1.0)
    g.baslat(); time.sleep(0.6)
    assert "dur" in b.cagri
    g.bitir()
