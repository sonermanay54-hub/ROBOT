"""Robot bağlantılarının testleri. Hiçbiri gerçek robota bağlanmaz.

Üç katman var:
  1. Taklit SDK ile mantık testleri (her yerde çalışır).
  2. Taklidin imzaları gerçek unitree_sdk2py ile aynı mı? (paket kuruluysa)
  3. Gerçek SDK ve gerçek DDS ile, yalnızca "lo" üzerinde iki süreç: sahte robot + biz.
Gerçek ROS 2 testi: ros2_gercek_test.py
"""
import importlib
import inspect
import json
import math
import subprocess
import sys
import time
import types
from dataclasses import replace
from pathlib import Path

import pytest

from ortak import KOK, OMUZ, dosya, eklem, hiz, insan
from robot_siniri import Gecit, IkinciKonum, Insan, Motor, RobotProfili
from robot_siniri.baglanti import ros2, unitree
from robot_siniri.baglanti.ros2 import BaglantiHatasi, MekanKaymasi, RosSaati
from robot_siniri.baglanti.unitree import (G1_EKLEMLER, SaatEsleyici, UnitreeG1, UnitreeGo2,
                                           g1_kol_eklemleri)

KAYMA = MekanKaymasi(5.0, 4.0, 90.0)


# ---- ortak parçalar -------------------------------------------------------------
def test_kayma():
    assert KAYMA.nokta(1.0, 0.0) == pytest.approx((5.0, 5.0))
    assert KAYMA.yon(math.pi) == pytest.approx(-math.pi / 2)
    with pytest.raises(ValueError):
        MekanKaymasi(0, float("nan"), 0)


def test_ros_saati_gecikeni_eski_gosterir():
    assert RosSaati.cevir(100.0, 5000.0, 4999.6) == pytest.approx(99.6)
    assert RosSaati.cevir(100.0, 5000.0, 5001.0) is None        # gelecekten
    assert RosSaati.cevir(100.0, 5000.0, 0.0) is None           # damgasız


@pytest.mark.parametrize("sicrama", [10.0, -10.0])
def test_ros_saati_atlama(sicrama):
    r = RosSaati()
    assert r.denetle(1.0, 1000.0) and r.denetle(1.1, 1000.1)
    assert not r.denetle(1.2, 1000.2 + sicrama)
    assert not r.denetle(1.5, 1000.5 + sicrama)
    assert r.denetle(1.8, 1000.8 + sicrama)
    assert r.atlama == 1


@pytest.mark.parametrize("oran", [0.0, 0.5, 2.0])
def test_ros_saati_baska_hizda_akarsa_durur(oran):
    r = RosSaati()
    son = [r.denetle(i * 0.05, 1000.0 + oran * i * 0.05) for i in range(100)]
    assert not any(son[40:])


def test_ros_saati_kucuk_kaymaya_dayanir():
    r = RosSaati()
    assert all(r.denetle(i * 0.05, 1000.0 + 1.005 * i * 0.05) for i in range(20000))


def test_ros_yoksa_acik_hata(monkeypatch):
    monkeypatch.setitem(sys.modules, "rclpy", None)
    with pytest.raises(BaglantiHatasi, match="ROS 2 bulunamadı"):
        ros2.Ros2Baglantisi(KAYMA)


def test_esleyici_gecikme_ve_tekrar():
    e = SaatEsleyici()
    assert e.cevir(50.0, 100.0) == pytest.approx(100.0)
    assert e.cevir(50.1, 100.4) == pytest.approx(100.1, abs=1e-3)     # 0,3 s geç geldi
    assert e.cevir(50.1, 100.5) is None                               # yinelenen
    assert e.cevir(50.05, 100.5) is None                              # geriye giden
    assert e.cevir(51.5, 101.495) == pytest.approx(101.495)           # daha hızlı mesaj: yeni taban


# ---- taklit SDK ------------------------------------------------------------------
class SahteKanal:
    aboneler, yazilan = {}, []

    def ChannelFactoryInitialize(id: int = 0, networkInterface: str = None):
        SahteKanal.acilan = (id, networkInterface)

    class ChannelSubscriber:
        def __init__(self, name: str, type):
            self.ad = name

        def Init(self, handler=None, queueLen: int = 0):
            SahteKanal.aboneler[self.ad] = handler
            self.kuyruk = queueLen

        def Close(self):
            SahteKanal.aboneler.pop(self.ad, None)

    class ChannelPublisher:
        def __init__(self, name: str, type):
            self.ad = name

        def Init(self):
            pass

        def Write(self, sample, timeout: float = None):
            SahteKanal.yazilan.append((self.ad, {i: (c.q, c.kp, c.kd) for i, c in
                                                 enumerate(sample.motor_cmd)}, sample.crc))
            return True

        def Close(self):
            pass


class SahteIstemci:
    """İki istemci (hız ve dur) aynı robota bağlıdır: çağrı listesi ve hata kodu ortak."""
    class son:
        cagri, kod = [], 0

    cagri = property(lambda self: SahteIstemci.son.cagri)
    kod = property(lambda self: SahteIstemci.son.kod)

    def SetTimeout(self, timeout: float):
        self.sure = timeout

    def Init(self):
        pass


class SahteLoco(SahteIstemci):
    def SetVelocity(self, vx: float, vy: float, omega: float, duration: float = 1.0):
        self.cagri.append(("SetVelocity", vx, vy, omega, duration))
        return self.kod


class SahteSport(SahteIstemci):
    def __init__(self, enableLease: bool = False):
        pass

    def Move(self, vx: float, vy: float, vyaw: float):
        self.cagri.append(("Move", vx, vy, vyaw))
        return self.kod

    def StopMove(self):
        self.cagri.append(("StopMove",))
        return self.kod


class SahteCRC:
    def Crc(self, msg):
        return 7


def _bos_lowcmd():
    N = types.SimpleNamespace
    return N(motor_cmd=[N(mode=0, q=0., dq=0., tau=0., kp=0., kd=0.) for _ in range(35)], crc=0)


TAKLIT = {
    "unitree_sdk2py.core.channel": {
        "ChannelFactoryInitialize": SahteKanal.ChannelFactoryInitialize,
        "ChannelSubscriber": SahteKanal.ChannelSubscriber,
        "ChannelPublisher": SahteKanal.ChannelPublisher},
    "unitree_sdk2py.idl.unitree_go.msg.dds_": {"SportModeState_": object},
    "unitree_sdk2py.idl.unitree_hg.msg.dds_": {"LowCmd_": object, "LowState_": object},
    "unitree_sdk2py.idl.default": {"unitree_hg_msg_dds__LowCmd_": _bos_lowcmd},
    "unitree_sdk2py.utils.crc": {"CRC": SahteCRC},
    "unitree_sdk2py.g1.loco.g1_loco_client": {"LocoClient": SahteLoco},
    "unitree_sdk2py.go2.sport.sport_client": {"SportClient": SahteSport},
}


@pytest.fixture
def sdk(monkeypatch):
    SahteIstemci.son.cagri, SahteIstemci.son.kod = [], 0
    for ad, icerik in TAKLIT.items():
        parcalar = ad.split(".")
        for i in range(1, len(parcalar)):
            ust = ".".join(parcalar[:i])
            if not getattr(sys.modules.get(ust), "taklit", False):
                m = types.ModuleType(ust)
                m.taklit, m.__path__ = True, []
                monkeypatch.setitem(sys.modules, ust, m)
        m = types.ModuleType(ad)
        m.__dict__.update(icerik, taklit=True)
        monkeypatch.setitem(sys.modules, ad, m)
        setattr(sys.modules[".".join(parcalar[:-1])], parcalar[-1], m)
    SahteKanal.aboneler, SahteKanal.yazilan = {}, []


class Saat:
    t = 100.0

    def __call__(self):
        return self.t


def konum_mesaji(damga, x=0., y=0., yon=0., vx=0., vy=0., wz=0.):
    N = types.SimpleNamespace
    return N(stamp=N(sec=int(damga), nanosec=round((damga % 1) * 1e9)), position=[x, y, .7],
             velocity=[vx, vy, 0.], yaw_speed=wz, imu_state=N(rpy=[0., 0., yon]))


def eklem_mesaji(tik, **aci):
    q = [0.0] * 35
    for ad, derece in aci.items():
        q[G1_EKLEMLER[ad]] = math.radians(derece)
    N = types.SimpleNamespace
    return N(tick=tik, motor_state=[N(q=v) for v in q])


def g1(saat=None, **ek):
    return UnitreeG1("lo", KAYMA, saat=saat or Saat(), **ek)


# ---- G1 --------------------------------------------------------------------------
def test_zorunlu_ayarlar(sdk):
    with pytest.raises(ValueError, match="ağ arayüzü"):
        UnitreeG1("", KAYMA)
    with pytest.raises(ValueError, match="kayma"):
        UnitreeG1("lo", None)
    with pytest.raises(TypeError):
        UnitreeGo2("lo", KAYMA)                       # hiz_ekseni zorunlu
    with pytest.raises(ValueError, match="hiz_ekseni"):
        UnitreeGo2("lo", KAYMA, hiz_ekseni="bilmem")
    with pytest.raises(ValueError, match="komut_suresi"):
        g1(komut_suresi=864000.0)
    with pytest.raises(ValueError):
        g1(kol_serbestlik=27)


def test_kurulum_hareket_gondermez(sdk):
    g1(kol_serbestlik=29)
    assert SahteIstemci.son.cagri == [] and SahteKanal.yazilan == []


def test_g1_konum_ve_hiz_ekseni(sdk):
    s = Saat()
    b = g1(s)
    assert b.durum_oku(s.t) is None
    # Odometride +y'ye bakıyor ve +y'ye gidiyor: gövdede ileri.
    SahteKanal.aboneler["rt/odommodestate"](konum_mesaji(9.0, 1, 0, math.pi / 2, 0, .4, .1))
    d = b.durum_oku(s.t)
    assert (d.x, d.y) == pytest.approx((5, 5))
    assert abs(d.yon) == pytest.approx(math.pi)
    assert (d.vx, d.vy, d.wz) == pytest.approx((.4, 0, .1))
    assert d.t == 100.0 and d.insanlar is None


def test_g1_damga(sdk):
    s = Saat()
    b = g1(s)
    al = SahteKanal.aboneler["rt/odommodestate"]
    al(konum_mesaji(0.0))
    assert b.durum_oku(s.t) is None and b.atilan
    al(konum_mesaji(9.0))
    s.t = 101.0
    al(konum_mesaji(9.2))                             # 0,8 s gecikmiş
    assert b.durum_oku(s.t).t == pytest.approx(100.2, abs=1e-3)
    b.saati_yeniden_esle()
    assert b.durum_oku(s.t) is None
    assert g1(s, varis_zamanini_kabul_et=True)
    SahteKanal.aboneler["rt/odommodestate"](konum_mesaji(0.0))


def test_bozuk_mesaj_ipligi_oldurmez(sdk):
    b = g1()
    SahteKanal.aboneler["rt/odommodestate"](object())
    assert b.durum_oku(100.0) is None and sum(b.atilan.values()) == 1


def test_g1_komut_ve_hata_kodu(sdk):
    b = g1()
    b.uygula(.3, 0, .1, {})
    b.dur(); b.dur()
    assert SahteIstemci.son.cagri == [("SetVelocity", .3, 0, .1, .5)] + [("SetVelocity", 0, 0, 0, 1.0)] * 2
    SahteIstemci.son.kod = 3104
    with pytest.raises(BaglantiHatasi, match="yanıt vermedi"):
        b.uygula(.3, 0, 0, {})
    with pytest.raises(BaglantiHatasi, match="3104"):
        b.dur()


def test_kapandiktan_sonra_komut_yok(sdk):
    b = g1()
    b.kapat(); b.kapat()
    n = len(SahteIstemci.son.cagri)
    with pytest.raises(BaglantiHatasi, match="kapalı"):
        b.uygula(.3, 0, 0, {})
    b.dur()
    assert len(SahteIstemci.son.cagri) == n


def test_g1_eklem_tablosu():
    assert len(G1_EKLEMLER) == 29 and sorted(G1_EKLEMLER.values()) == list(range(29))
    assert G1_EKLEMLER[OMUZ] == 22 and G1_EKLEMLER["left_elbow_joint"] == 18
    assert len(g1_kol_eklemleri(29)) == 14 and len(g1_kol_eklemleri(23)) == 10
    assert "right_wrist_yaw_joint" not in g1_kol_eklemleri(23)


@pytest.mark.parametrize("ad,metin", [("sag_omuz", "eklem yok"), ("left_knee_joint", "sürülemez"),
                                      ("waist_yaw_joint", "sürülemez"),
                                      ("left_wrist_yaw_joint", "sürülemez")])
def test_g1_yanlis_eklem(sdk, ad, metin):
    b = g1(kol_serbestlik=23)
    with pytest.raises(BaglantiHatasi, match=metin):
        b.uygula(0, 0, 0, {ad: 10})
    assert SahteIstemci.son.cagri == [] and SahteKanal.yazilan == []


def test_g1_kol_kapaliyken(sdk):
    with pytest.raises(BaglantiHatasi, match="Kol sürme kapalı"):
        g1().uygula(0, 0, 0, {OMUZ: 10})


def test_g1_kol(sdk):
    s = Saat()
    b = g1(s, kol_serbestlik=29)
    with pytest.raises(BaglantiHatasi, match="devralınmadı"):
        b.uygula(0, 0, 0, {OMUZ: 10})
    SahteKanal.aboneler["rt/lowstate"](eklem_mesaji(1, **{OMUZ: 5, "left_elbow_joint": 40}))
    SahteKanal.aboneler["rt/odommodestate"](konum_mesaji(9.0))
    d = b.durum_oku(s.t)
    assert d.eklemler[OMUZ] == pytest.approx(5) and d.eklem_t == s.t
    s.t += 0.1
    SahteKanal.aboneler["rt/lowstate"](eklem_mesaji(1, **{OMUZ: 9}))      # tick aynı: yeni değil
    assert b.durum_oku(s.t).eklem_t == 100.0
    b.uygula(0, 0, 0, {OMUZ: 10})
    konu, m, crc = SahteKanal.yazilan[-1]
    assert konu == "rt/arm_sdk" and crc == 7 and m[29][0] == 1.0
    assert m[22] == pytest.approx((math.radians(10), 60, 1.5))
    assert m[18][0] == pytest.approx(math.radians(40))      # komutsuz kol yerinde tutulur
    assert all(m[i][1] == 60 for i in range(12, 29)) and all(m[i][1] == 0 for i in range(12))
    b.dur()                                                 # dur kolu serbest bırakmaz
    assert SahteKanal.yazilan[-1][1][22] == m[22]
    b.kol_birak(0.02)
    assert SahteKanal.yazilan[-1][1][29][0] == 0.0


def test_dusuren_islev_hic_cagrilmaz():
    import ast
    agac = ast.parse(Path(unitree.__file__).read_text(encoding="utf-8"))
    cagrilan = {d.attr for d in ast.walk(agac) if isinstance(d, ast.Attribute)}
    assert not cagrilan & {"Damp", "ZeroTorque", "SetFsmId", "StandDown", "Sit", "SwitchJoystick"}


# ---- Go2 -------------------------------------------------------------------------
def test_go2(sdk):
    b = UnitreeGo2("lo", KAYMA, hiz_ekseni="govde", saat=Saat())
    SahteKanal.aboneler["rt/sportmodestate"](konum_mesaji(9.0, yon=1.0, vx=.4))
    assert b.durum_oku(100.0).vx == pytest.approx(.4)
    b.uygula(.3, .1, 0, {})
    b.uygula(0, 0, 0, {})
    assert SahteIstemci.son.cagri == [("Move", .3, .1, 0), ("StopMove",)]
    with pytest.raises(BaglantiHatasi, match="eklem süremez"):
        b.uygula(0, 0, 0, {OMUZ: 1})


# ---- Gecit ile birlikte -------------------------------------------------------------
def test_gecitten_g1(sdk):
    s = Saat()
    kisi = [Insan(9.5, 7.5)]
    b = g1(s, kol_serbestlik=29, insan_kaynagi=lambda: (kisi, s.t))
    m = Motor.metinden(dosya(hiz(.2), insan(), eklem(-45, 90)),
                       RobotProfili(eklemler=g1_kol_eklemleri(29)))
    g = Gecit(m, b, saat=s)
    konum, kol = (SahteKanal.aboneler[k] for k in ("rt/odommodestate", "rt/lowstate"))

    def adim(i, **k):
        s.t = 100 + i * .05
        konum(konum_mesaji(9 + i * .05)); kol(eklem_mesaji(i, **{OMUZ: 0}))
        g.komut_ver(sira=i, **k)
        return g.adim()

    k = adim(1, vx=.8, eklemler={OMUZ: 2})
    assert k.karar == "yavaslat" and SahteIstemci.son.cagri[-1][1] == pytest.approx(.2, abs=1e-3)
    assert SahteKanal.yazilan[-1][1][22][0] == pytest.approx(math.radians(2))
    kisi[:] = [Insan(6.0, 4.0)]
    assert adim(2, vx=.8).karar == "dur"
    assert SahteIstemci.son.cagri[-1] == ("SetVelocity", 0, 0, 0, 1.0)
    assert not g.hatalar
    # Robot yanıt vermeyi keserse hata görünür kalır
    kisi[:] = []
    SahteIstemci.son.kod = 3102
    adim(3, vx=.1)
    assert any("DUR GÖNDERİLEMEDİ" in h for h in g.hatalar)


def _ikinci_surus(s, b, **profil):
    """Robot 0,3 m/s düz gider; adim(i) bir karar döndürür."""
    g = Gecit(Motor.metinden(dosya(), RobotProfili(**profil)), b, saat=s)
    konum = SahteKanal.aboneler["rt/odommodestate"]

    def adim(i):
        s.t = 100 + i * .05
        konum(konum_mesaji(9 + i * .05))
        g.komut_ver(sira=i, vx=.1)
        return g.adim()
    return g, adim


def test_unitree_ikinci_kaynak(sdk):
    s, q = Saat(), {}
    b = g1(s, ikinci_kaynagi=lambda: q.get("v"))
    g, adim = _ikinci_surus(s, b)
    assert not any("Tek konum" in u for u in g.uyarilar)
    k = adim(1)                                       # hiç gelmedi: tek kaynağa düşmez, durur
    assert k.karar == "dur" and "İkinci konum" in k.neden
    d = b.durum_oku(s.t)
    q["v"] = IkinciKonum(s.t + .05, d.x, d.y, d.yon)
    assert adim(2).karar == "gecir"
    for i in range(3, 16):                            # sustu
        k = adim(i)
    assert k.karar == "dur" and "eski" in k.neden
    q["v"] = IkinciKonum(s.t + .05, d.x + .5, d.y, d.yon)    # başka yerde
    k = adim(16)
    assert k.karar == "dur" and "tutmuyor" in k.neden


def test_ikinci_kaynak_kamera_sarmalayicisindan_gecer(sdk):
    """robot-algilama bağlantıyı sarar: ikinci kaynak gelmediyse yine tek kaynağa düşülmemeli."""
    class Sarma:
        zaman_asimi = .1

        def __init__(self, ic): self.ic = ic
        def durum_oku(self, t): return replace(self.ic.durum_oku(t), insanlar=(), insan_t=t)
        def __getattr__(self, ad): return getattr(self.ic, ad)
    s = Saat()
    b = Sarma(g1(s, ikinci_kaynagi=lambda: None))
    b.ikinci_kaynak = False                           # gerçek sarmalayıcıda da temel sınıftan böyle gelir
    g, adim = _ikinci_surus(s, b)
    assert not any("Tek konum" in u for u in g.uyarilar)
    k = adim(1)
    assert k.karar == "dur" and "İkinci konum" in k.neden


def test_ikinci_kaynak_verilmezse_eskisi_gibi(sdk):
    s = Saat()
    b = g1(s)
    g, adim = _ikinci_surus(s, b)
    assert adim(1).karar == "gecir" and b.durum_oku(s.t).ikinci is None and not b.ikinci_kaynak
    assert any("Tek konum" in u for u in g.uyarilar)


@pytest.mark.parametrize("ek", [dict(ikinci_konu="/a"), dict(ikinci_konu="/a", ikinci_kayma=KAYMA),
                                dict(ikinci_konu="/a", ikinci_cercevesi="map"), dict(ikinci_kayma=KAYMA),
                                dict(ikinci_konu="/a", ikinci_kayma=KAYMA, ikinci_cercevesi="map", ikinci_tur="x")])
def test_ros_ikinci_kaynak_eksik_ayar(ek):
    with pytest.raises(ValueError):                   # rclpy'den önce denetlenir
        ros2.Ros2Baglantisi(KAYMA, **ek)


# ---- 2: taklit gerçeğe uyuyor mu? ---------------------------------------------------
def _gercek_sdk():
    try:
        importlib.import_module("unitree_sdk2py.core.channel")
    except ImportError as h:
        pytest.skip(f"gerçek unitree_sdk2py yok: {h}")


def test_taklit_imzalari_gercek_sdk_ile_ayni():
    _gercek_sdk()
    for modul, icerik in TAKLIT.items():
        gercek = importlib.import_module(modul)
        for ad, taklit in icerik.items():
            asil = getattr(gercek, ad)                 # ad gerçekten var
            if taklit is object:
                continue
            if not inspect.isclass(taklit):
                assert list(inspect.signature(taklit).parameters) == \
                    list(inspect.signature(asil).parameters), ad
                continue
            for y, f in inspect.getmembers(taklit, inspect.isfunction):
                a = inspect.signature(f).parameters
                b = inspect.signature(getattr(asil, y)).parameters
                assert [(p.name, p.default) for p in a.values()] == \
                    [(p.name, p.default) for p in b.values()], f"{ad}.{y}"


def test_sdk_varsayimlari_hala_gecerli():
    """Koddaki notların dayandığı kaynak satırları. SDK değişirse burada görülür."""
    _gercek_sdk()
    from unitree_sdk2py.g1.loco import g1_loco_api, g1_loco_client
    from unitree_sdk2py.go2.sport import sport_client
    from unitree_sdk2py.rpc import internal
    L = g1_loco_client.LocoClient
    assert "self.SetVelocity(0., 0., 0.)" in inspect.getsource(L.StopMove)
    assert "return" not in inspect.getsource(L.StopMove)       # hata kodunu atıyor
    assert "return" not in inspect.getsource(L.Move)
    assert "_CallNoReply" in inspect.getsource(sport_client.SportClient.Move)
    assert g1_loco_api.LOCO_SERVICE_NAME == "sport"
    for ad, kod in vars(internal).items():
        if ad.startswith("RPC_ERR"):
            assert kod in unitree._KODLAR, ad


# ---- 3: gerçek DDS, iki süreç, yalnızca lo -------------------------------------------
def _sahte_robot():
    """Ayrı süreç: SDK'nın kendi sunucu sınıfıyla 'sport' servisi ve durum yayını."""
    from unitree_sdk2py.core import channel as k
    from unitree_sdk2py.idl import default as v
    from unitree_sdk2py.idl.unitree_go.msg.dds_ import SportModeState_
    from unitree_sdk2py.idl.unitree_hg.msg.dds_ import LowCmd_, LowState_
    from unitree_sdk2py.rpc.server import Server
    from unitree_sdk2py.utils.crc import CRC
    go2 = sys.argv[2] == "go2"
    k.ChannelFactoryInitialize(int(sys.argv[3]), "lo")

    def yaz(**d):
        print(json.dumps(d), flush=True)

    def isle(api):
        def f(p):
            yaz(api=api, p=json.loads(p), t=time.monotonic())
            return 0, ""
        return f

    s = Server("sport")
    s._SetApiVersion("1.0.0.0")
    for api in (7105, 1003, 1008, 1001):
        s._RegistHandler(api, isle(api), False)
    s.Start()
    durum = k.ChannelPublisher("rt/sportmodestate" if go2 else "rt/odommodestate", SportModeState_)
    eklemler = k.ChannelPublisher("rt/lowstate", LowState_)
    durum.Init(); eklemler.Init()
    if not go2:
        def kol(m):
            yaz(kol=m.motor_cmd[22].q, agirlik=m.motor_cmd[29].q, crc=m.crc == CRC().Crc(m))
        a = k.ChannelSubscriber("rt/arm_sdk", LowCmd_)
        a.Init(kol, 0)
    m, e = v.unitree_go_msg_dds__SportModeState_(), v.unitree_hg_msg_dds__LowState_()
    hz = float(sys.argv[4])
    yaz(hazir=True)
    son = time.monotonic() + 30
    while time.monotonic() < son:
        t = time.time()
        m.stamp.sec, m.stamp.nanosec = int(t), int(t % 1 * 1e9)
        m.position = [1.0, 0.0, 0.7]
        durum.Write(m)
        e.tick += 1
        eklemler.Write(e)
        time.sleep(1 / hz)


@pytest.fixture
def robot(request):
    _gercek_sdk()
    if not Path("/sys/class/net/lo").exists():
        pytest.skip("lo arayüzü yok")
    tur, alan = request.param
    p = subprocess.Popen([sys.executable, __file__, "robot", tur, str(alan), "200"],
                         stdout=subprocess.PIPE, text=True, cwd=KOK)
    satirlar = []
    import threading
    threading.Thread(target=lambda: [satirlar.append(json.loads(s)) for s in p.stdout
                                     if s.startswith("{")], daemon=True).start()
    son = time.monotonic() + 15
    while not satirlar:
        assert time.monotonic() < son and p.poll() is None, "sahte robot açılmadı"
        time.sleep(.05)
    yield types.SimpleNamespace(satirlar=satirlar, surec=p, alan=alan)
    p.kill()
    p.wait()


def _bekle(kosul, sure=5.0):
    son = time.monotonic() + sure
    while time.monotonic() < son:
        if kosul():
            return True
        time.sleep(.02)
    return False


# SDK süreç başına tek DDS alanı açar; iki test de aynı alanı kullanır.
@pytest.mark.parametrize("robot", [("g1", 91)], indirect=True)
def test_gercek_dds_g1(robot):
    b = UnitreeG1("lo", KAYMA, kol_serbestlik=29, dds_alani=robot.alan)
    m = Motor.metinden(dosya(hiz(.2), eklem(-45, 90)), RobotProfili(eklemler=g1_kol_eklemleri(29)))
    g = Gecit(m, b)
    assert _bekle(lambda: b.durum_oku(time.monotonic()) is not None and b._olcum)
    d = b.durum_oku(time.monotonic())
    assert (d.x, d.y) == pytest.approx((5.0, 5.0), abs=1e-5)
    assert time.monotonic() - d.t < 0.1
    sureler = []
    for i in range(10):
        g.komut_ver(vx=.8, sira=i, eklemler={OMUZ: 3})
        t = time.monotonic(); k = g.adim(); sureler.append(time.monotonic() - t)
        assert k.karar == "yavaslat"
        time.sleep(.05)
    assert g.hatalar == []
    hizlar = [s["p"] for s in robot.satirlar if s.get("api") == 7105]
    assert len(hizlar) == 10
    assert hizlar[-1]["velocity"][0] == pytest.approx(.2, abs=1e-3) and hizlar[-1]["duration"] == .5
    kol = [s for s in robot.satirlar if "kol" in s]
    assert kol and kol[-1]["kol"] == pytest.approx(math.radians(3), abs=1e-5)
    assert kol[-1]["agirlik"] == 1.0 and all(s["crc"] for s in kol)
    g.durdur()
    assert _bekle(lambda: robot.satirlar and any(
        s.get("api") == 7105 and s["p"]["velocity"] == [0, 0, 0] for s in robot.satirlar))
    print(f"\ngeçit adımı en uzun {max(sureler) * 1000:.1f} ms")
    # Robot kaybolursa: çağrı kısa sürede döner, hata verir, konum eskir.
    robot.surec.kill()
    robot.surec.wait()
    t = time.monotonic()
    with pytest.raises(BaglantiHatasi):
        b.uygula(.1, 0, 0, {})
    assert time.monotonic() - t < 0.5
    time.sleep(.6)
    g.devam(); g.komut_ver(vx=.1, sira=99)
    k = g.adim()
    assert k.karar == "dur" and "eski" in k.neden
    assert any("DUR GÖNDERİLEMEDİ" in h for h in g.hatalar)


@pytest.mark.parametrize("robot", [("go2", 91)], indirect=True)
def test_gercek_dds_go2(robot):
    b = UnitreeGo2("lo", KAYMA, hiz_ekseni="govde", dds_alani=robot.alan)
    assert _bekle(lambda: b.durum_oku(time.monotonic()) is not None)
    b.uygula(.3, 0, .1, {})
    b.dur()
    assert _bekle(lambda: any(s.get("api") == 1003 for s in robot.satirlar))
    gelen = [(s["api"], s["p"]) for s in robot.satirlar if "api" in s]
    assert gelen == [(1008, {"x": .3, "y": 0.0, "z": .1}), (1003, {})]
    b.kapat()


if __name__ == "__main__" and sys.argv[1:2] == ["robot"]:
    _sahte_robot()
