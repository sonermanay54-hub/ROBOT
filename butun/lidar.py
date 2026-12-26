"""Robota takılan 2B lidarın benzetimi: MuJoCo ışınları + gerçekçi kusurlar. Bütün sayılar VARSAYIM, bir ürünün belgesi değil."""
import math
import mujoco, numpy as np
YUKSEKLIK, ONDE, MENZIL, N = 0.30, 0.45, 8.0, 360        # m, m (robot merkezinden öne), m, ışın
KOR_ACI = (math.pi, math.radians(40))                    # robotun kendi gövdesi arkadaki 80 dereceyi kapatır
GECIKME = 0.10
KOYU = {"Business_Female_02", "Female_Adult_10"}         # koyu giyenler: ışının yarısı dönmez, 4 m'den sonra hiçbiri

class Lidar:
    def __init__(self, r, rn, gurultu=.03, dusme=.03, sahte=.002, koyu=.5, tam=False):
        self.kor, self.onde = (None, 0.0) if tam else (KOR_ACI, ONDE)      # tam: çevresi hiç kapanmayan, ortaya takılı sensör
        self.r, self.rn = r, rn; self.gurultu, self.dusme, self.sahte, self.koyu = gurultu, dusme, sahte, koyu
        self.kayma_aci, self.kayma_yer = rn.normal(0, math.radians(1.0)), rn.normal(0, .02, 2)      # montaj hatası, program bilmez
        self.acilar = np.arange(N) * 2 * math.pi / N; self.grup = np.array([1, 1, 0, 0, 0, 0], np.uint8)
        self.govde = r.model.joint("taban_x").bodyid[0]; m = r.model
        self.insan = {m.body(f"insan{i}").id: a in KOYU for i, a in enumerate(r.kisiler)}
    def yer(self, x, y, yon): return x + self.onde * math.cos(yon), y + self.onde * math.sin(yon)
    def tara(self):
        """(sensörün sanılan yeri, sanılan yön, açılar, mesafeler): robotun o anki yerinde bir tur."""
        r, rn = self.r, self.rn; x, y, yon = r.yer; mujoco.mj_kinematics(r.model, r.veri); sx, sy = self.yer(x, y, yon)
        g = self.acilar + yon + self.kayma_aci; v = np.c_[np.cos(g), np.sin(g), np.zeros(N)]; p = np.array([sx + self.kayma_yer[0], sy + self.kayma_yer[1], YUKSEKLIK])
        gid, m = np.zeros(N, np.int32), np.zeros(N)
        mujoco.mj_multiRay(r.model, r.veri, p, v.flatten(), self.grup, 1, self.govde, gid, m, None, N, MENZIL)
        m = np.where((gid < 0) | (m > MENZIL) | (m < 0), np.nan, m)
        koyu = np.array([i >= 0 and self.insan.get(r.model.geom_bodyid[i], False) for i in gid])
        m = np.where(koyu & ((m > 4.0) | (rn.random(N) > self.koyu)), np.nan, m)
        s = np.roll(m, -1); kenar = np.isfinite(m) & np.isfinite(s) & (np.abs(m - s) > .3) & (rn.random(N) < .3); m = np.where(kenar, (m + s) / 2, m)      # kenarda iki yüzeyin ortalaması
        m = m + rn.normal(0, self.gurultu, N); m = np.where(rn.random(N) < self.dusme, np.nan, m); m = np.where(rn.random(N) < self.sahte, rn.uniform(.3, MENZIL, N), m)
        return (x, y, yon), m if self.kor is None else np.where(np.abs(np.angle(np.exp(1j * (self.acilar - KOR_ACI[0])))) < KOR_ACI[1], np.nan, m)
