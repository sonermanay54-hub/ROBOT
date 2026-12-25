"""Saldırgan incelemede bulunan açıklar bir daha açılmasın (inceleme/bulgular.md)."""
import math
import threading
import time
from datetime import timezone

import pytest
from ortak import *
from robot_siniri import Gecit, Kayit, dogrula, kurallari_coz
from robot_siniri import geometri as g
from robot_siniri import motor as cekirdek
from robot_siniri.baglanti.temel import RobotBaglantisi


class Robot(RobotBaglantisi):
    def __init__(self, okuma=0.0):
        self.c, self.okuma = [], okuma

    def durum_oku(self, simdi):
        time.sleep(self.okuma)
        return Durum(simdi, 5, 4)

    def uygula(self, vx, vy, wz, eklemler):
        self.c.append((vx, eklemler))

    def dur(self):
        self.c.append("dur")


@pytest.mark.parametrize("yas", [0, 2, 4, 6, 9])
@pytest.mark.parametrize("ivme", [0.8, 2.0, 10.0])
@pytest.mark.parametrize("ileri", [5, 9, 12])
def test_y1_kose_kesme(yas, ivme, ileri):
    c = [[5.7, 5.52], [8.7, 5.52], [8.7, 9], [5.7, 9]]
    s = Sanal(motor(yasak(c), w=20, d=20), 5, 5, hizlanma=ivme)
    gecmis = []
    for i in range(ileri + 12):
        gecmis.append(s.durum())
        s.adim(1.0 if i < ileri else 0.0, 0.0 if i < ileri else 1.0, durum=gecmis[max(0, i - yas)])
    for _ in range(40):
        s.adim(0.0)
    assert min(g.bolge_sinir_uzakligi([(x, y)], c) for _, x, y, _ in s.iz) >= 0.45


@pytest.mark.parametrize("ara", [0.05, 0.10])
def test_y4_izin_verilen_en_uzun_dongu(ara):
    s = Sanal(motor(), 3, 4)
    for i in range(300):
        s.adim(1.0)
        for _ in range(round((ara - 0.05) / s.dt)):
            s._fizik()
    assert max(p[1] for p in s.iz) <= 9.52


def test_y2_takilan_kayittan_sonra_eski_komut_gitmez():
    class Yavas:
        def ekle(self, *a, **k): time.sleep(0.4)
        def olay(self, *a, **k): pass
    r = Robot()
    gt = Gecit(motor(), r, Yavas())
    gt.komut_ver(1.0); gt.baslat(); time.sleep(0.15); gt.bitir(); time.sleep(0.6)
    assert r.c[-1] == "dur" and sum(c != "dur" for c in r.c) <= 1


def test_y2_karar_sirasinda_durdurma():
    r = Robot()
    gt = Gecit(motor(), r)
    asil = gt.motor.karar_ver

    def araya_gir(*a):
        k = asil(*a)
        gt._robotu_durdur()
        return k
    gt.motor.karar_ver = araya_gir
    gt.komut_ver(1.0)
    assert gt.adim().karar == "dur" and set(r.c) == {"dur"}


def test_y3_yavas_okuma_bayat_sayilir():
    r = Robot(okuma=0.7)
    gt = Gecit(motor(), r)
    gt.komut_ver(1.0)
    assert gt.adim().karar == "dur" and set(r.c) == {"dur"}


@pytest.mark.parametrize("t", [1_000_001.0, 1.8e9])
def test_o1_uzun_acik_kalan_makine(t):
    assert motor().karar_ver(t, Durum(t, 5, 4), Komut(.5, t=t, sira=1)).karar == "gecir"


def test_o2_kural_yenilenince_eklem_yeni_siniri_asmaz():
    m, a, en = motor(eklem(-45, 90)), 0.0, 0.0
    for i in range(80):
        t = i * .05
        if i == 9:
            m.kurallari_degistir(kurallari_coz(dosya(eklem(-45, 30))))
        k = m.karar_ver(t, Durum(t, 5, 4, eklemler={OMUZ: a}, eklem_t=t), Komut(t=t, sira=i, eklemler={OMUZ: 80.}))
        a += max(-3, min(3, k.eklemler[OMUZ] - a))
        en = max(en, a)
    assert en <= 27.01


def test_o3_yon_sicramasi_ve_kayan_konum():
    m = motor()
    m.karar_ver(0, Durum(0, 5, 4), Komut(.1, t=0, sira=1))
    assert m.karar_ver(.05, Durum(.05, 5, 4, math.pi), Komut(.1, t=.05, sira=2)).karar == "dur"
    m = motor()
    k = [m.karar_ver(i * .05, Durum(i * .05, 3 + .1 * i, 4), Komut(.3, t=i * .05, sira=i)).karar for i in range(20)]
    assert k[-1] == "dur"


def test_o4_hiz_bilinmiyorsa_durur():
    assert motor().karar_ver(0, cekirdek.Durum(0, 5, 4), Komut(.5, t=0, sira=1)).karar == "dur"


def test_o5_en_buyuk_dosya_donguye_sigar():
    def alan_(i):
        return yasak([[1.9 * i + .9 + .8 * math.cos(a / 100 * math.pi), 2 + .8 * math.sin(a / 100 * math.pi)]
                      for a in range(200)], f"y{i}")
    m = motor(*[alan_(i) for i in range(5)])
    assert m.kural_ozeti
    bas = time.perf_counter()
    for i in range(10):
        m.karar_ver(i * .05, Durum(i * .05, 5, 3.6), Komut(1, -1, t=i * .05, sira=i))
    assert (time.perf_counter() - bas) / 10 < 0.15          # yavaş makinede de aşırı büyümesin
    assert motor(*[alan_(i) for i in range(6)]).kural_ozeti is None


def _satir(yol):
    with Kayit(yol) as ky:
        k = Komut(.1, t=0, sira=1)
        ky.ekle(0, k, motor().karar_ver(0, Durum(0, 5, 4), k), (5, 4))


def test_o6_yinelenen_anahtar_ve_derin_satir(tmp_path):
    y = tmp_path / "o.jsonl"
    _satir(y)
    y.write_bytes(b'{"karar": "dur", "konum": [99, 99], ' + y.read_bytes()[1:])
    assert not dogrula(y)["gecerli"]
    y.write_bytes(b"[" * 200000 + b"\n")
    assert not dogrula(y)["gecerli"]


def test_o7_disk_dolup_acilinca_kayit_surer(tmp_path):
    y = tmp_path / "o.jsonl"
    ky = Kayit(y, aralik=0)
    kr = lambda i: (i, Komut(.1), cekirdek.Karar("dur", 0, 0, 0, (), "x"), None)
    ky.ekle(*kr(0))
    gercek = ky._f

    class Dolu:
        def write(self, b):
            gercek.write(b[:7])
            return 7
        def __getattr__(self, a): return getattr(gercek, a)
    ky._f = Dolu()
    with pytest.raises(OSError):
        ky.ekle(*kr(1))
    ky._f = gercek
    ky.ekle(*kr(2)); ky.kapat()
    assert dogrula(y)["gecerli"] and dogrula(y)["satir"] == 2


def test_d1_dev_saat_hata_firlatmaz():
    assert motor().karar_ver(10 ** 400, Durum(0, 5, 4), Komut(.5, t=0, sira=1)).karar == "dur"


def test_d2_ayni_sirayla_baska_komut():
    m, a = motor(), Komut(.1, t=0, sira=1)
    m.karar_ver(0, Durum(0, 5, 4), a)
    assert m.yeniden_degerlendir(.05, Durum(.05, 5, 4), a).karar == "gecir"
    assert m.yeniden_degerlendir(.1, Durum(.1, 5, 4), Komut(-1, t=0, sira=1)).karar == "dur"


def test_d3_kumanda_degisimi():
    m = motor()
    m.karar_ver(0, Durum(0, 5, 4), Komut(.1, t=0, sira=10 ** 9))
    assert m.karar_ver(.1, Durum(.1, 5, 4), Komut(.1, t=.1, sira=1)).karar == "dur"
    m.kumanda_degisti()
    assert m.karar_ver(.2, Durum(.2, 5, 4), Komut(.1, t=.2, sira=1)).karar == "gecir"


def test_d4_taban_duvarda_dururken_kol_oynar():
    r = Robot()
    r.durum_oku = lambda t: Durum(t, 9.49, 4, eklemler={OMUZ: 0.0}, eklem_t=t)
    gt = Gecit(motor(eklem(-45, 90)), r)
    gt.komut_ver(1.0, eklemler={OMUZ: 20.0})
    k = gt.adim()
    assert k.karar == "dur" and r.c[-1][0] == 0 and r.c[-1][1][OMUZ] > 0


@pytest.mark.parametrize("kisiler", [(i for i in ()), {}, "", 0])
def test_d6_insan_listesi_turu(kisiler):
    d = Durum(0, 5, 4, insanlar=kisiler, insan_t=0)
    assert motor(insan()).karar_ver(0, d, Komut(.5, t=0, sira=1)).karar == "dur"


def test_d7_dilimli_saat():
    z = datetime(2026, 12, 25, 19, 30, tzinfo=timezone.utc)
    k = motor(saat("22:00", "08:00")).karar_ver(0, Durum(0, 5, 4, saat=z), Komut(.5, t=0, sira=1))
    assert k.karar == "dur"


def test_d9_ters_giden_ve_donen_robot_alarm_verir():
    for olc in (dict(vx=-.6), dict(wz=.9)):
        m, alarm = motor(), None
        for i in range(60):
            t = i * .05
            d = Durum(t, 5 + olc.get("vx", 0) * t, 4, olc.get("wz", 0) * t, **olc)
            alarm = alarm or m.karar_ver(t, d, Komut(.5, t=t, sira=i)).alarm
        assert alarm


def test_yaklasirken_dur_kalk_yapmaz():
    s = Sanal(motor(), 3, 4)
    v = [s.adim(1.0).vx for _ in range(300)]
    assert sum((a > 0) != (b > 0) for a, b in zip(v, v[1:])) == 1 and max(p[1] for p in s.iz) > 9.4


def test_erisim_sinira_girmez():
    p = RobotProfili(erisim=0.85)
    s = Sanal(motor(profil=p), 5, 4)
    for _ in range(300):
        s.adim(1.0)
    assert max(q[1] for q in s.iz) <= 10 - 0.85


def test_kisi_konum_hatasi_sayilir():
    d = lambda pay: Durum(0, 5, 4, insanlar=(Insan(6.8, 4, 0.0, pay),), insan_t=0)
    k = Komut(.1, t=0, sira=1)
    assert motor(insan()).karar_ver(0, d(0.3), k).karar == "dur"
    assert motor(insan()).karar_ver(0, d(0.0), k).neden != motor(insan()).karar_ver(0, d(0.3), k).neden


def test_es_zamanli_dugme_ve_komut():
    r = Robot()
    gt = Gecit(motor(), r)
    gt.baslat()
    son = time.monotonic() + 0.6

    def yolla():
        while time.monotonic() < son:
            gt.komut_ver(0.5); time.sleep(0.002)
    ip = threading.Thread(target=yolla); ip.start()
    time.sleep(0.2); gt.durdur(); n = len(r.c); ip.join()
    assert any(c != "dur" for c in r.c[:n]) and all(c == "dur" for c in r.c[n:])
    gt.bitir()


def test_dur_gonderilemezse_alarm_ve_neden_yazilir():
    r = Robot()
    r.dur = lambda: (_ for _ in ()).throw(OSError("kablo"))
    k = Gecit(motor(), r).adim()
    assert k.karar == "dur" and k.neden == "Yeni komut gelmiyor" and "gönderilemedi" in k.alarm
