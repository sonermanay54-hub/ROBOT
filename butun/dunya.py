"""Bütün parçaların birlikte denendiği benzetim: oda, G1 (çekirdeğin sanal robotu), dokulu yürüyen insanlar, webcam.

Robotun kendi konumu benzetimden KUSURSUZ okunur; insanlar yalnız çizilen kamera karesinden bulunur."""
from __future__ import annotations
import json, math, os, sys
from dataclasses import replace
from pathlib import Path
import cv2, numpy as np
KOK = Path(__file__).resolve().parents[1]; CEKIRDEK = Path(os.environ.get("CEKIRDEK", KOK / "cekirdek"))
sys.path[:0] = [str(KOK / "algilama"), str(CEKIRDEK / "demo"), str(CEKIRDEK)]
os.environ.setdefault("MUJOCO_GL", "egl" if sys.platform == "linux" else "glfw")
import benzetim as B
from benzetim import mujoco
INSAN_KLASORU = Path(os.environ.get("INSANLAR", Path(__file__).with_name("insanlar")))
W, H, HFOV = 960, 540, math.radians(78)


def zemin_png():
    rn = np.random.default_rng(1); g = cv2.resize(rn.normal(0, 1, (40, 40)).astype(np.float32), (1000, 1000), interpolation=cv2.INTER_CUBIC) * 7 + rn.normal(0, 3, (1000, 1000))
    k = np.clip(np.array([128, 140, 150])[None, None] + g[..., None], 0, 255).astype(np.uint8)
    for i in range(0, 1000, 100): k[i:i + 2] = k[:, i:i + 2] = (112, 122, 130)
    return cv2.imencode(".png", k)[1].tobytes()


def _eksen(e, donus):
    """xyaxes: donus 0 iken kamera +y'ye bakar, sola artı."""
    c, s = math.cos(donus), math.sin(donus); return f"{c} {s} 0 {-s * math.sin(e)} {c * math.sin(e)} {math.cos(e)}"


def dunya_kur(kurallar, kisiler, kamera, engeller=(), kamera2=None):
    bilgi = json.loads((INSAN_KLASORU / "bilgi.json").read_text())["kisi"]; gw, gd = kurallar.genislik, kurallar.derinlik
    g1 = (B.KLASOR / "robot" / "g1.xml").read_text("utf-8")
    g1 = g1.replace('<freejoint name="floating_base_joint"/>', f"""<joint name="taban_x" type="slide" axis="1 0 0" armature="5"/><joint name="taban_y" type="slide" axis="0 1 0" armature="5"/><joint name="taban_yon" type="hinge" axis="0 0 1" armature="2"/>
      <geom name="platform" type="cylinder" size="{B.PLATFORM_YARICAP} {B.PLATFORM_BOY / 2}" pos="0 0 -0.86" rgba=".15 .17 .2 1" mass="20" contype="2" conaffinity="2"/>""")
    g1 = g1.replace('pos="0 0 0.793"', f'pos="0 0 {0.793 + B.PLATFORM_BOY}"'); a, b = g1.index("<keyframe>"), g1.index("</keyframe>") + 11; g1 = g1[:a] + g1[b:]
    dosya = {"g1.xml": g1.encode(), "zemin.png": zemin_png()}
    for p in (B.KLASOR / "robot" / "assets").iterdir(): dosya[p.name] = p.read_bytes()
    varlik, govde = [], []
    for ad in sorted(set(kisiler)):
        for m in {m for _, m, _ in bilgi[ad]["parca"]}:
            dosya[f"{ad}_{m}.png"] = (INSAN_KLASORU / f"{ad}_{m}.png").read_bytes(); varlik.append(f'<texture type="2d" name="{ad}_{m}" file="{ad}_{m}.png"/><material name="{ad}_{m}" texture="{ad}_{m}" specular="0" shininess="0"/>')
        for f, m, n in bilgi[ad]["parca"]:
            dosya[f"{n}.obj"] = (INSAN_KLASORU / f"{n}.obj").read_bytes(); varlik.append(f'<mesh name="{n}" file="{n}.obj" inertia="shell"/>')
    for i, ad in enumerate(kisiler):
        govde.append(f'<body name="insan{i}" mocap="true">' + "".join(f'<geom name="i{i}_{n}" type="mesh" mesh="{n}" material="{ad}_{m}" contype="0" conaffinity="0" group="{1 if f == 0 else 5}"/>' for f, m, n in bilgi[ad]["parca"]) + "</body>")
    for i, (x, y, en, boy, yuk) in enumerate(engeller): govde.append(f'<geom type="box" pos="{x} {y} {yuk / 2}" size="{en / 2} {boy / 2} {yuk / 2}" rgba=".45 .33 .22 1" contype="0" conaffinity="0"/>')
    kx, ky, kz, e = kamera; e = math.radians(e); fovy = math.degrees(2 * math.atan(math.tan(HFOV / 2) * H / W))
    ek = "" if kamera2 is None else f'<camera name="webcam2" pos="{kamera2[0]} {kamera2[1]} {kamera2[2]}" xyaxes="{_eksen(math.radians(kamera2[3]), math.radians(kamera2[4]))}" fovy="{fovy}"/>'
    kutu = lambda x, y, z, a, b, c, r: f'<geom type="box" pos="{x} {y} {z}" size="{a} {b} {c}" rgba="{r} 1" contype="0" conaffinity="0"/>'
    xml = f"""<mujoco><include file="g1.xml"/><option timestep="{B.ADIM}"/><visual><global offwidth="1280" offheight="960"/><quality shadowsize="1024" offsamples="0"/><headlight diffuse=".35 .35 .35" ambient=".45 .45 .45" specular="0 0 0"/><map zfar="60"/></visual>
      <asset><texture type="2d" name="zemin" file="zemin.png"/><material name="zemin" texture="zemin" texrepeat="{gw / 4} {gd / 4}" specular="0"/>{"".join(varlik)}</asset>
      <worldbody><light pos="{gw / 2} {gd / 2} 5" dir="0.15 0.1 -1" directional="true" castshadow="true" diffuse=".55 .55 .52" specular="0 0 0"/>
      <geom type="plane" size="{gw} {gd} .1" pos="{gw / 2} {gd / 2} 0" material="zemin" contype="0" conaffinity="0"/>
      {kutu(gw / 2, gd + .4, 1.5, gw, .05, 1.5, ".72 .74 .78")}{kutu(-.6, gd / 2 + 1, 1.5, .05, gd, 1.5, ".78 .75 .7")}{kutu(gw + .6, gd / 2 + 1, 1.5, .05, gd, 1.5, ".78 .75 .7")}
      {kutu(gw * .3, gd + .33, 1.7, .9, .03, .5, ".7 .15 .12")}{kutu(gw * .75, gd + .33, 1.6, .6, .03, .6, ".15 .3 .5")}
      <camera name="webcam" pos="{kx} {ky} {kz}" xyaxes="1 0 0 0 {math.sin(e)} {math.cos(e)}" fovy="{fovy}"/>{ek}{"".join(govde)}</worldbody>
      <actuator><velocity name="taban_x" joint="taban_x" kv="4000"/><velocity name="taban_y" joint="taban_y" kv="4000"/><velocity name="taban_yon" joint="taban_yon" kv="800"/></actuator></mujoco>"""
    return mujoco.MjModel.from_xml_string(xml, dosya)


class Dunya(B.SanalRobot):
    """Çekirdeğin SanalRobot'u + dokulu insanlar + webcam. insanlar: [(model adı, x, y)]"""

    def __init__(self, kurallar, x, y, yon, insanlar, kamera, engeller=(), kamera2=None, **ek):
        self.kisiler = [a for a, *_ in insanlar]; asil = B.dunya_kur
        B.dunya_kur = lambda k, n: dunya_kur(k, self.kisiler, kamera, engeller, kamera2)
        self._faz_yol = [0.37 * i for i in range(len(insanlar))]; self._faz = [-1] * len(insanlar); self._yon = [0.0] * len(insanlar)
        try: super().__init__(kurallar, x, y, yon, insanlar=[(a, b) for _, a, b in insanlar], **ek)
        finally: B.dunya_kur = asil
        self.kam, self._ciz = kamera, None

    insan_gizle = False
    def durum_oku(self, simdi):
        """Kamera kipinde insanların gerçek yeri motora HİÇ verilmez."""
        d = super().durum_oku(simdi); return replace(d, insanlar=None, insan_t=None) if self.insan_gizle else d

    def _insanlari_koy(self):
        if not hasattr(self, "_geom"):
            m = self.model; self._geom = [{} for _ in self.kisiler]; bilgi = json.loads((INSAN_KLASORU / "bilgi.json").read_text())["kisi"]
            for i, ad in enumerate(self.kisiler):
                for f, _, n in bilgi[ad]["parca"]: self._geom[i].setdefault(f, []).append(m.geom(f"i{i}_{n}").id)
        for i, ((x, y), (vx, vy)) in enumerate(zip(self.insan_yer, self.insan_hiz)):
            s = math.hypot(vx, vy); self._faz_yol[i] += s * B.ADIM; f = int(self._faz_yol[i] / 1.4 * 8) % 8
            if s > 0.05: self._yon[i] = math.atan2(vy, vx)
            if f != self._faz[i]:
                for q, l in self._geom[i].items(): self.model.geom_group[l] = 1 if q == f else 5
                self._faz[i] = f
            b = self.model.body(f"insan{i}").mocapid[0]; self.veri.mocap_pos[b] = (x, y, 0); self.veri.mocap_quat[b] = (math.cos(self._yon[i] / 2), 0, 0, math.sin(self._yon[i] / 2))

    def insan_noktalari(self, i):
        """i. insanın o anki bütün köşelerinin yere izdüşümü. Yalnız ÖLÇÜM için."""
        l = []
        for g in self._geom[i][self._faz[i]]:
            a = self.model.geom_dataid[g]; k = self.model.mesh_vert[self.model.mesh_vertadr[a]:self.model.mesh_vertadr[a] + self.model.mesh_vertnum[a]][::3]
            l.append((k @ self.veri.geom_xmat[g].reshape(3, 3).T + self.veri.geom_xpos[g])[:, :2])
        return np.concatenate(l)

    def kare(self, rn=None, kam="webcam", w=W, h=H):
        """Webcam karesi (BGR): bulanıklık, gürültü ve JPEG eklenmiş."""
        if self._ciz is None: self._ciz = {}
        z = self._ciz.setdefault((w, h), None) or self._ciz.__setitem__((w, h), mujoco.Renderer(self.model, h, w)) or self._ciz[(w, h)]
        mujoco.mj_kinematics(self.model, self.veri); z.update_scene(self.veri, kam); k = z.render()[:, :, ::-1]
        if rn is None: return k.copy()
        k = cv2.GaussianBlur(np.clip(k + rn.normal(0, 3, k.shape), 0, 255).astype(np.uint8), (3, 3), .7)
        return cv2.imdecode(cv2.imencode(".jpg", k, [cv2.IMWRITE_JPEG_QUALITY, 85])[1], 1)

    def piksel(self, x, y, z=0.0, kam=None):
        kx, ky, kz, e, *d = kam or self.kam; e, d = math.radians(e), math.radians(d[0] if d else 0); c, s = math.cos(d), math.sin(d)
        R = np.array([[1, 0, 0], [0, -math.sin(e), -math.cos(e)], [0, math.cos(e), -math.sin(e)]]) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        p = R @ (np.array([x, y, z]) - (kx, ky, kz)); f = W / 2 / math.tan(HFOV / 2); return f * p[0] / p[2] + W / 2, f * p[1] / p[2] + H / 2

    def kapat_ciz(self):
        for z in (self._ciz or {}).values(): z.close()
        self._ciz = None
