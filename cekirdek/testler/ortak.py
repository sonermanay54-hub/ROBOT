"""Testlerin kullandığı küçük, saf bir hareket modeli ve yardımcılar."""
import json
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from robot_siniri import *          # noqa: F401,F403,E402
from robot_siniri import motor as _m
from robot_siniri import Insan, Komut, Motor, RobotProfili  # noqa: E402



def Durum(t, x, y, yon=0.0, vx=0.0, vy=0.0, wz=0.0, **ek):      # noqa: N802
    """Testlerde duran robot varsayılır; gerçek Durum'da hız verilmezse robot durur."""
    return _m.Durum(t, x, y, yon, vx, vy, wz, **ek)


OMUZ = "right_shoulder_pitch_joint"
PROFIL = RobotProfili(eklemler=frozenset({OMUZ, "right_elbow_joint"}))
GUNDUZ = datetime(2026, 12, 25, 14, 0, 0)


def dosya(*kurallar, w=10.0, d=8.0):
    return json.dumps({"surum": "0.1", "mekan": {"ad": "Oda", "genislik": w, "derinlik": d},
                       "kurallar": list(kurallar)})


def yasak(c, id="y1", etkin=True):
    return {"id": id, "tur": "yasak_alan", "ad": "Yasak", "etkin": etkin, "cokgen": c}


def izinli(c, id="i1"):
    return {"id": id, "tur": "izinli_alan", "ad": "İzinli", "etkin": True, "cokgen": c}


def hiz(v, id="h1"):
    return {"id": id, "tur": "hiz_siniri", "ad": "Hız", "etkin": True, "azami_hiz": v}


def insan(yavasla=2.0, dur=1.0, id="n1"):
    return {"id": id, "tur": "insan_mesafesi", "ad": "Mesafe", "etkin": True, "yavasla": yavasla, "dur": dur}


def saat(b, s, id="s1"):
    return {"id": id, "tur": "saat", "ad": "Gece", "etkin": True, "baslangic": b, "bitis": s}


def eklem(en_az, en_cok, ad=OMUZ, id="e1"):
    return {"id": id, "tur": "eklem_siniri", "ad": "Kol", "etkin": True, "eklem": ad,
            "en_az": en_az, "en_cok": en_cok}


def motor(*kurallar, profil=PROFIL, **kw):
    return Motor.metinden(dosya(*kurallar, **kw), profil)


class Sanal:
    """Gecikmeli ve sınırlı ivmeli robot. Motorun varsaydığı profille aynı ya da daha kötü
    davranması istenebilir: fren, gecikme parametreleri."""

    def __init__(self, m, x=5.0, y=4.0, yon=0.0, fren=None, gecikme=None, hizlanma=2.0, dt=0.01):
        p = m.profil
        self.m, self.x, self.y, self.yon = m, x, y, yon
        self.v = [0.0, 0.0]
        self.w = 0.0
        self.fren = p.fren if fren is None else fren
        self.gecikme = p.gecikme if gecikme is None else gecikme
        self.hizlanma, self.dt, self.t, self.sira = hizlanma, dt, 0.0, 0
        self.kuyruk = [(-1.0, (0.0, 0.0, 0.0))]
        self.insanlar = None
        self.saat0 = GUNDUZ
        self.iz = []

    def durum(self, **ek):
        d = dict(t=self.t, x=self.x, y=self.y, yon=self.yon, vx=self.v[0], vy=self.v[1], wz=self.w,
                 insanlar=self.insanlar, insan_t=self.t if self.insanlar is not None else None,
                 saat=self.saat0 + timedelta(seconds=self.t))
        d.update(ek)
        return Durum(**d)

    def adim(self, vx, vy=0.0, wz=0.0, durum=None, komut=None):
        self.sira += 1
        k = komut or Komut(vx, vy, wz, t=self.t, sira=self.sira)
        karar = self.m.karar_ver(self.t, durum or self.durum(), k)
        self.kuyruk.append((self.t + self.gecikme, (karar.vx, karar.vy, karar.wz)))
        for _ in range(round(self.m.profil.dongu / self.dt)):
            self._fizik()
        return karar

    def _fizik(self):
        dt = self.dt
        while len(self.kuyruk) > 1 and self.kuyruk[1][0] <= self.t + 1e-9:
            self.kuyruk.pop(0)
        hx, hy, hw = self.kuyruk[0][1]
        ex, ey = hx - self.v[0], hy - self.v[1]
        fark = math.hypot(ex, ey)
        artiyor = math.hypot(hx, hy) > math.hypot(*self.v)
        enc = (self.hizlanma if artiyor else self.fren) * dt
        k = min(1.0, enc / fark) if fark > 0 else 0.0
        self.v = [self.v[0] + k * ex, self.v[1] + k * ey]
        dw = max(-self.m.profil.donus_freni * dt, min(self.m.profil.donus_freni * dt, hw - self.w))
        self.w += dw
        c, s = math.cos(self.yon), math.sin(self.yon)
        self.x += (c * self.v[0] - s * self.v[1]) * dt
        self.y += (s * self.v[0] + c * self.v[1]) * dt
        self.yon += self.w * dt
        self.t += dt
        self.iz.append((self.t, self.x, self.y, math.hypot(*self.v)))
