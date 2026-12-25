"""Gerçek Nav2 düğümleriyle sınama (benzetim, robot yok).

RoboStack ortamında:  python testler/nav2_gercek.py
Ürettiğimiz dosyalar değiştirilmeden yüklenir. Sınananlar: maske haritaya doğru oturuyor mu, planlayıcı yasak
alanın çevresinden mi dolaşıyor, hız tavanı ve insan mesafesi gerçek komutu kesiyor mu, maske yoksa ne oluyor.
"""
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("ROS_AUTOMATIC_DISCOVERY_RANGE", "LOCALHOST")
os.environ.setdefault("ROS_DOMAIN_ID", str(random.randint(30, 90)))
os.environ.setdefault("RMW_IMPLEMENTATION", "rmw_cyclonedds_cpp")

import rclpy  # noqa: E402
import yaml  # noqa: E402
from geometry_msgs.msg import TransformStamped, Twist  # noqa: E402
from nav2_msgs.action import ComputePathToPose  # noqa: E402
from nav2_msgs.srv import GetCostmap  # noqa: E402
from rclpy.action import ActionClient  # noqa: E402
from sensor_msgs.msg import PointCloud2, PointField  # noqa: E402
from tf2_ros import TransformBroadcaster  # noqa: E402
from yardim import dogru_mu, dosya, hiz, izinli, kutu, yasak  # noqa: E402

from robot_cevirici import nav2  # noqa: E402
from robot_cevirici.ortak import RobotProfili, Yerlesim  # noqa: E402

LIB = Path(sys.prefix) / "lib"
KS = dosya(yasak(*kutu(4, -1, 6, 6)), izinli((0, 0), (10, 0), (10, 8), (0, 8)), hiz(0.5),
           {"tur": "insan_mesafesi", "yavasla": 2.0, "dur": 1.0})
YER = Yerlesim(3.0, -2.0, 30.0)
P = RobotProfili(yaricap=0.25, pay=0.05, azami_hiz=1.0)
BAS, SON = YER.ileri((2, 2)), YER.ileri((8, 2))


def birlestir(a, b):
    for k, v in b.items():
        a[k] = birlestir(a.get(k, {}), v) if isinstance(v, dict) else v
    return a


class Deneme:
    def __init__(self, maskeli=True):
        self.surec, self.d = [], tempfile.TemporaryDirectory()
        d = Path(self.d.name)
        s = nav2.cevir(KS, YER, P)
        for ad, v in s.dosyalar.items():
            (d / ad).write_bytes(v)
        ek = yaml.safe_load(s.dosyalar["nav2_ek_ayar.yaml"])
        ek["yasak_maske_sunucusu"]["ros__parameters"]["yaml_filename"] = str(d / "yasak_maske.yaml")   # belgede yazan tek elle adım
        taban = {
            "planner_server": {"ros__parameters": {"planner_plugins": ["GridBased"],
                               "GridBased": {"plugin": "nav2_navfn_planner::NavfnPlanner", "tolerance": 0.1}}},
            "global_costmap": {"global_costmap": {"ros__parameters": {
                "global_frame": "map", "robot_base_frame": "base_link", "resolution": 0.05, "width": 16, "height": 18,
                "origin_x": -3.0, "origin_y": -4.0, "plugins": ["inflation"], "robot_radius": 0.25, "update_frequency": 5.0,
                "publish_frequency": 2.0, "always_send_full_costmap": True,
                "inflation": {"plugin": "nav2_costmap_2d::InflationLayer", "inflation_radius": 0.3}}}},
            "yonetici": {"ros__parameters": {"autostart": True, "bond_timeout": 0.0, "node_names":
                         (["yasak_maske_sunucusu", "yasak_bilgi_sunucusu"] if maskeli else []) +
                         ["planner_server", "velocity_smoother", "collision_monitor"]}},
        }
        (d / "hepsi.yaml").write_text(yaml.safe_dump(birlestir(taban, ek)))

        def ac(yol, ad=None, ek_=()):
            self.surec.append(subprocess.Popen(
                [str(LIB / yol), "--ros-args", "--params-file", str(d / "hepsi.yaml")] + (["-r", f"__node:={ad}"] if ad else []) + list(ek_),
                stdout=open(d / f"{ad or Path(yol).name}.log", "w"), stderr=subprocess.STDOUT))
        self.n = rclpy.create_node("deneme")
        self.tf = TransformBroadcaster(self.n)
        self.n.create_timer(0.02, self.konum)
        self.insan, self.bulut_acik, self.komut = [], True, None
        self.pb = self.n.create_publisher(PointCloud2, "/insan_noktalari", rclpy.qos.qos_profile_sensor_data)
        self.n.create_timer(0.1, self.bulut)
        self.gelen = []
        if maskeli:
            ac("nav2_map_server/map_server", "yasak_maske_sunucusu")
            ac("nav2_map_server/costmap_filter_info_server", "yasak_bilgi_sunucusu")
        ac("nav2_planner/planner_server")
        ac("nav2_velocity_smoother/velocity_smoother", ek_=("-r", "cmd_vel:=ham_hiz"))
        ac("nav2_collision_monitor/collision_monitor")
        ac("nav2_lifecycle_manager/lifecycle_manager", "yonetici")
        self.ham = self.n.create_publisher(Twist, "ham_hiz", 1)
        self.n.create_subscription(Twist, "cmd_vel", lambda m: self.gelen.append(m), 10)
        self.n.create_timer(0.05, lambda: self.komut and self.ham.publish(self.komut))
        self.plan = ActionClient(self.n, ComputePathToPose, "compute_path_to_pose")
        self.harita = self.n.create_client(GetCostmap, "/global_costmap/get_costmap")

    def konum(self):
        for a, b, p in (("map", "odom", (0.0, 0.0)), ("odom", "base_link", BAS)):
            t = TransformStamped()
            t.header.stamp = self.n.get_clock().now().to_msg()
            t.header.frame_id, t.child_frame_id = a, b
            t.transform.translation.x, t.transform.translation.y = p
            t.transform.rotation.w = 1.0
            self.tf.sendTransform(t)

    def bulut(self):
        if not self.bulut_acik:
            return
        m = PointCloud2(height=1, width=len(self.insan), point_step=12, row_step=12 * len(self.insan), is_dense=True)
        m.header.frame_id = "map"
        m.header.stamp = self.n.get_clock().now().to_msg()
        m.fields = [PointField(name=a, offset=4 * i, datatype=PointField.FLOAT32, count=1) for i, a in enumerate("xyz")]
        m.data = b"".join(struct.pack("<fff", x, y, 1.0) for x, y in self.insan)
        self.pb.publish(m)

    def don(self, sn):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            rclpy.spin_once(self.n, timeout_sec=0.05)

    def bekle(self, f, sn=20):
        rclpy.spin_until_future_complete(self.n, f, timeout_sec=sn)
        assert f.done(), "zaman aşımı"
        return f.result()

    def yol(self, bas, son):
        assert self.plan.wait_for_server(timeout_sec=20)
        for _ in range(20):
            g = ComputePathToPose.Goal(use_start=True, planner_id="GridBased")
            for h, p in ((g.start, bas), (g.goal, son)):
                h.header.frame_id = "map"
                h.pose.position.x, h.pose.position.y = p
                h.pose.orientation.w = 1.0
            h = self.bekle(self.plan.send_goal_async(g))
            if h.accepted:
                r = self.bekle(h.get_result_async()).result
                return [(q.pose.position.x, q.pose.position.y) for q in r.path.poses], r.error_code
            self.don(0.5)
        raise AssertionError("planlayıcı istek almadı")

    def hiz(self, vx, insan=(), sn=2.5):
        self.insan, self.komut = list(insan), Twist()
        self.komut.linear.x = vx
        self.don(sn)
        self.gelen.clear()
        self.don(0.6)
        return max((math.hypot(m.linear.x, m.linear.y) for m in self.gelen), default=None)

    def kapat(self):
        if sys.exc_info()[0]:
            for f in Path(self.d.name).glob("*.log"):
                print(f"--- {f.name}\n" + f.read_text()[-2500:])
        for p in self.surec:
            p.terminate()
        for p in self.surec:
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()
        self.n.destroy_node()
        self.d.cleanup()


def main():
    rclpy.init()
    d = Deneme()
    try:
        d.don(5)
        # 1. costmap: Nav2'nin serbest dediği her noktada gövde kurala uyuyor mu?
        assert d.harita.wait_for_service(timeout_sec=20)
        for _ in range(20):
            m = d.bekle(d.harita.call_async(GetCostmap.Request())).map
            if any(v >= 254 for v in m.data):
                break
            d.don(0.5)
        md, r = m.metadata, random.Random(1)
        serbest = kapali = 0
        for _ in range(20000):
            q = (r.uniform(-.6, 10.6), r.uniform(-.6, 8.6))
            x, y = YER.ileri(q)
            i, j = int((x - md.origin.position.x) / md.resolution), int((y - md.origin.position.y) / md.resolution)
            assert 0 <= i < md.size_x and 0 <= j < md.size_y
            if m.data[j * md.size_x + i] < 254:
                serbest += 1
                assert dogru_mu(KS, q, P.yaricap + P.pay), q
            else:
                kapali += 1
                assert not dogru_mu(KS, q, P.yaricap + P.pay + 0.15), q
        assert serbest > 3000 and kapali > 3000
        print(f"1. Harita: 30 derece dönük mekanda {serbest} serbest, {kapali} kapalı nokta kurala uydu")

        # 2. plan
        yol, kod = d.yol(BAS, SON)
        assert kod == 0 and len(yol) > 20
        assert all(dogru_mu(KS, YER.geri(p), P.yaricap + P.pay) for p in yol)
        uz = sum(math.dist(a, b) for a, b in zip(yol, yol[1:]))
        print(f"2. Plan: yasak alanın çevresinden dolaştı, {uz:.1f} m (düz çizgi {math.dist(BAS, SON):.1f} m)")
        yol, kod = d.yol(BAS, YER.ileri((5, 3)))
        assert kod != 0 and not yol
        print("3. Hedef yasak alanın içindeyse plan yok")

        # 3. hız
        v = d.hiz(2.0)
        assert v is not None and 0.45 < v <= 0.5 + 1e-6, v
        print(f"4. Hız: 2,0 m/s istendi, robota {v:.3f} m/s gitti")
        dur, halka = nav2.insan_halkalari(KS.etkinler("insan_mesafesi")[0], P, 0.5)
        sonuc = []
        for u, bek in ((dur - .05, 0.0), (dur + .05, halka[0][1]), (halka[1][0] - .05, halka[1][1]), (halka[2][0] - .05, halka[2][1]),
                       (halka[2][0] + .1, 0.5)):
            v = d.hiz(2.0, [(BAS[0], BAS[1] + u)], 1.2)
            sonuc.append(f"{u:.2f} m: {v if v is None else round(v, 3)}")
            assert (v or 0.0) <= bek + 1e-6 and (v or 0.0) >= bek * .9, (u, v, bek)
        print("5. İnsan uzaklığı ve robota giden hız:", ", ".join(sonuc))
        d.bulut_acik = False
        v = d.hiz(2.0, (), 1.5)
        assert not v, v
        d.bulut_acik = True
        assert d.hiz(2.0, (), 1.5) > 0.45
        print("6. İnsan verisi kesilince durdu, gelince devam etti")
    finally:
        d.kapat()
    d = Deneme(maskeli=False)
    try:
        d.don(5)
        yol, kod = d.yol(BAS, SON)
        assert kod == 0 and any(not dogru_mu(KS, YER.geri(p), 0.3) for p in yol)
        print("7. UYARI doğrulandı: maske hiç gelmezse Nav2 yasak alanın içinden plan yapıyor")
    finally:
        d.kapat()
    rclpy.shutdown()
    print("TAMAM")


if __name__ == "__main__":
    main()
