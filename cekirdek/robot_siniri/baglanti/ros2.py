"""ROS 2 bağlantısı: /cmd_vel_ham -> Gecit -> /cmd_vel.

GERÇEK ROBOTTA DENENMEDİ. Neyin nasıl sınandığı: belgeler/baglantilar.md

Bu düğüm /cmd_vel konusunun TEK yayıncısı olmalıdır. Başka bir düğüm de oraya
yazabiliyorsa sınırlar atlanır. Burası ikinci yayıncıyı görürse durur ve haber
verir, ama ötekini susturamaz.

rclpy yalnızca bağlantı kurulurken içeri alınır; ROS yoksa paket yine çalışır.
"""
from __future__ import annotations

import math
import sys
import threading
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from ..motor import GELECEK_PAYI, Durum, IkinciKonum, Insan
from .temel import RobotBaglantisi


class BaglantiHatasi(RuntimeError):
    """Robotla konuşulamadı ya da ayar güvenli değil."""


@dataclass(frozen=True)
class MekanKaymasi:
    """Robotun odometri ekseninden kural dosyasındaki mekan eksenine sabit geçiş.

    x, y: odometri başlangıcının mekandaki yeri (m). yon_derece: odometrinin +x
    yönünün mekandaki açısı. Sabittir: odometri kaydıkça sınırlar da kayar.
    """
    x: float
    y: float
    yon_derece: float

    def __post_init__(self):
        for v in (self.x, self.y, self.yon_derece):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError("Mekan kayması sayı olmalı: x, y (metre), yön (derece)")

    def nokta(self, x: float, y: float) -> tuple[float, float]:
        a = math.radians(self.yon_derece)
        c, s = math.cos(a), math.sin(a)
        return self.x + c * x - s * y, self.y + s * x + c * y

    def yon(self, yon: float) -> float:
        a = yon + math.radians(self.yon_derece)
        return math.atan2(math.sin(a), math.cos(a))


class RosSaati:
    """ROS zaman damgasını tek yönlü saate çevirir ve ROS saatinin atlamasını yakalar.

    t = simdi - (ros_simdi - damga). Böylece gecikmiş ya da kayıttan oynatılan mesaj
    varış anıyla değil, kendi yaşıyla görünür. Gönderen başka bilgisayarsa iki
    bilgisayarın saati eşitlenmiş (NTP/chrony) olmalıdır.
    """
    ATLAMA = 0.15       # s; ROS saati ile tek yönlü saat arasındaki ani açılma
    KAYMA = 0.02        # saniyede en çok bu kadar yavaş kaymaya izin ver
    BEKLEME = 0.5       # s; atlamadan sonra veri kabul edilmeyen süre

    def __init__(self):
        self._fark = None
        self._an = None
        self._engel = -math.inf
        self.atlama = 0

    def denetle(self, simdi: float, ros_simdi: float) -> bool:
        """Saat düzgünse True. Atladıysa, durduysa ya da farklı hızda akıyorsa False."""
        fark = simdi - ros_simdi
        if ros_simdi <= 0:                          # benzetim saati henüz gelmedi
            return False
        if self._fark is not None:
            sapma = fark - self._fark
            if abs(sapma) > self.ATLAMA:
                self.atlama += 1
                self._engel = simdi + self.BEKLEME
                self._fark = fark
            else:
                izin = self.KAYMA * max(0.0, simdi - self._an)
                self._fark += min(max(sapma, -izin), izin)
        else:
            self._fark = fark
        self._an = simdi
        return simdi >= self._engel

    @staticmethod
    def cevir(simdi: float, ros_simdi: float, damga: float) -> float | None:
        """Damga boşsa ya da gelecekteyse None: uydurma zaman verilmez."""
        yas = ros_simdi - damga
        if damga <= 0 or yas < -GELECEK_PAYI:
            return None
        return simdi - yas


def _saniye(stamp) -> float:
    return stamp.sec + stamp.nanosec * 1e-9


def _yon(q) -> float | None:
    """Dördeyden z ekseni açısı. Birim uzunlukta değilse None."""
    n = q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w
    if not abs(n - 1.0) < 0.05:                     # NaN da buraya düşer
        return None
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def _rclpy():
    try:
        import rclpy
        return rclpy
    except ImportError as h:
        raise BaglantiHatasi(
            "ROS 2 bulunamadı (rclpy yok). ROS 2 kurulu bir terminalde önce "
            "'source /opt/ros/<sürüm>/setup.bash' çalıştırın.") from h


class Ros2Baglantisi(RobotBaglantisi):
    def __init__(self, kayma: MekanKaymasi, *, ham_konu="/cmd_vel_ham", cikis_konusu="/cmd_vel",
                 odom_konusu="/odom", insan_konusu: str | None = None,
                 odom_cercevesi="odom", mekan_cercevesi="mekan",
                 ham_damgali=False, cikis_damgali=False, govde_cercevesi="base_link",
                 benzetim=False, varis_zamanini_kabul_et=False,
                 dugum_adi="robot_siniri", saat=time.monotonic,
                 olculen_zaman_asimi: float | None = None,
                 ikinci_konu: str | None = None, ikinci_kayma: MekanKaymasi | None = None,
                 ikinci_cercevesi: str | None = None, ikinci_tur="odometri"):
        """
        olculen_zaman_asimi: /cmd_vel kesilince sürücünün robotu kaç saniyede durdurmaya
            başladığı. Robotta ölçün; boşsa geçit uyarır.
        insan_konusu: geometry_msgs/PoseArray, her poz bir insan. Boş liste "bakıldı, kimse
            yok" demektir. frame_id mekan_cercevesi ya da odom_cercevesi olmalı.
        ham_damgali / cikis_damgali: True ise TwistStamped, değilse Twist.
        varis_zamanini_kabul_et: damgasız Twist'te ara katman gönderim zamanı vermiyorsa varış
            anını kullan. O durumda yolda geciken komut taze görünür.
        ikinci_konu: odom_konusu'ndan BAĞIMSIZ ikinci konum kaynağı (isteğe bağlı). Verilirse zorunlu
            olur: gelmez, susar, 0,5 s'den eskir ya da başka çerçevede gelirse robot durur.
            ikinci_tur "odometri" (nav_msgs/Odometry) ya da "poz" (geometry_msgs/PoseStamped);
            ikinci_cercevesi mesajın frame_id'si; ikinci_kayma o çerçevenin mekandaki yeri,
            birincininkinden AYRI ölçülmeli. Bağımsızlık koşulları: belgeler/baglantilar.md
        """
        if not isinstance(kayma, MekanKaymasi):
            raise ValueError("Odometriden mekana geçiş verilmedi: kayma=MekanKaymasi(x, y, yon_derece)")
        if ikinci_konu is not None:
            if not isinstance(ikinci_kayma, MekanKaymasi) or not ikinci_cercevesi:
                raise ValueError("İkinci konum kaynağı için ikinci_kayma ve ikinci_cercevesi de verilmeli")
            if ikinci_tur not in ("odometri", "poz"):
                raise ValueError("ikinci_tur 'odometri' ya da 'poz' olmalı")
        elif ikinci_kayma is not None or ikinci_cercevesi is not None:
            raise ValueError("ikinci_konu verilmeden ikinci kaynak ayarı verildi")
        self.ikinci_kaynak = ikinci_konu is not None
        self._ikinci_kayma, self._ikinci_c = ikinci_kayma, ikinci_cercevesi
        self.zaman_asimi = olculen_zaman_asimi
        rclpy = _rclpy()
        from geometry_msgs.msg import PoseArray, PoseStamped, Twist, TwistStamped
        from nav_msgs.msg import Odometry
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.parameter import Parameter
        from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
        from rclpy.signals import SignalHandlerOptions

        self.kayma, self._saat = kayma, saat
        self._odom_c, self._mekan_c = odom_cercevesi, mekan_cercevesi
        self._ham_damgali, self._cikis_damgali = ham_damgali, cikis_damgali
        self._govde, self._varis_kabul = govde_cercevesi, varis_zamanini_kabul_et
        self._Cikis = TwistStamped if cikis_damgali else Twist
        self._kilit = threading.Lock()
        self._ros_saati = RosSaati()
        self._durum: Durum | None = None
        self._insan: tuple | None = None            # (insanlar, t)
        self._ikinci: IkinciKonum | None = None
        self._son_damga: dict[str, float] = {}
        self._sira = 0
        self._gecit = None
        self._ip_hatasi: Exception | None = None
        self._kapandi = False
        self.atilan: Counter = Counter()            # atılan mesajlar: neden -> sayı

        # Ayrı bağlam ve işaret yakalayıcısız: Ctrl+C geldiğinde rclpy kendiliğinden
        # kapanırsa son "dur" gönderilemez.
        self._baglam = rclpy.context.Context()
        rclpy.init(context=self._baglam, signal_handler_options=SignalHandlerOptions.NO)
        try:
            ek = [Parameter("use_sim_time", value=True)] if benzetim else []
            self._dugum = rclpy.create_node(dugum_adi, context=self._baglam, parameter_overrides=ek)
            if self._dugum.get_parameter("use_sim_time").value and not benzetim:
                raise BaglantiHatasi("use_sim_time açık. Gerçek robotta kapatın; "
                                     "benzetimse benzetim=True verin.")
            self._cikis_adi = self._dugum.resolve_topic_name(cikis_konusu)
            if self._dugum.resolve_topic_name(ham_konu) == self._cikis_adi:
                raise BaglantiHatasi("Ham komut konusu ile çıkış konusu aynı olamaz")
            # Giriş: en taze tek mesaj. BEST_EFFORT, RELIABLE yayıncıyla da eşleşir ve
            # kaybolan eski mesajı yeniden istemez.
            giris = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=1,
                               reliability=ReliabilityPolicy.BEST_EFFORT,
                               durability=DurabilityPolicy.VOLATILE)
            # Çıkış: RELIABLE, çünkü RELIABLE isteyen sürücü BEST_EFFORT yayını almaz.
            # Kuyruk 1. Ömür (lifespan) bilerek yok: saatler kaymışsa "dur"u da düşürür.
            cikis = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=1,
                               reliability=ReliabilityPolicy.RELIABLE,
                               durability=DurabilityPolicy.VOLATILE)
            self._yayin = self._dugum.create_publisher(self._Cikis, cikis_konusu, cikis)
            self._dugum.create_subscription(Odometry, odom_konusu, self._odom_geldi, giris)
            self._konum_adi, self._ikinci_adi = self._dugum.resolve_topic_name(odom_konusu), None
            if ikinci_konu is not None:
                self._ikinci_adi = self._dugum.resolve_topic_name(ikinci_konu)
                if self._ikinci_adi == self._konum_adi:
                    raise BaglantiHatasi("İki konum kaynağı aynı konu olamaz: birbirini denetleyemezler")
                self._dugum.create_subscription(Odometry if ikinci_tur == "odometri" else PoseStamped,
                                                ikinci_konu, self._ikinci_geldi, giris)
            if insan_konusu:
                self._dugum.create_subscription(PoseArray, insan_konusu, self._insan_geldi, giris)
            self._dugum.create_subscription(TwistStamped if ham_damgali else Twist, ham_konu,
                                            self._ham_geldi, giris)
            self._yurutucu = SingleThreadedExecutor(context=self._baglam)
            self._yurutucu.add_node(self._dugum)
        except Exception:
            self._baglam.try_shutdown()
            raise
        self._ip = threading.Thread(target=self._cevir_dur, name="robot_siniri_ros2", daemon=True)
        self._ip.start()

    def gecide_bagla(self, gecit) -> None:
        """Gelen ham komutların verileceği geçit."""
        self._gecit = gecit

    def _cevir_dur(self):
        try:
            while not self._kapandi and self._baglam.ok():
                self._yurutucu.spin_once(timeout_sec=0.1)
        except Exception as h:      # noqa: BLE001 - durum_oku bildirir, robot durur
            self._ip_hatasi = h

    # ---- zaman --------------------------------------------------------------
    def _simdi(self) -> tuple[float, float]:
        return self._saat(), self._dugum.get_clock().now().nanoseconds * 1e-9

    def _saat_duzgun(self) -> tuple[float, float, bool]:
        simdi, ros = self._simdi()
        with self._kilit:
            once = self._ros_saati.atlama
            iyi = self._ros_saati.denetle(simdi, ros)
            if self._ros_saati.atlama != once:
                # Eski saatle damgalanan her şey geçersiz.
                self._durum = self._insan = self._ikinci = None
                self._son_damga.clear()
        return simdi, ros, iyi

    def _damga(self, ad: str, damga: float) -> float | None:
        """Mesajın tek yönlü saatteki ölçüm anı; kullanılamıyorsa None."""
        simdi, ros, iyi = self._saat_duzgun()
        if not iyi:
            self.atilan[f"{ad}: ROS saati atladı"] += 1
            return None
        t = RosSaati.cevir(simdi, ros, damga)
        if t is None:
            self.atilan[f"{ad}: damga boş ya da gelecekte"] += 1
            return None
        if damga <= self._son_damga.get(ad, -math.inf):
            self.atilan[f"{ad}: eski mesaj yeniden geldi"] += 1
            return None
        self._son_damga[ad] = damga
        return t

    # ---- gelen mesajlar -----------------------------------------------------
    def _odom_geldi(self, m):
        yon = _yon(m.pose.pose.orientation)
        if m.header.frame_id.lstrip("/") != self._odom_c:
            self.atilan[f"odom: beklenmeyen çerçeve '{m.header.frame_id[:40]}'"] += 1
            return
        if m.child_frame_id.lstrip("/") == self._odom_c:
            self.atilan["odom: hız gövde ekseninde değil"] += 1
            return
        if yon is None:
            self.atilan["odom: yön bozuk"] += 1
            return
        t = self._damga("odom", _saniye(m.header.stamp))
        if t is None:
            return
        x, y = self.kayma.nokta(m.pose.pose.position.x, m.pose.pose.position.y)
        v, w = m.twist.twist.linear, m.twist.twist.angular
        d = Durum(t=t, x=x, y=y, yon=self.kayma.yon(yon), vx=v.x, vy=v.y, wz=w.z)
        with self._kilit:
            self._durum = d

    def _ikinci_geldi(self, m):
        if m.header.frame_id.lstrip("/") != self._ikinci_c:
            self.atilan[f"ikinci konum: beklenmeyen çerçeve '{m.header.frame_id[:40]}'"] += 1
            return
        p = m.pose.pose if hasattr(m.pose, "pose") else m.pose
        yon = _yon(p.orientation)
        if yon is None:
            self.atilan["ikinci konum: yön bozuk"] += 1
            return
        t = self._damga("ikinci konum", _saniye(m.header.stamp))
        if t is None:
            return
        q = IkinciKonum(t, *self._ikinci_kayma.nokta(p.position.x, p.position.y), self._ikinci_kayma.yon(yon))
        with self._kilit:
            self._ikinci = q

    def _insan_geldi(self, m):
        cerceve = m.header.frame_id.lstrip("/")
        if cerceve not in (self._mekan_c, self._odom_c):
            self.atilan[f"insan: beklenmeyen çerçeve '{cerceve[:40]}'"] += 1
            return
        t = self._damga("insan", _saniye(m.header.stamp))
        if t is None:
            return
        # Mesajda hız yok: None verilir, motor hızlı yürüyüş varsayar.
        noktalar = [(p.position.x, p.position.y) for p in m.poses]
        if cerceve == self._odom_c:
            noktalar = [self.kayma.nokta(*n) for n in noktalar]
        with self._kilit:
            self._insan = (tuple(Insan(x, y) for x, y in noktalar), t)

    def _ham_geldi(self, m, bilgi):
        """Twist'te damga da sıra da yoktur. Damga yerine ara katmanın GÖNDERİM zamanı
        kullanılır (rclpy MessageInfo). Sıra ise burada sayılır: yalnızca motorun aynı komutu
        iki kez almamasını sağlar, kaybolan komutu göstermez."""
        if self._ham_damgali:
            t = self._damga("komut", _saniye(m.header.stamp))
            m = m.twist
        else:
            # Gönderim zamanı sistem saatindedir (benzetim saatinde değil).
            damga = (bilgi.get("source_timestamp") or 0) * 1e-9
            simdi = self._saat()
            if damga > 0:
                t = RosSaati.cevir(simdi, time.time_ns() * 1e-9, damga)
                if t is None:
                    self.atilan["komut: gönderim zamanı gelecekte"] += 1
            elif self._varis_kabul:
                t = simdi
            else:
                t = None
                self.atilan["komut: ara katman gönderim zamanı vermiyor"] += 1
        if t is None or self._gecit is None:
            return
        self._sira += 1
        self._gecit.komut_ver(m.linear.x, m.linear.y, m.angular.z, t=t, sira=self._sira)

    # ---- arayüz -------------------------------------------------------------
    def durum_oku(self, simdi: float) -> Durum | None:
        if self._ip_hatasi is not None or not self._ip.is_alive():
            raise BaglantiHatasi(f"ROS 2 dinleme durdu: {self._ip_hatasi or 'iplik bitti'}")
        _, _, iyi = self._saat_duzgun()
        with self._kilit:
            d, insan, ikinci = self._durum, self._insan, self._ikinci
        if d is None or not iyi:
            return None
        return Durum(t=d.t, x=d.x, y=d.y, yon=d.yon, vx=d.vx, vy=d.vy, wz=d.wz,
                     insanlar=insan[0] if insan else None, insan_t=insan[1] if insan else None,
                     saat=datetime.now(), ikinci=ikinci, ikinci_bekleniyor=self.ikinci_kaynak)

    def kaynak_uyarilari(self) -> list[str]:
        """İki konum kaynağının bağımsız OLMADIĞINI gösteren işaretler. Yalnız doğrudan bağları ve
        şu an keşfedilmiş düğümleri görür: boş liste "bağımsızlar" demek DEĞİLDİR."""
        if self._ikinci_adi is None:
            return []
        n, u = self._dugum, []
        adlar = lambda liste: {f"{b.node_namespace.rstrip('/')}/{b.node_name}" for b in liste}  # noqa: E731
        ya, yb = (adlar(n.get_publishers_info_by_topic(k)) for k in (self._konum_adi, self._ikinci_adi))
        da, db = (adlar(n.get_subscriptions_info_by_topic(k)) for k in (self._konum_adi, self._ikinci_adi))
        if ya & yb:
            u.append(f"İki konum kaynağını da aynı düğüm yayınlıyor ({', '.join(sorted(ya & yb))}): "
                     "aynı hatayı yapabilirler")
        if (ya & db) or (yb & da):
            u.append(f"Bir konum kaynağı öbürünü dinliyor ({', '.join(sorted((ya & db) | (yb & da)))}): "
                     "bağımsız değiller, birinin hatası öbürüne geçer")
        if self._ikinci_kayma == self.kayma:
            u.append("İki kaynağın başlangıç yeri aynı sayılarla verildi: o ölçü yanlışsa ikisi birden "
                     "kayar ve bu GÖRÜLMEZ. İkisini ayrı ayrı ölçün")
        return u

    def baska_yayincilar(self) -> list[str]:
        """Çıkış konusuna yazan öteki düğümler. Yalnızca keşfedilenler görünür."""
        ben = self._dugum.get_fully_qualified_name()
        adlar = [f"{b.node_namespace.rstrip('/')}/{b.node_name}"
                 for b in self._dugum.get_publishers_info_by_topic(self._cikis_adi)]
        if ben in adlar:
            adlar.remove(ben)
        return adlar

    def _yayinla(self, vx, vy, wz):
        m = self._Cikis()
        t = m
        if self._cikis_damgali:
            m.header.stamp = self._dugum.get_clock().now().to_msg()
            m.header.frame_id = self._govde
            t = m.twist
        t.linear.x, t.linear.y, t.angular.z = float(vx), float(vy), float(wz)
        self._yayin.publish(m)

    def uygula(self, vx: float, vy: float, wz: float, eklemler: dict) -> None:
        if self._kapandi:
            raise BaglantiHatasi("ROS 2 bağlantısı kapalı")
        if eklemler:
            raise BaglantiHatasi("Bu bağlantı yalnızca /cmd_vel gönderir, eklem süremez")
        baskalari = self.baska_yayincilar()
        if baskalari:
            raise BaglantiHatasi(f"{self._cikis_adi} konusuna başka düğüm de yazıyor: "
                                 f"{', '.join(baskalari)}. Sınırlar atlanabilir")
        self._yayinla(vx, vy, wz)

    def dur(self) -> None:
        """Sıfır hız yayınlar. Nasıl yavaşlayacağı robotun sürücüsüne bağlıdır."""
        if not self._kapandi:
            self._yayinla(0.0, 0.0, 0.0)

    def kapat(self) -> None:
        if self._kapandi:
            return
        try:
            for _ in range(3):
                self.dur()
                time.sleep(0.05)
        finally:
            self._kapandi = True
            self._ip.join(1.0)
            self._yurutucu.shutdown(timeout_sec=1.0)
            self._dugum.destroy_node()
            self._baglam.try_shutdown()


def ana(argv=None) -> int:
    """python -m robot_siniri.baglanti.ros2 --kurallar kurallar.json --kayma 1.0 2.0 90"""
    import argparse
    import json
    import signal

    from ..gecit import Gecit
    from ..kayit import Kayit
    from ..motor import Motor, RobotProfili

    a = argparse.ArgumentParser(description="Robot Sınırı ROS 2 düğümü (prototip, "
                                "sertifikalı güvenlik ürünü değildir)")
    a.add_argument("--kurallar", required=True)
    a.add_argument("--kayma", required=True, nargs=3, type=float, metavar=("X", "Y", "DERECE"),
                   help="odometri başlangıcının mekandaki yeri ve yönü")
    a.add_argument("--kayit", default="olaylar.jsonl")
    a.add_argument("--profil", help="RobotProfili alanlarını içeren JSON dosyası")
    a.add_argument("--ham", default="/cmd_vel_ham")
    a.add_argument("--cikis", default="/cmd_vel")
    a.add_argument("--odom", default="/odom")
    a.add_argument("--insan", help="PoseArray konusu; verilmezse insan algılama yok sayılır")
    a.add_argument("--ham-damgali", action="store_true")
    a.add_argument("--cikis-damgali", action="store_true")
    a.add_argument("--zaman-asimi", type=float,
                   help="komut kesilince robotun kaç saniyede durmaya başladığı (robotta ölçülmüş)")
    a.add_argument("--odom-cercevesi", default="odom", help="--odom mesajının frame_id'si")
    a.add_argument("--ikinci", help="bağımsız ikinci konum konusu; verilirse gelmeden robot kalkmaz")
    a.add_argument("--ikinci-tur", default="odometri", choices=("odometri", "poz"))
    a.add_argument("--ikinci-cercevesi", help="ikinci konum mesajının frame_id'si")
    a.add_argument("--ikinci-kayma", nargs=3, type=float, metavar=("X", "Y", "DERECE"),
                   help="o çerçevenin mekandaki yeri ve yönü; --kayma'dan ayrı ölçülmüş")
    a.add_argument("--benzetim", action="store_true", help="use_sim_time")
    # "--ros-args ..." kısmını (launch dosyasının eklediği yeniden adlandırmalar) rclpy okur.
    _rclpy()
    from rclpy.utilities import remove_ros_args
    s = a.parse_args(remove_ros_args(args=sys.argv)[1:] if argv is None else argv)

    profil = RobotProfili()
    if s.profil:
        with open(s.profil, encoding="utf-8") as f:
            profil = RobotProfili(**json.load(f))
    motor = Motor.dosyadan(s.kurallar, profil)
    if motor.kural_ozeti is None:
        a.error(f"kural dosyası geçersiz, düğüm başlatılmadı: {motor.kural_hatasi}")
    bitti = threading.Event()
    for isaret in (signal.SIGINT, signal.SIGTERM):
        signal.signal(isaret, lambda *_: bitti.set())
    b = Ros2Baglantisi(MekanKaymasi(*s.kayma), ham_konu=s.ham, cikis_konusu=s.cikis,
                       odom_konusu=s.odom, insan_konusu=s.insan, ham_damgali=s.ham_damgali,
                       cikis_damgali=s.cikis_damgali, benzetim=s.benzetim,
                       olculen_zaman_asimi=s.zaman_asimi, odom_cercevesi=s.odom_cercevesi,
                       ikinci_konu=s.ikinci, ikinci_tur=s.ikinci_tur, ikinci_cercevesi=s.ikinci_cercevesi,
                       ikinci_kayma=MekanKaymasi(*s.ikinci_kayma) if s.ikinci_kayma else None)
    gecit = Gecit(motor, b, Kayit(s.kayit))
    b.gecide_bagla(gecit)
    for u in gecit.uyarilar:
        print("UYARI:", u, flush=True)
    gecit.baslat()
    son_neden, hata_sayisi, denildi = None, 0, set()
    try:
        while not bitti.wait(0.2):
            k = gecit.son_karar
            if k is not None and k.neden != son_neden:
                son_neden = k.neden
                print(f"{k.karar}: {k.neden}", flush=True)
            for u in [*b.kaynak_uyarilari(), *(f"Atılan mesaj: {n}" for n in tuple(b.atilan) if n.startswith("ikinci"))]:
                if u not in denildi:
                    denildi.add(u)
                    print("UYARI:", u, flush=True)
            if gecit.hatalar and len(gecit.hatalar) != hata_sayisi:
                hata_sayisi = len(gecit.hatalar)
                print("HATA:", gecit.hatalar[-1], flush=True)
    finally:
        gecit.bitir()
        b.kapat()
    return 0


if __name__ == "__main__":
    raise SystemExit(ana())
