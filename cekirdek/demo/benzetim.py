"""MuJoCo dünyası: kural dosyasındaki mekan, G1 robotu ve yürüyen insanlar.

BASİTLEŞTİRMELER (videoda da yazar):
  - Robot yürümez, tekerlekli bir platformun üstünde durur. Alan ve mesafe kuralları
    böyle denenir; adım atma ve denge denenmez.
  - Konum ve insan algılama kusursuzdur, dünyadan okunur. Gerçekte kamera ve odometri yanılır.
  - Robotun freni ve gecikmesi burada bizim yazdığımız sayılardır.
"""
from __future__ import annotations

import io
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

KLASOR = Path(__file__).resolve().parent
sys.path.insert(0, str(KLASOR.parent))
from robot_siniri import Durum, Insan, RobotProfili          # noqa: E402
from robot_siniri.baglanti.temel import RobotBaglantisi       # noqa: E402

PLATFORM_YARICAP = 0.36
PLATFORM_BOY = 0.14
FREN, HIZLANMA, DONUS_IVMESI = 1.2, 2.0, 3.0     # sanal robotun gerçek davranışı
GECIKME = 0.10                                   # komut bu kadar sonra işler, s
ADIM = 0.002


def yazi_tipi(boy):
    for ad in ("DejaVuSans.ttf", "arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(ad, boy)
        except OSError:
            continue
    return ImageFont.load_default(boy)


def zemin_resmi(kurallar, piksel=90) -> bytes:
    """Kurallar zemine boyanır: kırmızı = yasak, yeşil çerçeve = izinli."""
    W, D = kurallar.genislik, kurallar.derinlik
    piksel = min(piksel, 2000 / max(W, D))
    r = Image.new("RGB", (int(W * piksel), int(D * piksel)), (196, 200, 206))
    c = ImageDraw.Draw(r, "RGBA")
    for i in range(int(W) + 1):
        c.line([(i * piksel, 0), (i * piksel, r.height)], fill=(170, 175, 182), width=2)
    for i in range(int(D) + 1):
        c.line([(0, r.height - i * piksel), (r.width, r.height - i * piksel)], fill=(170, 175, 182), width=2)
    for tur, dolgu, cizgi in (("izinli_alan", (60, 170, 90, 40), (30, 130, 60)),
                              ("yasak_alan", (215, 50, 50, 150), (150, 20, 20))):
        for k in kurallar.etkinler(tur):
            p = [(x * piksel, r.height - y * piksel) for x, y in k.veri["cokgen"]]
            c.polygon(p, fill=dolgu)
            c.line(p + [p[0]], fill=cizgi, width=6)
            if tur == "yasak_alan":
                ort = (sum(a for a, _ in p) / len(p), sum(b for _, b in p) / len(p))
                c.text(ort, k.ad, fill="white", font=yazi_tipi(int(piksel * 0.5)), anchor="mm")
    b = io.BytesIO()
    r.save(b, "PNG")
    return b.getvalue()


def _insan_xml(i, renk):
    return f"""<body name="insan{i}" mocap="true" pos="0 0 0">
      <geom type="capsule" fromto="0 -.09 .1 0 -.09 .8" size=".08" rgba="{renk[1]}"/>
      <geom type="capsule" fromto="0 .09 .1 0 .09 .8" size=".08" rgba="{renk[1]}"/>
      <geom type="capsule" fromto="0 0 .9 0 0 1.35" size=".17" rgba="{renk[0]}"/>
      <geom type="capsule" fromto="0 -.23 .85 0 -.2 1.35" size=".05" rgba="{renk[0]}"/>
      <geom type="capsule" fromto="0 .23 .85 0 .2 1.35" size=".05" rgba="{renk[0]}"/>
      <geom type="sphere" pos="0 0 1.65" size=".12" rgba=".85 .68 .55 1"/>
      <geom name="insan{i}_govde" type="cylinder" pos="0 0 .5" size=".25 .5" rgba="0 0 0 0" contype="2" conaffinity="2" group="4"/>
    </body>"""


def dunya_kur(kurallar, insan_sayisi=1) -> mujoco.MjModel:
    g1 = (KLASOR / "robot" / "g1.xml").read_text(encoding="utf-8")
    # Serbest gövde yerine düzlemde kayan ve dönen taban.
    g1 = g1.replace('<freejoint name="floating_base_joint"/>', f"""
      <joint name="taban_x" type="slide" axis="1 0 0" armature="5"/>
      <joint name="taban_y" type="slide" axis="0 1 0" armature="5"/>
      <joint name="taban_yon" type="hinge" axis="0 0 1" armature="2"/>
      <geom name="platform" type="cylinder" size="{PLATFORM_YARICAP} {PLATFORM_BOY / 2}" pos="0 0 -0.86"
            rgba=".15 .17 .2 1" mass="20" contype="2" conaffinity="2"/>""")
    g1 = g1.replace('pos="0 0 0.793"', f'pos="0 0 {0.793 + PLATFORM_BOY}"')
    a, b = g1.index("<keyframe>"), g1.index("</keyframe>") + len("</keyframe>")
    g1 = g1[:a] + g1[b:]
    W, D = kurallar.genislik, kurallar.derinlik
    renkler = [(".2 .45 .8 1", ".15 .15 .25 1"), (".9 .6 .15 1", ".2 .2 .2 1"), (".5 .3 .6 1", ".2 .2 .2 1")]
    sahne = f"""<mujoco model="robot siniri">
      <include file="g1.xml"/>
      <option timestep="{ADIM}"/>
      <visual><global offwidth="1280" offheight="960"/><quality shadowsize="2048"/>
        <headlight diffuse=".5 .5 .5" ambient=".35 .35 .35"/></visual>
      <asset>
        <texture type="skybox" builtin="gradient" rgb1=".75 .8 .87" rgb2=".5 .56 .65" width="64" height="256"/>
        <texture type="2d" name="zemin" file="zemin.png"/>
        <material name="zemin" texture="zemin" texuniform="false" texrepeat="1 1" reflectance="0"/>
      </asset>
      <worldbody>
        <light pos="{W / 2} {D / 2} 6" dir="0 0 -1" directional="true" castshadow="false" diffuse=".5 .5 .5"/>
        <geom name="disari" type="plane" size="0 0 .1" pos="0 0 -.15" rgba=".33 .36 .4 1" contype="0" conaffinity="0"/>
        <geom name="zemin" type="plane" size="{W / 2} {D / 2} .1" pos="{W / 2} {D / 2} 0" material="zemin" contype="0" conaffinity="0"/>
        {"".join(_insan_xml(i, renkler[i % 3]) for i in range(insan_sayisi))}
      </worldbody>
      <actuator>
        <velocity name="taban_x" joint="taban_x" kv="4000"/>
        <velocity name="taban_y" joint="taban_y" kv="4000"/>
        <velocity name="taban_yon" joint="taban_yon" kv="800"/>
      </actuator>
    </mujoco>"""
    dosyalar = {"g1.xml": g1.encode("utf-8"), "zemin.png": zemin_resmi(kurallar)}
    for parca in (KLASOR / "robot" / "assets").iterdir():
        dosyalar[parca.name] = parca.read_bytes()
    return mujoco.MjModel.from_xml_string(sahne, dosyalar)


DURUS = {"left_shoulder_roll_joint": 11.5, "right_shoulder_roll_joint": -11.5,
         "left_elbow_joint": 73.0, "right_elbow_joint": 73.0,
         "left_shoulder_pitch_joint": 11.5, "right_shoulder_pitch_joint": 11.5}


class SanalRobot(RobotBaglantisi):
    """MuJoCo'daki robotu, gerçek robot bağlantılarıyla aynı arayüzün arkasına koyar."""

    def __init__(self, kurallar, x, y, yon=0.0, insanlar=((1, 1),), saat0=datetime(2026, 12, 26, 14, 0),
                 zaman_asimi=None):
        # Komut bu kadar süre gelmezse sanal robot kendi durur. None: durmaz (en kötü robot).
        self.zaman_asimi, self._son_komut_t = zaman_asimi, 0.0
        self.model = dunya_kur(kurallar, len(insanlar))
        self.veri = mujoco.MjData(self.model)
        self.saat0 = saat0
        self.adlar = [self.model.actuator(i).name for i in range(self.model.nu)]
        self.kol = [a for a in self.adlar if any(p in a for p in ("shoulder", "elbow", "wrist"))]
        self.insan_yer = [list(map(float, i)) for i in insanlar]
        self.insan_hiz = [(0.0, 0.0)] * len(insanlar)
        for ad, derece in DURUS.items():
            self.veri.joint(ad).qpos[0] = math.radians(derece)
            self.veri.actuator(ad).ctrl[0] = math.radians(derece)
        self.veri.joint("taban_x").qpos[0], self.veri.joint("taban_y").qpos[0] = x, y
        self.veri.joint("taban_yon").qpos[0] = yon
        self._kuyruk, self._hedef, self._hiz = [], (0.0, 0.0, 0.0), [0.0, 0.0, 0.0]
        self._insanlari_koy()
        mujoco.mj_forward(self.model, self.veri)
        self._saran_hazirla()

    # ---- RobotBaglantisi -----------------------------------------------------
    @property
    def t(self) -> float:
        return self.veri.time

    @property
    def yer(self):
        v = self.veri
        return (float(v.joint("taban_x").qpos[0]), float(v.joint("taban_y").qpos[0]),
                float(v.joint("taban_yon").qpos[0]))

    @property
    def surat(self) -> float:
        v = self.veri
        return math.hypot(float(v.joint("taban_x").qvel[0]), float(v.joint("taban_y").qvel[0]))

    def durum_oku(self, simdi):
        x, y, a = self.yer
        v = self.veri
        dx, dy = float(v.joint("taban_x").qvel[0]), float(v.joint("taban_y").qvel[0])
        c, s = math.cos(a), math.sin(a)
        return Durum(
            t=self.t, x=x, y=y, yon=a, vx=c * dx + s * dy, vy=-s * dx + c * dy,
            wz=float(v.joint("taban_yon").qvel[0]),
            insanlar=tuple(Insan(px, py, math.hypot(*h)) for (px, py), h in zip(self.insan_yer, self.insan_hiz)),
            insan_t=self.t, saat=self.saat0 + timedelta(seconds=self.t),
            eklemler={ad: math.degrees(v.joint(ad).qpos[0]) for ad in self.kol}, eklem_t=self.t)

    def uygula(self, vx, vy, wz, eklemler):
        self._kuyruk.append((self.t + GECIKME, (vx, vy, wz), dict(eklemler)))

    def dur(self):
        self._kuyruk.append((self.t + GECIKME, (0.0, 0.0, 0.0), {}))

    # ---- fizik ----------------------------------------------------------------
    def ilerle(self, sure):
        for _ in range(round(sure / ADIM)):
            while self._kuyruk and self._kuyruk[0][0] <= self.t + 1e-9:
                self._son_komut_t, self._hedef, eklemler = self._kuyruk.pop(0)
                for ad, derece in eklemler.items():
                    self.veri.actuator(ad).ctrl[0] = math.radians(derece)
            if self.zaman_asimi is not None and self.t - self._son_komut_t > self.zaman_asimi:
                self._hedef = (0.0, 0.0, 0.0)
            hx, hy, hw = self._hedef
            fx, fy = hx - self._hiz[0], hy - self._hiz[1]
            f = math.hypot(fx, fy)
            ivme = HIZLANMA if math.hypot(hx, hy) > math.hypot(*self._hiz[:2]) else FREN
            k = min(1.0, ivme * ADIM / f) if f else 0.0
            self._hiz[0] += k * fx
            self._hiz[1] += k * fy
            self._hiz[2] += max(-DONUS_IVMESI * ADIM, min(DONUS_IVMESI * ADIM, hw - self._hiz[2]))
            a = self.yer[2]
            c, s = math.cos(a), math.sin(a)
            self.veri.actuator("taban_x").ctrl[0] = c * self._hiz[0] - s * self._hiz[1]
            self.veri.actuator("taban_y").ctrl[0] = s * self._hiz[0] + c * self._hiz[1]
            self.veri.actuator("taban_yon").ctrl[0] = self._hiz[2]
            for i, (vx, vy) in enumerate(self.insan_hiz):
                self.insan_yer[i][0] += vx * ADIM
                self.insan_yer[i][1] += vy * ADIM
            self._insanlari_koy()
            mujoco.mj_step(self.model, self.veri)

    def _insanlari_koy(self):
        for i, ((x, y), (vx, vy)) in enumerate(zip(self.insan_yer, self.insan_hiz)):
            m = self.model.body(f"insan{i}").mocapid[0]
            self.veri.mocap_pos[m] = (x, y, 0)
            if vx or vy:
                a = math.atan2(vy, vx)
                self.veri.mocap_quat[m] = (math.cos(a / 2), 0, 0, math.sin(a / 2))

    # ---- bağımsız ölçüm -------------------------------------------------------
    def _saran_hazirla(self):
        """Robotun bütün parçalarının ağ köşeleri. Motorun hesabından bağımsız ölçüm için."""
        m, self._parcalar = self.model, []
        rng = np.random.default_rng(0)
        for g in range(m.ngeom):
            if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH and m.geom_contype[g]:
                a = m.geom_dataid[g]
                k = m.mesh_vert[m.mesh_vertadr[a]:m.mesh_vertadr[a] + m.mesh_vertnum[a]]
                uc = np.concatenate([k.argmin(0), k.argmax(0)])
                self._parcalar.append((g, k[np.concatenate([uc, rng.choice(len(k), min(len(k), 150), False)])]))

    def govde_noktalari(self) -> np.ndarray:
        """Robotun o anki bütün parçalarının ve platformun yere izdüşümü (n x 2)."""
        v = self.veri
        l = [(k @ v.geom_xmat[g].reshape(3, 3).T + v.geom_xpos[g])[:, :2] for g, k in self._parcalar]
        a = np.linspace(0, 2 * math.pi, 48)
        x, y, _ = self.yer
        l.append(np.c_[x + PLATFORM_YARICAP * np.cos(a), y + PLATFORM_YARICAP * np.sin(a)])
        return np.concatenate(l)


def profil(robot: SanalRobot) -> RobotProfili:
    """Motora söylenen değerler, sanal robotun gerçek davranışından biraz daha kötü (temkinli)."""
    return RobotProfili(ad="G1 (benzetim)", yaricap=0.40, erisim=0.70, azami_hiz=1.5, azami_donus=1.5,
                        fren=1.0, hizlanma=2.0, donus_freni=2.5, gecikme=0.15, eklemler=frozenset(robot.kol),
                        azami_eklem_hizi=120.0)
