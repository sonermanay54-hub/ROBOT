"""Çekirdekteki geçide bağlanma. Robot bağlantısını sarar, durumuna insanları ekler:

    gecit = Gecit(motor, InsanliBaglanti(robot, kaynak, mekan=(10, 8), dur=1.0), kayit)

Çekirdek kodu değişmez. Emin olunmayan her durumda insanlar=None verilir ve
insan_mesafesi kuralı robotu durdurur.
"""
from __future__ import annotations

import math
from dataclasses import replace

from robot_siniri.baglanti.temel import RobotBaglantisi
from robot_siniri.motor import INSAN_YARICAPI, Insan


class InsanliBaglanti(RobotBaglantisi):
    def __init__(self, ic, kaynak, mekan, dur, robot_yaricapi=0.40, robot_boyu=1.35, azami_hiz=1.0,
                 fren=0.8, cevre_denetimi=True, robot_insansi=False):
        """dur: insan_mesafesi kuralındaki 'dur'. azami_hiz, fren: robotun profili.

        cevre_denetimi: robotun durma yolu + 'dur' kadar çevresini kamera görmüyorsa 'bilinmiyor'.
        Görünmeyen yerden KOŞARAK veya yürüyerek gelen insan için ek pay yoktur.
        robot_insansi: robotun kendisi insan sanılıyorsa (Unitree G1 sanılıyor), görüntüde tam
        robotun kapladığı yerde duran TEK kutuyu yok say. Kutu taşarsa insan sayılır, robot durur."""
        self.ic, self.kaynak, self.mekan = ic, kaynak, mekan
        self.cevre = (dur + robot_yaricapi + INSAN_YARICAPI + azami_hiz * 0.4 + azami_hiz ** 2 / (2 * fren))
        self.cevre_denetimi, self.robot_insansi = cevre_denetimi, robot_insansi
        self.robot_yaricapi, self.robot_boyu = robot_yaricapi, robot_boyu
        self.neden = None

    def durum_oku(self, simdi):
        d = self.ic.durum_oku(simdi)
        if d is None:
            return None
        s = self.kaynak.son()
        self.neden = s.neden
        if s.insanlar is None:
            return replace(d, insanlar=None, insan_t=None, insan_neden=self.neden)
        if self.cevre_denetimi and not self._cevre_gorunuyor(d.x, d.y):
            self.neden = "Kamera robotun çevresini görmüyor"
            return replace(d, insanlar=None, insan_t=None, insan_neden=self.neden)
        return replace(d, insanlar=self._insanlar(s.insanlar, d), insan_t=s.t)

    def _cevre_gorunuyor(self, x, y):
        z = self.kaynak.zemin
        for r in (self.cevre, self.cevre * 0.67, self.cevre * 0.33):
            for i in range(16):
                a = i * math.pi / 8
                px, py = x + r * math.cos(a), y + r * math.sin(a)
                if 0 <= px <= self.mekan[0] and 0 <= py <= self.mekan[1] and not z.gorunuyor(px, py):
                    return False
        return True

    def _insanlar(self, insanlar, d):
        # Robotun kendisi de görüntüde bir cisimdir. Yalnız onun beklenen kutusuna sığan atlanır.
        beklenen = self.kaynak.zemin.govde_kutusu(d.x, d.y, self.robot_yaricapi, self.robot_boyu)
        if beklenen is not None:
            for tur in ("bilinmeyen", "insan") if self.robot_insansi else ("bilinmeyen",):
                sigan = [i for i, (_, _, k) in enumerate(insanlar) if k.tur == tur and _sigar(k, beklenen)]
                if len(sigan) == 1:
                    insanlar = [v for i, v in enumerate(insanlar) if i != sigan[0]]
        s = []
        for yer, _, _ in insanlar:
            for n in yer:
                s.append(Insan(n.x, n.y, pay=n.pay))
        return tuple(s)

    def uygula(self, vx, vy, wz, eklemler):
        self.ic.uygula(vx, vy, wz, eklemler)

    def dur(self):
        self.ic.dur()

    def kapat(self):
        self.ic.kapat()


def _sigar(k, b, pay=0.10):
    """Kutu, robotun beklenen kutusunun içinde ve alt kenarı onunkine yakın mı?"""
    px, py = pay * (b[2] - b[0]), pay * (b[3] - b[1])
    return (k.x1 >= b[0] - px and k.x2 <= b[2] + px and k.y1 >= b[1] - py
            and b[3] - 3 * py <= k.y2 <= b[3] + py)
