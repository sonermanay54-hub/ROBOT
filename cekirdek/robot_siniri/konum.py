"""Konum bekçisi: robotun bildirilen yeri, verilen komutla ve ölçülen hızla uyuşuyor mu?

Donmuş ya da yönü yanlış bir konum, zaman damgası taze olduğu için "yeni" görünür. Motor
ona güvenirse robotu yasak alana veya insanın üstüne sürebilir. Bir varsayım, iki denetim var:

  1. Kör yol: izin verdiğimiz komutlara uyan örnek bir robotun olacağı yer ile bildirilen yer
     arasındaki fark (metre). Sınır payına eklenir; `kor_yol` değerini aşarsa kilit. Bildirilen yer
     gerçekten ilerledikçe (titreme sayılmaz) fark o doğrultuda silinir, yana doğru pek az: tek eksen donmuş olabilir.
  0. Donma adayı: bildirilen yer + bu fark, yani konum donmuşsa robotun olduğu yer. Motor her sınırı HEM
     bildirilen yere HEM adaya göre korur; robot bir duvarın dibinde donsa da öbür duvara yürüyemez.
     Görülmeden gidilen yolun uzunluğu da bütçeyle sınırlı.
  2. Ölçülen hız ile konum değişimi, yön dahil, birbirini tutuyor mu? Tutmazsa kilit.

Tek eksen ya da yalnız yön donunca çoğu zaman yakalar, her zaman değil (SONUCLAR.md).
Göremediği: sabit kaymış konum (harita 30 cm yana kaymış gibi), geç gelen konum, küçük yön hatası ve
robotu komutun ima ettiği gibi gösteren, tutarlı biçimde yanlış veri. Bunların çoğu için bağımsız bir ikinci kaynak gerekir (IkinciKaynak).
"""
from __future__ import annotations

import math
from collections import deque

BLOK = 0.5              # s, silme bu aralıktaki net yola göre yapılır (gürültü yol sayılmasın)
SILME_BOY = 1.0         # her metre gerçek ilerleme, gidiş yönündeki farkın bu kadarını siler (gecikme, kayma)
SILME_EN = 0.06         # yana doğru farkın bu kadarını siler (yanlış yön yana doğru fark biriktirir)
PENCERE = 1.5           # s
OLCUM_ARASI = 0.5       # s, iki ölçüm bundan seyrekse (robot durdurulmuştu) aradaki hız bilinmez sayılır
CAPA = 0.10             # m, ortalama yer bu kadar değişince ilerleme görülmüş sayılır
CAPA_YON = 0.05         # rad, yön için aynısı
ORTALAMA = 0.25         # s, ortalaması alınan son yerler
IKINCI_YON_FARKI = 0.35 # radyan, iki kaynağın yönü bundan çok ayrışırsa kilit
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
        self._blok = None           # (t, yön)
        self._capa, self._capa_yon, self._aday, self._aday_yon = None, 0.0, None, 0.0
        self._yakin = deque()       # son ORTALAMA saniyenin yerleri (t, x, y)
        self.gorulmeyen = 0.0       # m, bildirilen yer değişmeden komutla gidilen yolun UZUNLUĞU
        self._sayilan_w = 0.0       # bu blokta silmeye sayılmış dönüş
        self._pencere = deque()     # (t, x, y, Sx, Sy)
        self._S = (0.0, 0.0)

    @property
    def aday(self):
        """Konum (ya da tek ekseni) donmuşsa robotun asıl yeri (x, y, yön): bildirilen yer + kör yol.
        Ölçüm yoksa None."""
        return self._aday

    @property
    def ornek_hiz(self):
        """Örnek robotun son ölçüm anındaki hızı, gövde ekseninde (vx, vy, wz)."""
        return (*self._ref, self._ref_w)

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

    def _ornek_robot(self, t0, t1):
        """Örnek robotu t0'dan t1'e yürütür. (ileri, sola, dönüş) gövde ekseninde."""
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
            dx += self._ref[0] * h
            dy += self._ref[1] * h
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

        # 1. kör yol: örnek robot, bildirilen yerin ne kadar önünde?
        self._yakin.append((d.t, d.x, d.y))
        while self._yakin[0][0] < d.t - ORTALAMA:
            self._yakin.popleft()
        if self._capa is None:
            self._capa, self._capa_yon, self._aday_yon = (o.x, o.y), o.yon, o.yon
        a = self._aday_yon + self._ref_w * dt / 2
        gx, gy, rw = self._ornek_robot(o.t, d.t)
        ac, as_ = math.cos(a), math.sin(a)
        fx, fy = self._fark[0] + ac * gx - as_ * gy - dx, self._fark[1] + as_ * gx + ac * gy - dy
        self._aday_yon += rw
        self.gorulmeyen += math.hypot(gx, gy)
        # İlerleme, son yerlerin ORTALAMASI çapadan uzaklaşınca görülmüş sayılır (titreme ilerleme
        # değildir; fsum: her Python sürümünde aynı sonuç) ve farkı yalnız o doğrultuda siler: öbür eksen hâlâ donmuş olabilir.
        ox = math.fsum(q[1] for q in self._yakin) / len(self._yakin)
        oy = math.fsum(q[2] for q in self._yakin) / len(self._yakin)
        bx, by = ox - self._capa[0], oy - self._capa[1]
        net = math.hypot(bx, by)
        if net > CAPA:
            ux, uy = bx / net, by / net
            boy, en = fx * ux + fy * uy, fy * ux - fx * uy
            boy = math.copysign(max(0.0, abs(boy) - SILME_BOY * net), boy)
            en = math.copysign(max(0.0, abs(en) - SILME_EN * net), en)
            fx, fy = boy * ux - en * uy, boy * uy + en * ux
            self.gorulmeyen = max(0.0, self.gorulmeyen - 1.5 * net)
            self._capa = (ox, oy)
            sapma = math.remainder(self._aday_yon - d.yon, 2 * math.pi)     # yer canlıysa yön de büyük olasılıkla canlı
            self._aday_yon -= max(-net, min(net, sapma))
        if abs(math.remainder(d.yon - self._capa_yon, 2 * math.pi)) > CAPA_YON:
            self._capa_yon = self._aday_yon = d.yon
        self._aday = (d.x + fx, d.y + fy, self._aday_yon)
        fw = self._fark_w + rw - dyon
        if self._blok is None:
            self._blok = (o.t, o.yon)
        yeni_w = max(0.0, abs(math.remainder(d.yon - self._blok[1], 2 * math.pi)) - 0.05 - self._sayilan_w)
        self._sayilan_w += yeni_w
        fw = math.copysign(max(0.0, abs(fw) - SILME_BOY * yeni_w), fw)
        if d.t - self._blok[0] >= BLOK:
            self._blok, self._sayilan_w = (d.t, d.yon), 0.0
        fw = math.copysign(max(0.0, abs(fw) - DONUS_KAYMASI * dt), fw)
        self._fark, self._fark_w = (fx, fy), fw
        self.kayip, self.donus_kaybi = math.hypot(fx, fy), abs(fw)
        if self.kayip > self.p.kor_yol or self.gorulmeyen > 2 * self.p.kor_yol:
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


class IkinciKaynak:
    """Bağımsız ikinci konum kaynağı (örneğin kameranın yanında odometri). İlk ölçümü mekan
    ekseninde olmalı; sonrasında yalnız DEĞİŞİMLERİ kullanılır. Zamanla kaydığı için kestirim,
    gidilen yolla orantılı olarak birinciye doğru çekilir. İkisi ayrışırsa kilit."""

    def __init__(self, profil):
        self.p = profil
        self.var = False                # bir kez görüldüyse artık hep beklenir
        self.kilit: str | None = None
        self.fark = 0.0                 # m, iki kaynağın son uzaklığı
        self._ham = None
        self.yer = None                 # ikinciye göre robotun yeri (x, y, yön), son ölçümünde
        self._iz = deque()              # (t, x, y, yön): son 1 s

    def onayla(self, d) -> None:
        """İnsan birinci kaynağın gösterdiği yeri doğruladı: ikinci ona eşitlenir."""
        self.kilit, self.fark = None, 0.0
        self._iz.clear()
        self.yer = None if d is None else (d.x, d.y, d.yon)

    def olcum(self, q, d) -> None:
        """q: ikinci kaynağın ölçümü (t, x, y, yön). d: birincinin son ölçümü."""
        o, self.var = self._ham, True
        if o is not None and q.t <= o.t:
            q = o                       # yeni ölçüm yok ya da sırası karışmış: son ölçümle devam
        if self.yer is None:
            self.yer = (q.x, q.y, q.yon)
        elif o is None or q.t > o.t:
            o = o or q
            dw = math.remainder(q.yon - o.yon, 2 * math.pi)
            a = self.yer[2] - o.yon         # ikincinin kendi ekseninden kestirimin eksenine
            c, s = math.cos(a), math.sin(a)
            dx, dy = q.x - o.x, q.y - o.y
            self.yer = (self.yer[0] + c * dx - s * dy, self.yer[1] + s * dx + c * dy, self.yer[2] + dw)
        self._ham = q
        if not self._iz or q.t > self._iz[-1][0]:
            self._iz.append((q.t, *self.yer))
        while self._iz[0][0] < q.t - 1.0:
            self._iz.popleft()
        # Birincinin ölçüm anındaki yer ile karşılaştır (iki kaynak aynı anda ölçmez).
        x, y, yon = self._o_an(d.t)
        ex, ey, ew = d.x - x, d.y - y, math.remainder(d.yon - yon, 2 * math.pi)
        self.fark = math.hypot(ex, ey)
        if self.fark > self.p.ikinci_fark or abs(ew) > IKINCI_YON_FARKI:
            self.kilit = self.kilit or "İki konum kaynağı birbirini tutmuyor"
        if o is not None and self.fark > 0:
            yol, donus = math.hypot(q.x - o.x, q.y - o.y), abs(math.remainder(q.yon - o.yon, 2 * math.pi))
            k = min(1.0, self.p.ikinci_kayma * yol / self.fark)
            w = max(-1.0, min(1.0, ew / (self.p.ikinci_kayma * (yol + donus) + 1e-12))) * self.p.ikinci_kayma * (yol + donus)
            self.yer = (self.yer[0] + k * ex, self.yer[1] + k * ey, self.yer[2] + w)

    def _o_an(self, t):
        iz = self._iz
        if t >= iz[-1][0] or len(iz) == 1:
            return iz[-1][1:]
        if t <= iz[0][0]:
            return iz[0][1:]
        for a, b in zip(iz, list(iz)[1:]):
            if t <= b[0]:
                k = (t - a[0]) / (b[0] - a[0])
                return tuple(a[i] + k * (b[i] - a[i]) for i in (1, 2, 3))
        return iz[-1][1:]
