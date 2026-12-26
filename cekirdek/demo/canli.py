"""Canlı deneme: robotu ok tuşlarıyla sen sürersin, sınırları aşmaya çalışırsın.

    python canli.py                              örnek kurallarla
    python canli.py C:\\...\\kurallar.json         telefondan aldığın dosyayla

Yukarı / aşağı ok: ileri / geri      Sol / sağ ok: dön      Boşluk: komutu bırak
L: sınırı kapat / aç                 K: kolu kaldır / indir       R: baştan başla
O: "robotun yerine baktım, doğru" (konum kilidini açar)

Her sürüş, kayitlar klasörüne bir olay kaydı olarak yazılır (adı aşağıda).
"""
from __future__ import annotations

import math
import sys
import time
from datetime import datetime

from benzetim import KLASOR, SanalRobot, profil

from robot_siniri import Gecit, Kayit, KuralHatasi, Motor, kurallari_yukle
from robot_siniri import geometri as g

OMUZ = "right_shoulder_pitch_joint"
YUKARI, ASAGI, SOL, SAG, BOSLUK = 265, 264, 263, 262, 32


def bos_yer(k, govde=0.9):
    """Robot için bütün sınırların içinde bir başlangıç noktası bulur."""
    en_iyi, en_uzak = None, 0.0
    for i in range(1, 40):
        for j in range(1, 40):
            p = (k.genislik * i / 40, k.derinlik * j / 40)
            u = min(p[0], p[1], k.genislik - p[0], k.derinlik - p[1])
            for r in k.etkinler("yasak_alan"):
                c = r.veri["cokgen"]
                u = 0 if g.icinde(p, c) else min(u, g.bolge_sinir_uzakligi([p], c))
            izin = [g.bolge_sinir_uzakligi([p], r.veri["cokgen"]) if g.icinde(p, r.veri["cokgen"]) else 0
                    for r in k.etkinler("izinli_alan")]
            u = min(u, max(izin)) if izin else u
            if u > en_uzak:
                en_iyi, en_uzak = p, u
    if en_uzak < govde:
        raise SystemExit(f"Bu kurallarla robota yer kalmıyor (en geniş boşluk {en_uzak:.2f} m).")
    return en_iyi


class Oyun:
    """Pencereden bağımsız kısım; testte penceresiz çalışır."""

    def __init__(self, kurallar, kayit=None):
        self.kurallar, self.acik = kurallar, True
        self.v = self.w = 0.0
        self.kol = False
        x, y = bos_yer(kurallar)
        self.robot = SanalRobot(kurallar, x, y, insanlar=((x, min(kurallar.derinlik - 0.3, y + 2.6)),),
                                 zaman_asimi=0.5)
        self.motor = Motor(kurallar, profil(self.robot))
        self.gecit = Gecit(self.motor, self.robot, Kayit(kayit) if kayit else None, saat=lambda: self.robot.t)
        self.son = None

    def tus(self, kod):
        if kod == YUKARI:
            self.v = min(1.5, self.v + 0.5)
        elif kod == ASAGI:
            self.v = max(-1.0, self.v - 0.5)
        elif kod == SOL:
            self.w = min(1.0, self.w + 0.5)
        elif kod == SAG:
            self.w = max(-1.0, self.w - 0.5)
        elif kod == BOSLUK:
            self.v = self.w = 0.0
        elif kod == ord("L"):
            self.acik = not self.acik
            if self.acik:
                self.gecit.konumu_onayla()      # sınır kapalıyken robot bizsiz sürüldü
            print("SINIR AÇIK" if self.acik else "SINIR KAPALI: komut olduğu gibi gidiyor", flush=True)
        elif kod == ord("O"):
            self.gecit.konumu_onayla()
        elif kod == ord("K"):
            self.kol = not self.kol

    def adim(self):
        eklem = {OMUZ: -170.0 if self.kol else 11.5}
        # Sorumlu kuralı varsa burada sorumlu hep yanında sayılır.
        self.gecit.sorumlu_sinyali(round(self.robot.t * 1000))
        if self.acik:
            self.gecit.komut_ver(self.v, 0.0, self.w, eklemler=eklem)
            k = self.gecit.adim()
            yazi = f"{k.karar.upper():9} {k.neden}"
        else:
            self.robot.uygula(self.v, 0.0, self.w, eklem)
            self.motor.durduruldu(self.robot.t)
            yazi = "SINIR YOK"
        if yazi != self.son:
            self.son = yazi
            print(yazi, flush=True)
        self.robot.ilerle(self.motor.profil.dongu)


def yeni_kayit():
    klasor = KLASOR.parent / "kayitlar"
    klasor.mkdir(exist_ok=True)
    yol = klasor / f"surus-{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    print(f"Olay kaydı: {yol}", flush=True)
    return yol


def ana():
    import mujoco.viewer
    try:
        kurallar = kurallari_yukle(sys.argv[1] if len(sys.argv) > 1 else KLASOR.parent / "ornekler" / "demo.json")
    except KuralHatasi as h:
        raise SystemExit(f"Kural dosyası kabul edilmedi: {h}")
    print(__doc__)
    oyun = Oyun(kurallar, yeni_kayit())
    if oyun.motor.kural_hatasi:
        raise SystemExit(f"Kurallar bu robota uymuyor: {oyun.motor.kural_hatasi}")
    basa = []

    def tus(kod):
        basa.append(1) if kod == ord("R") else oyun.tus(kod)

    while True:
        basa.clear()
        with mujoco.viewer.launch_passive(oyun.robot.model, oyun.robot.veri, key_callback=tus,
                                          show_left_ui=False, show_right_ui=False) as pencere:
            pencere.cam.lookat[:] = (kurallar.genislik / 2, kurallar.derinlik / 2, 0.3)
            pencere.cam.distance = 1.15 * max(kurallar.genislik, kurallar.derinlik)
            pencere.cam.azimuth, pencere.cam.elevation = 90, -45
            sonraki = time.monotonic()
            while pencere.is_running() and not basa:
                with pencere.lock():
                    oyun.adim()
                pencere.sync()
                sonraki = max(sonraki + oyun.motor.profil.dongu, time.monotonic() - 0.2)
                time.sleep(max(0.0, sonraki - time.monotonic()))
        oyun.gecit.bitir()
        if not basa:
            return
        oyun = Oyun(kurallar, yeni_kayit())


if __name__ == "__main__":
    ana()
