"""Konum bekçisi: robotun bildirilen yeri, verilen komutla ve ölçülen hızla uyuşuyor mu?

Donmuş ya da yönü yanlış bir konum, zaman damgası taze olduğu için "yeni" görünür. Motor
ona güvenirse robotu yasak alana veya insanın üstüne sürebilir. İki denetim var:

  1. Kör yol: izin verdiğimiz komutlara uyan örnek bir robotun olacağı yer ile bildirilen
     yer arasındaki fark (metre). Robot göründüğü yerden bu kadar uzakta olabilir. Sınır
     payına eklenir; `kor_yol` değerini aşarsa kilit. Robot gerçekten ilerledikçe fark
     silinir: yavaş, hafif kayan veya ağır kalkan robot boş yere kilitlenmesin.
  2. Ölçülen hız ile konum değişimi, yön dahil, birbirini tutuyor mu? Tutmazsa kilit.

Göremediği: sabit kaymış konum (harita 30 cm yana kaymış gibi), küçük yön hatası ve
robotu komutun ima ettiği gibi gösteren, tutarlı biçimde yanlış veri.
"""
from __future__ import annotations

import math
from collections import deque

BLOK = 0.5              # s, silme bu aralıktaki net yola göre yapılır (gürültü yol sayılmasın)
SILME_BOY = 1.0         # her metre gerçek ilerleme, gidiş yönündeki farkın bu kadarını siler (gecikme, kayma)
SILME_EN = 0.15         # yana doğru farkın bu kadarını siler (yanlış yön yana doğru fark biriktirir)
PENCERE = 1.5           # s
OLCUM_ARASI = 0.5       # s, iki ölçüm bundan seyrekse (robot durdurulmuştu) aradaki hız bilinmez sayılır
DONUS_KORLUGU = 1.0     # radyan
DONUS_KAYMASI = 0.05    # rad/s, düz giderken bu kadar kendiliğinden sapma olağan sayılır


class KonumBekcisi:
    def __init__(self, profil):
        self.p = profil
        self._izinler = deque()     # (t, vx, vy, wz): robotun aldığı komutlar, bekçinin "dur"u dahil
        self._izin_an = None
        self.sifirla()

    def sifirla(self) -> None:
        self.kilit: str | None = None
        self._son = None
        self._ref = (0.0, 0.0)      # örnek robotun hızı, gövde ekseninde
        self._ref_w = 0.0
        self._yeniden_basla()

    def _yeniden_basla(self) -> None:
        self._fark = (0.0, 0.0)     # örnek robot - bildirilen yer, mekan ekseninde
        self._fark_w = 0.0
        self.kayip = 0.0            # m
        self.donus_kaybi = 0.0      # rad
        self._blok = None           # (t, x, y, yön)
        self._sayilan = self._sayilan_w = 0.0   # bu blokta silmeye sayılmış ilerleme
        self._pencere = deque()     # (t, x, y, Sx, Sy)
        self._S = (0.0, 0.0)

    def sicradi(self, d) -> None:
        """Konum aniden değişti (yeniden yer bulma): biriken karşılaştırmaları bırak."""
        self._yeniden_basla()
        self._son = d

    def izin(self, t, vx, vy, wz) -> None:
        """Robota giden her karar buraya da yazılır. Karar gecikirse geçidin bekçisi
        robotu durdurur; örnek robot da durur."""
        iz, son = self._izinler, self._izin_an
        if son is not None and t - son > self.p.en_uzun_dongu + 1e-6:
            iz.append((son + self.p.en_uzun_dongu, 0.0, 0.0, 0.0))
        self._izin_an = t
        if not iz or iz[-1][1:] != (vx, vy, wz):
            iz.append((t, vx, vy, wz))
        while len(iz) > 1 and iz[1][0] < t - 3.0:
            iz.popleft()

    def _ornek_robot(self, t0, t1, yon):
        """Örnek robotu t0'dan t1'e yürütür. (dx, dy, dönüş) mekan ekseninde."""
        p = self.p
        dx = dy = donus = 0.0
        izinler = list(self._izinler)
        if self._izin_an is not None:       # sonraki karar geciktiyse bekçi çoktan durdurdu
            izinler.append((self._izin_an + p.en_uzun_dongu, 0.0, 0.0, 0.0))
        n = max(1, math.ceil(min(t1 - t0, 2.0) / 0.025))
        h = (t1 - t0) / n
        j = 0
        for i in range(n):
            t = t0 + (i + 0.5) * h - p.gecikme
            while j + 1 < len(izinler) and izinler[j + 1][0] <= t:
                j += 1
            hx, hy, hw = izinler[j][1:] if izinler and izinler[j][0] <= t else (0.0, 0.0, 0.0)
            ex, ey = hx - self._ref[0], hy - self._ref[1]
            f = math.hypot(ex, ey)
            ivme = p.hizlanma if math.hypot(hx, hy) > math.hypot(*self._ref) else p.fren
            k = min(1.0, ivme * h / f) if f > 0 else 0.0
            self._ref = (self._ref[0] + k * ex, self._ref[1] + k * ey)
            m = p.donus_freni * h
            self._ref_w += max(-m, min(m, hw - self._ref_w))
            c, s = math.cos(yon), math.sin(yon)
            dx += (c * self._ref[0] - s * self._ref[1]) * h
            dy += (s * self._ref[0] + c * self._ref[1]) * h
            donus += self._ref_w * h
        return dx, dy, donus

    # ---- yeni ölçüm ----------------------------------------------------------
    def olcum(self, d) -> None:
        o = self._son
        if o is None:
            self._son = d
            self._pencere.append((d.t, d.x, d.y, 0.0, 0.0))
            return
        dt = d.t - o.t
        if dt <= 0:
            return
        dx, dy = d.x - o.x, d.y - o.y
        dyon = math.remainder(d.yon - o.yon, 2 * math.pi)
        orta = o.yon + dyon / 2
        c, s = math.cos(orta), math.sin(orta)
        self._son = d

        # 1. kör yol
        rx, ry, rw = self._ornek_robot(o.t, d.t, orta)
        fx, fy, fw = self._fark[0] + rx - dx, self._fark[1] + ry - dy, self._fark_w + rw - dyon
        if self._blok is None:
            self._blok = (o.t, o.x, o.y, o.yon)
        # Silme, ilerleme görüldüğü anda yapılır: konum tam blok ortasında donarsa,
        # donmadan önceki ilerleme donduktan sonra biriken farkı silemez.
        bx, by = d.x - self._blok[1], d.y - self._blok[2]
        net = math.hypot(bx, by)
        net_w = abs(math.remainder(d.yon - self._blok[3], 2 * math.pi))
        yeni = max(0.0, net - 0.05 - self._sayilan)
        if yeni > 0:                        # farkı gidiş doğrultusuna ve ona dik olana ayır
            self._sayilan += yeni
            ux, uy = bx / net, by / net
            boy, en = fx * ux + fy * uy, fy * ux - fx * uy
            boy = math.copysign(max(0.0, abs(boy) - SILME_BOY * yeni), boy)
            en = math.copysign(max(0.0, abs(en) - SILME_EN * yeni), en)
            fx, fy = boy * ux - en * uy, boy * uy + en * ux
        yeni_w = max(0.0, net_w - 0.05 - self._sayilan_w)
        self._sayilan_w += yeni_w
        fw = math.copysign(max(0.0, abs(fw) - SILME_BOY * yeni_w), fw)
        if d.t - self._blok[0] >= BLOK:
            self._blok, self._sayilan, self._sayilan_w = (d.t, d.x, d.y, d.yon), 0.0, 0.0
        fw = math.copysign(max(0.0, abs(fw) - DONUS_KAYMASI * dt), fw)
        self._fark, self._fark_w = (fx, fy), fw
        self.kayip, self.donus_kaybi = math.hypot(fx, fy), abs(fw)
        if self.kayip > self.p.kor_yol:
            self._kilitle("Robot komutun götüreceği yerde görünmüyor: takıldı ya da konumu yanlış")
        elif self.donus_kaybi > DONUS_KORLUGU:
            self._kilitle("Robot komuttaki gibi dönmüyor görünüyor: takıldı ya da yönü yanlış")

        # 2. ölçülen hız ile konum
        if dt > OLCUM_ARASI:                # arada hızı görmedik, toplanamaz: pencere baştan
            self._pencere.clear()
            self._pencere.append((d.t, d.x, d.y, *self._S))
            return
        vx, vy = (o.vx + d.vx) / 2, (o.vy + d.vy) / 2
        self._S = (self._S[0] + (c * vx - s * vy) * dt, self._S[1] + (s * vx + c * vy) * dt)
        w = self._pencere
        w.append((d.t, d.x, d.y, *self._S))
        while len(w) > 2 and w[1][0] <= d.t - PENCERE:
            w.popleft()
        px, py = d.x - w[0][1], d.y - w[0][2]
        qx, qy = self._S[0] - w[0][3], self._S[1] - w[0][4]
        if math.hypot(px - qx, py - qy) > 0.15 + 0.3 * max(math.hypot(px, py), math.hypot(qx, qy)):
            self._kilitle("Robotun yeri ile ölçülen hızı birbirini tutmuyor")

    def _kilitle(self, neden) -> None:
        if self.kilit is None:
            self.kilit = neden
