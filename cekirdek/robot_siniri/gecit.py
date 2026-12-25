"""Geçit: komut kaynağı ile robotun arasına girer.

    kumanda / yapay zeka  -->  Gecit (Motor + Kayit)  -->  RobotBaglantisi

Robotun komutu YALNIZCA buradan alması gerekir. Robota giden ikinci bir yol
(üreticinin uygulaması, Bluetooth kumandası, robotun kendi kararı) varsa bu katman
onu göremez ve sınırlayamaz.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import replace

from .motor import DUR, KOMUT_OMRU, Durum, Karar, Komut, Motor


class Gecit:
    def __init__(self, motor: Motor, baglanti, kayit=None, saat=time.monotonic):
        self.motor, self.baglanti, self.kayit, self.saat = motor, baglanti, kayit, saat
        self._kilit = threading.RLock()          # komut ve düğme durumu
        self._gonderim = threading.RLock()       # robota tek seferde tek kişi yazar
        self._dur_sayisi = 0
        self._komut: Komut | None = None
        self._islenen: Komut | None = None
        self._islenen_an = 0.0
        self._sinyaller: deque = deque(maxlen=100)
        self._onay = False
        self._acil = False
        self._kapali = False
        self._son_adim = None
        self._bitti = threading.Event()
        self._ipler: list[threading.Thread] = []
        self.son_karar: Karar | None = None
        self.hatalar: list[str] = []

    # ---- dışarıdan çağrılanlar ----------------------------------------------
    def komut_ver(self, vx=0.0, vy=0.0, wz=0.0, t=None, sira=None, eklemler=None) -> None:
        """t ve sira verilmezse geçit kendisi basar. O zaman yolda gecikmiş veya
        tekrarlanmış komut ayırt EDİLEMEZ; mümkünse ikisini de kaynak versin."""
        with self._kilit:
            if sira is None:
                sira = (self._komut.sira if self._komut and isinstance(self._komut.sira, int)
                        else self.motor._son_sira or 0) + 1
            self._komut = Komut(vx, vy, wz, self.saat() if t is None else t, sira,
                                dict(eklemler) if isinstance(eklemler, dict) else {})

    def sorumlu_sinyali(self, sira) -> None:
        """Sorumlunun telefonundan her "buradayım" geldiğinde çağrılır. Zamanı geçit basar."""
        with self._kilit:
            self._sinyaller.append((self.saat(), sira))

    def sorumluyu_onayla(self) -> None:
        """Telefon sustuktan sonra insanın "devam" demesi. Bir sonraki adımda işlenir;
        telefon o an bağlı değilse kilit açılmaz, onay saklanmaz."""
        with self._kilit:
            self._komut = None              # susmadan önceki komut canlanmasın
            self._onay = True

    def durdur(self) -> None:
        """Kullanıcının durdur düğmesi. devam() denene kadar geçerli."""
        with self._kilit:
            self._acil = True
            self._komut = None              # durdurmadan önceki komut canlanmasın
        self._robotu_durdur()
        self._olay("acil_dur")

    def devam(self) -> None:
        with self._kilit:
            self._komut = self._islenen = None
            self._acil = False
        self._olay("devam")

    def kurallari_degistir(self, kurallar, hata=None) -> bool:
        with self._kilit:
            self._komut = self._islenen = None
            tamam = self.motor.kurallari_degistir(kurallar, hata)
        self._robotu_durdur()
        self._olay("kural_degisti", kural_ozet=self.motor.kural_ozeti or "gecersiz")
        return tamam

    # ---- denetim döngüsü ----------------------------------------------------
    def _dur_karari(self, neden, kural=("_sistem",)) -> Karar:
        return Karar(DUR, 0.0, 0.0, 0.0, tuple(kural), neden, dict(self.motor._son_eklem), tam_dur=True)

    def adim(self) -> Karar:
        """Tek denetim döngüsü."""
        if self._kapali:
            return self._dur_karari("Geçit kapalı")
        dur_sayisi = self._dur_sayisi
        d = None
        try:
            d = self.baglanti.durum_oku(self.saat())
        except Exception as h:              # noqa: BLE001
            self._hata("durum okunamadı", h)
        with self._kilit:
            # Saat okumadan SONRA alınır: okuma uzun sürdüyse veri yaşlı görünmeli.
            simdi = self.saat()
            komut, karar = self._komut, None
            while self._sinyaller:
                self.motor.sorumlu_sinyali(simdi, *self._sinyaller.popleft())
            if self._onay:
                self._onay = False
                self.motor.sorumluyu_onayla(simdi)
            if self._acil:
                karar = self._dur_karari("Durdur düğmesine basıldı", ("_kullanici",))
            elif komut is None or (komut is self._islenen and simdi - self._islenen_an > KOMUT_OMRU):
                karar = self._dur_karari("Yeni komut gelmiyor")
            elif komut is self._islenen:
                karar = self.motor.yeniden_degerlendir(simdi, d, komut)
            else:
                self._islenen, self._islenen_an = komut, simdi
                karar = self.motor.karar_ver(simdi, d, komut)

        sorun = self._gonder(karar, simdi, dur_sayisi)
        if sorun:
            if karar.karar == DUR:          # durma nedeni de kaybolmasın
                karar = replace(karar, alarm=sorun)
            else:
                karar = replace(self._dur_karari(sorun), alarm=karar.alarm)
        if karar.karar == DUR:
            self.motor.durduruldu(simdi)
        if self.kayit is not None:
            try:
                self.kayit.ekle(simdi, komut or Komut(), karar,
                                (d.x, d.y) if isinstance(d, Durum) else None, durum=d)
            except Exception as h:          # noqa: BLE001 - kayıt yoksa hareket de yok
                self._hata("kayıt yazılamadı", h)
                self._robotu_durdur()
                karar = self._dur_karari("Kayıt yazılamıyor")
        self.son_karar, self._son_adim = karar, simdi
        return karar

    def _gonder(self, karar, simdi, dur_sayisi) -> str | None:
        """Kararı robota iletir. İletmediyse nedenini döndürür ve robotu durdurur."""
        with self._gonderim:
            if karar.karar == DUR and (karar.tam_dur or not karar.eklemler):
                return None if self._robotu_durdur() else "Dur komutu gönderilemedi"
            if self._kapali or self._acil or dur_sayisi != self._dur_sayisi:
                self._robotu_durdur()
                return "Bu sırada durdurma geldi"
            if self.saat() - simdi > self.motor.profil.dongu:
                self._robotu_durdur()
                return "Karar gönderilemeden eskidi"
            try:
                self.baglanti.uygula(karar.vx, karar.vy, karar.wz, karar.eklemler)
                return None
            except Exception as h:          # noqa: BLE001
                self._hata("komut gönderilemedi", h)
                self._robotu_durdur()
                return "Komut robota gönderilemedi"

    def _robotu_durdur(self) -> bool:
        with self._gonderim:
            self._dur_sayisi += 1
            try:
                self.baglanti.dur()
                return True
            except Exception as h:          # noqa: BLE001
                self._hata("DUR GÖNDERİLEMEDİ, robotun kendi acil durdurmasını kullanın", h)
                return False

    def _hata(self, ne, h):
        self.hatalar = (self.hatalar + [f"{ne}: {type(h).__name__}: {h}"])[-50:]

    def _olay(self, tur, **ek):
        if self.kayit is None:
            return
        try:
            self.kayit.olay(tur, self.saat(), **ek)
        except Exception as h:              # noqa: BLE001
            self._hata("olay yazılamadı", h)

    # ---- sürekli çalışma ----------------------------------------------------
    def baslat(self) -> None:
        self._bitti.clear()
        self._kapali = False
        self._son_adim = self.saat()
        for hedef in (self._dongu, self._bekci):
            ip = threading.Thread(target=hedef, daemon=True)
            ip.start()
            self._ipler.append(ip)

    def _dongu(self):
        ara = self.motor.profil.dongu
        hedef = time.monotonic() + ara
        while not self._bitti.wait(max(0.0, hedef - time.monotonic())):
            hedef = max(hedef + ara, time.monotonic())
            try:
                self.adim()
            except Exception as h:          # noqa: BLE001
                self._hata("döngü hatası", h)
                self._robotu_durdur()

    def _bekci(self):
        """Döngü takılırsa robotu durdurur. Bilgisayar tamamen donarsa bu da çalışmaz;
        o durumda robotun kendi komut zaman aşımı gerekir."""
        p = self.motor.profil
        while not self._bitti.wait(p.dongu / 5):
            if self.saat() - self._son_adim > p.en_uzun_dongu - p.dongu / 5:
                self._robotu_durdur()

    def bitir(self) -> None:
        with self._gonderim:
            self._kapali = True             # bundan sonra hiçbir "uygula" geçemez
            self._robotu_durdur()
        self._bitti.set()
        for ip in self._ipler:
            ip.join(1.0)
        self._ipler.clear()
        self._robotu_durdur()
        self._olay("kapanis")
