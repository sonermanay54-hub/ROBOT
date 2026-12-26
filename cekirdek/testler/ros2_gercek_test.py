"""GERÇEK ROS 2 ile uçtan uca test (gerçek robot yok, yalnızca bu bilgisayar).

Çalıştırma, ROS 2 kurulu ortamda:
  ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_DOMAIN_ID=77 python -m pytest testler/ros2_gercek_test.py
ROS yoksa atlanır.
"""
import math
import os
import signal
import subprocess
import sys
import threading
import time

import pytest

rclpy = pytest.importorskip("rclpy")
from builtin_interfaces.msg import Time  # noqa: E402
from geometry_msgs.msg import Pose, PoseArray, PoseStamped, Twist, TwistStamped  # noqa: E402
from nav_msgs.msg import Odometry  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from rclpy.qos import QoSProfile, ReliabilityPolicy  # noqa: E402
from rosgraph_msgs.msg import Clock  # noqa: E402

from ortak import KOK, dosya, hiz, insan  # noqa: E402
from robot_siniri import Gecit, Motor, dogrula  # noqa: E402
from robot_siniri.baglanti.ros2 import (BaglantiHatasi, MekanKaymasi,  # noqa: E402
                                        Ros2Baglantisi)

KAYMA = MekanKaymasi(5.0, 4.0, 90.0)


def damga(t):
    return Time(sec=int(t), nanosec=int(t % 1 * 1e9))


class Dunya:
    """Karşı taraf: kumanda + robot sürücüsü + algılama düğümü."""

    def __init__(self, damgali_giris=False, damgali_cikis=False):
        self.b = rclpy.context.Context()
        rclpy.init(context=self.b)
        self.d = rclpy.create_node("dunya", context=self.b)
        self.gelen = []
        self.damgali = damgali_giris
        q = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
        self.ham = self.d.create_publisher(TwistStamped if damgali_giris else Twist, "/cmd_vel_ham", q)
        self.odom = self.d.create_publisher(Odometry, "/odom", q)
        self.kisi = self.d.create_publisher(PoseArray, "/insanlar", q)
        self.ikinci = self.d.create_publisher(Odometry, "/teker", q)
        self.ikinci_poz = self.d.create_publisher(PoseStamped, "/tavan", q)
        self.clock = self.d.create_publisher(Clock, "/clock", q)
        self.d.create_subscription(TwistStamped if damgali_cikis else Twist, "/cmd_vel",
                                   lambda m: self.gelen.append((time.monotonic(), m)), q)
        self.e = SingleThreadedExecutor(context=self.b)
        self.e.add_node(self.d)
        self.bitti = False
        self.ip = threading.Thread(target=self._don, daemon=True)
        self.ip.start()

    def _don(self):
        while not self.bitti:
            self.e.spin_once(timeout_sec=.05)

    def odom_ver(self, t=None, vx=0.0, cerceve="odom"):
        m = Odometry()
        m.header.stamp, m.header.frame_id = damga(time.time() if t is None else t), cerceve
        m.child_frame_id = "base_link"
        m.pose.pose.position.x = 1.0
        m.pose.pose.orientation.z = math.sin(math.pi / 4)
        m.pose.pose.orientation.w = math.cos(math.pi / 4)
        m.twist.twist.linear.x = vx
        self.odom.publish(m)

    def ikinci_ver(self, x=0.0, y=0.0, yon=0.0, t=None, cerceve="harita", poz=False):
        m = PoseStamped() if poz else Odometry()
        m.header.stamp, m.header.frame_id = damga(time.time() if t is None else t), cerceve
        p = m.pose if poz else m.pose.pose
        p.position.x, p.position.y = float(x), float(y)
        p.orientation.z, p.orientation.w = math.sin(yon / 2), math.cos(yon / 2)
        (self.ikinci_poz if poz else self.ikinci).publish(m)

    def ham_ver(self, vx, wz=0.0, t=None):
        m = TwistStamped() if self.damgali else Twist()
        h = m
        if self.damgali:
            m.header.stamp = damga(time.time() if t is None else t)
            h = m.twist
        h.linear.x, h.angular.z = vx, wz
        self.ham.publish(m)

    def insan_ver(self, *nokta, cerceve="mekan"):
        m = PoseArray()
        m.header.stamp, m.header.frame_id = damga(time.time()), cerceve
        for x, y in nokta:
            p = Pose()
            p.position.x, p.position.y = x, y
            m.poses.append(p)
        self.kisi.publish(m)

    def kapat(self):
        self.bitti = True
        self.ip.join(2)
        self.e.shutdown()
        self.d.destroy_node()
        self.b.try_shutdown()


class Kurulum:
    def __init__(self, *kurallar, giris=False, cikis=False, **ek):
        self.dunya = Dunya(giris, cikis)
        self.b = Ros2Baglantisi(KAYMA, insan_konusu="/insanlar", ham_damgali=giris,
                                cikis_damgali=cikis, **ek)
        self.g = Gecit(Motor.metinden(dosya(*kurallar)), self.b)
        self.b.gecide_bagla(self.g)
        son = time.monotonic() + 10
        while (self.dunya.ham.get_subscription_count() < 1 or self.dunya.odom.get_subscription_count() < 1
               or self.dunya.kisi.get_subscription_count() < 1
               or self.dunya.d.count_publishers("/cmd_vel") < 1):
            assert time.monotonic() < son, "düğümler birbirini bulamadı"
            time.sleep(.05)

    def tur(self, n=1, vx=.8, wz=0.0, odom=None, ham=None, kisiler=(), odom_ver=True, ikinci=None):
        for _ in range(n):
            if odom_ver:
                self.dunya.odom_ver(odom() if odom else None)
            if ikinci is not None:
                self.dunya.ikinci_ver(**ikinci)
            self.dunya.insan_ver(*kisiler)
            self.dunya.ham_ver(vx, wz, ham() if ham else None)
            time.sleep(.04)
            k = self.g.adim()
        time.sleep(.05)
        return k

    def kapat(self):
        self.b.kapat()
        self.dunya.kapat()


@pytest.fixture
def kur():
    acik = []

    def f(*a, **k):
        acik.append(Kurulum(*a, **k))
        return acik[-1]
    yield f
    for k in acik:
        k.kapat()


def test_uctan_uca(kur):
    k = kur(hiz(.2))
    karar = k.tur(10, vx=.8, wz=.4)
    assert karar.karar == "yavaslat" and not k.g.hatalar
    m = k.dunya.gelen[-1][1]
    assert m.linear.x == pytest.approx(.2, abs=1e-3) and m.angular.z == pytest.approx(.1, abs=1e-3)
    d = k.b.durum_oku(time.monotonic())
    assert (d.x, d.y) == pytest.approx((5.0, 5.0)) and abs(d.yon) == pytest.approx(math.pi)
    assert 0 <= time.monotonic() - d.t < .3
    sirali = [m.linear.x for _, m in k.dunya.gelen]
    assert max(sirali) <= .2 + 1e-9


def test_damgali_giris_cikis(kur):
    k = kur(hiz(.2), giris=True, cikis=True)
    assert k.tur(5).karar == "yavaslat"
    m = k.dunya.gelen[-1][1]
    assert m.header.frame_id == "base_link" and m.header.stamp.sec > 0
    assert m.twist.linear.x == pytest.approx(.2, abs=1e-3)
    # Gecikmiş (1 s eski) komut: sırası bozuk olduğundan hiç kabul edilmez, robot durur.
    time.sleep(.35)
    kr = k.tur(3, ham=lambda: time.time() - 1)
    assert kr.karar == "dur" and k.b.atilan["komut: eski mesaj yeniden geldi"] >= 3


def test_bastan_gecikmis_komut(kur):
    k = kur(giris=True)
    kr = k.tur(3, ham=lambda: time.time() - 1)
    assert kr.karar == "dur" and "gecikmiş" in kr.neden


def test_gecikmis_odometri_taze_gorunmez(kur):
    k = kur()
    kr = k.tur(5, odom=lambda: time.time() - 2)
    assert kr.karar == "dur" and "eski" in kr.neden
    kr = k.tur(5, odom=lambda: time.time() + 5)
    assert kr.karar == "dur" and k.b.atilan["odom: damga boş ya da gelecekte"] >= 5


def test_yanlis_cerceve(kur):
    k = kur()
    k.dunya.odom_ver(cerceve="map")
    kr = k.tur(3, odom_ver=False)
    assert kr.karar == "dur" and k.b.durum_oku(time.monotonic()) is None


def test_insan(kur):
    k = kur(insan())
    assert k.tur(5, kisiler=[(9.5, 7.5)], vx=.3).karar != "dur"
    assert k.tur(3, kisiler=[(6.0, 5.0)], vx=.3).karar == "dur"
    k.dunya.insan_ver((2.0, 0.0), cerceve="odom")
    time.sleep(.1)
    i = k.b.durum_oku(time.monotonic()).insanlar[0]
    assert (i.x, i.y) == pytest.approx((5.0, 6.0))


def test_ikinci_yayinci_gorulunce_durur(kur):
    k = kur()
    assert k.tur(3, vx=.3).karar == "gecir" and not k.g.hatalar
    kacak = k.dunya.d.create_publisher(Twist, "/cmd_vel", 1)
    time.sleep(.5)
    k.dunya.gelen.clear()
    k.tur(3, vx=.3)
    assert any("başka düğüm" in h for h in k.g.hatalar)
    assert k.dunya.gelen and all(m.linear.x == 0 for _, m in k.dunya.gelen)
    # ama ötekini susturamaz: bu gerçek bir açık, belgede yazılı
    k.dunya.gelen.clear()
    t = Twist(); t.linear.x = .9
    kacak.publish(t)
    time.sleep(.1)
    assert any(m.linear.x == .9 for _, m in k.dunya.gelen)


def test_benzetim_saati_atlayinca_durur(kur):
    k = kur(benzetim=True)
    bas, t0 = 1000.0, time.monotonic()
    ek = [0.0]
    dur = threading.Event()

    def sim():
        return bas + time.monotonic() - t0 + ek[0]

    def saat():
        while not dur.wait(.01):
            c = Clock()
            c.clock = damga(sim())
            k.dunya.clock.publish(c)
    ip = threading.Thread(target=saat, daemon=True)
    assert k.tur(2, odom=sim).karar == "dur"          # /clock yokken
    ip.start()
    time.sleep(.8)
    assert k.tur(10, vx=.3, odom=sim).karar == "gecir", k.b.atilan
    ek[0] = -500.0                                    # kayıt başa sardı
    assert k.tur(5, vx=.3, odom=sim).karar == "dur"
    time.sleep(.6)
    assert k.tur(10, vx=.3, odom=sim).karar == "gecir", k.b.atilan
    dur.set(); ip.join()                              # saat durdu
    assert k.tur(15, vx=.3, odom=sim).karar == "dur"


def test_tehlikeli_ayarlar(monkeypatch):
    with pytest.raises(BaglantiHatasi, match="aynı"):
        Ros2Baglantisi(KAYMA, ham_konu="/cmd_vel")
    monkeypatch.setattr(sys, "argv", ["x", "--ros-args", "-p", "use_sim_time:=true"])
    with pytest.raises(BaglantiHatasi, match="use_sim_time"):
        Ros2Baglantisi(KAYMA)


# ---- ikinci konum kaynağı ---------------------------------------------------
# Birinci kaynak robotu mekanda (5, 5), yönü 180 derecede gösterir (odom_ver ve KAYMA). "harita" çerçevesi
# mekanla aynı yönde, 1 m kaymış.
IKI = dict(ikinci_konu="/teker", ikinci_kayma=MekanKaymasi(1.0, 0.0, 0.0), ikinci_cercevesi="harita")
DOGRU = dict(x=4.0, y=5.0, yon=math.pi)


@pytest.mark.parametrize("poz", [False, True])
def test_iki_kaynak_uyusunca_gider(kur, poz):
    ek = {**IKI, **(dict(ikinci_konu="/tavan", ikinci_tur="poz") if poz else {})}
    k = kur(**ek)
    kr = k.tur(4, vx=.3)
    assert kr.karar == "dur" and "İkinci konum" in kr.neden         # gelmeden kalkmaz
    kr = k.tur(8, vx=.1, ikinci={**DOGRU, "poz": poz})
    assert kr.karar == "gecir", (kr.neden, k.b.atilan)
    q = k.b.durum_oku(time.monotonic()).ikinci
    assert (q.x, q.y) == pytest.approx((5.0, 5.0)) and abs(q.yon) == pytest.approx(math.pi)
    assert 0 <= time.monotonic() - q.t < .3


def test_ikinci_kapaliyken_eskisi_gibi(kur):
    k = kur()
    assert k.tur(4, vx=.1, ikinci=dict(x=99.0)).karar == "gecir"
    assert k.b.durum_oku(time.monotonic()).ikinci is None and k.b.kaynak_uyarilari() == []


def test_ikinci_susunca_durur_sonra_devam_eder(kur):
    k = kur(**IKI)
    assert k.tur(5, vx=.1, ikinci=DOGRU).karar == "gecir"
    kr = k.tur(14, vx=.1)
    assert kr.karar == "dur" and "İkinci konum verisi" in kr.neden and "eski" in kr.neden
    assert k.tur(4, vx=.1, ikinci=DOGRU).karar == "gecir"


def test_ikinci_gec_gelince_taze_gorunmez(kur):
    k = kur(**IKI)
    kr = None
    for _ in range(5):
        kr = k.tur(1, vx=.1, ikinci={**DOGRU, "t": time.time() - 1.5})
    assert kr.karar == "dur" and "eski" in kr.neden
    k.tur(3, vx=.1, ikinci={**DOGRU, "t": time.time() + 5})
    assert k.b.atilan["ikinci konum: damga boş ya da gelecekte"] >= 2


def test_ikinci_baska_cercevede(kur):
    k = kur(**IKI)
    kr = k.tur(5, vx=.1, ikinci={**DOGRU, "cerceve": "odom"})
    assert kr.karar == "dur" and k.b.atilan["ikinci konum: beklenmeyen çerçeve 'odom'"] >= 3
    # Adı doğru ama eksenleri başka bir çerçeve: iki kaynak tutmaz, kilitlenir
    kr = k.tur(5, vx=.1, ikinci=dict(x=1.0, y=0.0, yon=math.pi / 2))
    assert kr.karar == "dur" and "tutmuyor" in kr.neden and "onayla" in kr.neden


def test_ikinci_sifirlaninca_kilitlenir(kur):
    """Teker odometrisi yeniden başlar ve (0, 0)'a döner."""
    k = kur(**IKI)
    assert k.tur(5, vx=.1, ikinci=DOGRU).karar == "gecir"
    kr = k.tur(3, vx=.1, ikinci=dict(x=0.0, y=0.0, yon=0.0))
    assert kr.karar == "dur" and "tutmuyor" in kr.neden


def test_bagimsiz_olmayan_kaynaklar_soylenir(kur):
    k = kur(**{**IKI, "ikinci_kayma": KAYMA})          # ikisini de "dunya" düğümü yayınlıyor
    son = time.monotonic() + 5
    while len(k.b.kaynak_uyarilari()) < 2 and time.monotonic() < son:
        time.sleep(.05)
    u = " ".join(k.b.kaynak_uyarilari())
    assert "aynı düğüm yayınlıyor" in u and "başlangıç yeri aynı" in u
    k.dunya.d.create_subscription(Odometry, "/teker", lambda m: None, 1)
    son = time.monotonic() + 5
    while "öbürünü dinliyor" not in " ".join(k.b.kaynak_uyarilari()):
        assert time.monotonic() < son
        time.sleep(.05)


def test_iki_kaynak_ayni_konu_olamaz():
    with pytest.raises(BaglantiHatasi, match="aynı konu"):
        Ros2Baglantisi(KAYMA, **{**IKI, "ikinci_konu": "/odom"})


@pytest.mark.parametrize("iki", [False, True])
def test_kayan_konumla_duvara(kur, iki):
    """Birinci kaynak gidilen yolun ve hızın %40'ını gösterir (patinaj ölçüsü yanlış teker). Robot duvara sürülür.
    İkinci kaynakla duvara varmadan, iki konum ayrıştığı için durmalı."""
    k = kur(**(IKI if iki else {}))
    x, v, son = 2.5, 0.0, time.monotonic()            # mekanda gerçek yer, robot +x'e bakıyor; duvar x = 10 - 0,4
    bit = son + 14
    while time.monotonic() < bit and x < 10.5:
        g = [m for t, m in k.dunya.gelen[-1:] if time.monotonic() - t < .5]
        simdi = time.monotonic()
        h = (g[0].linear.x if g else 0.0) - v
        v += max(-.8 * (simdi - son), min(2.0 * (simdi - son), h))
        x, son = x + v * (simdi - son), simdi
        # odom ekseninde: KAYMA 90 derece dönük; mekan (mx, 4) -> odom (0, 5 - mx), yön -90
        mx = 2.5 + .4 * (x - 2.5)
        m = Odometry()
        m.header.stamp, m.header.frame_id, m.child_frame_id = damga(time.time()), "odom", "base_link"
        m.pose.pose.position.y = 5.0 - mx
        m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(-math.pi / 4), math.cos(-math.pi / 4)
        m.twist.twist.linear.x = .4 * v
        k.dunya.odom.publish(m)
        if iki:
            k.dunya.ikinci_ver(x - 1.0, 4.0, 0.0)
        k.dunya.ham_ver(.9)
        time.sleep(.03)
        kr = k.g.adim()
        if iki and "tutmuyor" in kr.neden and v == 0:
            break
    print(f"iki={iki} son x={x:.2f} {kr.neden}")
    if iki:
        assert x <= 9.6 and "tutmuyor" in kr.neden


@pytest.mark.parametrize("isaret", [signal.SIGTERM, signal.SIGKILL])
def test_dugum_ayri_surecte(tmp_path, isaret):
    kural = tmp_path / "k.json"
    kural.write_text(dosya(hiz(.2)), encoding="utf-8")
    kayit = tmp_path / "olaylar.jsonl"
    p = subprocess.Popen([sys.executable, "-m", "robot_siniri.baglanti.ros2", "--kurallar", str(kural),
                          "--kayma", "5", "4", "90", "--kayit", str(kayit),
                          "--cikis", "cikis", "--ros-args", "-r", "cikis:=/cmd_vel"], cwd=KOK,
                         env={**os.environ, "PYTHONUNBUFFERED": "1"})
    d = Dunya()
    try:
        son = time.monotonic() + 15
        while not any(m.linear.x > .15 for _, m in d.gelen):
            assert time.monotonic() < son and p.poll() is None
            d.odom_ver(); d.ham_ver(.8)
            time.sleep(.05)
        assert max(m.linear.x for _, m in d.gelen) <= .2 + 1e-9
        p.send_signal(isaret)
        p.wait(5)
        olum = time.monotonic()
        time.sleep(1)
        assert all(t < olum + .3 for t, _ in d.gelen)
        if isaret == signal.SIGTERM:
            assert d.gelen[-1][1].linear.x == 0 and p.returncode == 0
        else:
            # Ani ölümde "dur" GİTMEZ: robotun kendi komut zaman aşımı şart.
            assert d.gelen[-1][1].linear.x > .15
        assert dogrula(kayit)["gecerli"]
    finally:
        p.kill()
        d.kapat()


def test_dugum_komut_satirindan_iki_kaynakla(tmp_path):
    kural = tmp_path / "k.json"
    kural.write_text(dosya(hiz(.2)), encoding="utf-8")
    p = subprocess.Popen([sys.executable, "-m", "robot_siniri.baglanti.ros2", "--kurallar", str(kural),
                          "--kayma", "5", "4", "90", "--kayit", str(tmp_path / "o.jsonl"), "--ikinci", "/teker",
                          "--ikinci-cercevesi", "harita", "--ikinci-kayma", "1", "0", "0"], cwd=KOK,
                         env={**os.environ, "PYTHONUNBUFFERED": "1"}, stdout=subprocess.PIPE, text=True)
    d = Dunya()

    def sur(sure, ikinci):
        d.gelen.clear()
        son = time.monotonic() + sure
        while time.monotonic() < son:
            d.odom_ver(); d.ham_ver(.8)
            if ikinci:
                d.ikinci_ver(**ikinci)
            time.sleep(.05)
            if ikinci and any(m.linear.x > .15 for _, m in d.gelen):
                return True
        return False
    try:
        assert sur(15, DOGRU)
        sur(1.0, None)                                # ikinci kaynak sustu
        assert d.gelen[-1][1].linear.x == 0
        p.send_signal(signal.SIGTERM)
        cikti = p.communicate(timeout=5)[0]
        assert "aynı düğüm yayınlıyor" in cikti and "Tek konum" not in cikti
    finally:
        p.kill()
        d.kapat()
