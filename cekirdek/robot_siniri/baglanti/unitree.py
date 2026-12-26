"""Unitree G1 (EDU) ve Go2 bağlantısı, resmi unitree_sdk2py paketiyle.

GERÇEK ROBOTTA DENENMEDİ. Kaynaklar ve sınananlar: belgeler/baglantilar.md
İmzalar, konu adları ve hata kodları unitree_sdk2py 1.0.2 kaynağından okundu.

Bu katman yalnızca KENDİSİNDEN geçen komutu sınırlar. Unitree uygulaması, kumanda,
robotun kendi özerkliği ya da aynı ağdaki başka bir SDK programı ayrı yollardır;
buradan görülmez ve durdurulmaz.

Damp (sönümleme) ve ZeroTorque (sıfır tork) burada HİÇ çağrılmaz: insansı robot düşer.
Robotu ayağa kaldırmak ve yürüme kipine almak da insana bırakılır.
"""
from __future__ import annotations

import math
import threading
import time
from collections import Counter
from datetime import datetime

from ..motor import Durum
from .ros2 import BaglantiHatasi, MekanKaymasi
from .temel import RobotBaglantisi

# Kaynak: unitree_sdk2_python/example/g1/high_level/g1_arm7_sdk_dds_example.py, G1JointIndex
# (29 serbestlikli G1). Eklem adları: unitree_mujoco g1_29dof.xml, motor sırası aynıdır.
G1_EKLEMLER = {ad + "_joint": i for i, ad in enumerate((
    "left_hip_pitch", "left_hip_roll", "left_hip_yaw", "left_knee",
    "left_ankle_pitch", "left_ankle_roll",
    "right_hip_pitch", "right_hip_roll", "right_hip_yaw", "right_knee",
    "right_ankle_pitch", "right_ankle_roll",
    "waist_yaw", "waist_roll", "waist_pitch",
    "left_shoulder_pitch", "left_shoulder_roll", "left_shoulder_yaw", "left_elbow",
    "left_wrist_roll", "left_wrist_pitch", "left_wrist_yaw",
    "right_shoulder_pitch", "right_shoulder_roll", "right_shoulder_yaw", "right_elbow",
    "right_wrist_roll", "right_wrist_pitch", "right_wrist_yaw"))}
_BEL = (12, 13, 14)
_YALNIZ_29 = (13, 14, 20, 21, 27, 28)       # 23 serbestliklide geçersiz (aynı kaynak)
_AGIRLIK = 29                               # kNotUsedJoint: arm_sdk karışım ağırlığı
_KP, _KD = 60.0, 1.5                        # aynı örnekteki kazançlar


def g1_kol_eklemleri(serbestlik: int) -> frozenset:
    """Bu bağlantıyla sürülebilen eklemler; RobotProfili(eklemler=...) için."""
    if serbestlik not in (23, 29):
        raise ValueError("G1 serbestlik sayısı 23 ya da 29 olmalı")
    return frozenset(ad for ad, i in G1_EKLEMLER.items()
                     if i >= 15 and (serbestlik == 29 or i not in _YALNIZ_29))


# Kaynak: unitree_sdk2py/rpc/internal.py, go2/sport/sport_api.py; 73xx: unitree_sdk2
# include/unitree/robot/g1/loco/g1_loco_error.hpp
_KODLAR = {
    3001: "bilinmeyen hata", 3102: "istek gönderilemedi (robot ağda görünmüyor)",
    3103: "işlev kayıtlı değil", 3104: "robot süresinde yanıt vermedi",
    3105: "yanıt başka isteğe ait", 3106: "yanıt verisi bozuk", 3107: "kiralama geçersiz",
    3201: "robot yanıt gönderemedi", 3202: "robotta iç hata",
    3203: "robot bu işlevi desteklemiyor", 3204: "robot değerleri kabul etmedi",
    3205: "denetim başka programda", 3206: "kiralama yok", 3207: "kiralama zaten var",
    4201: "hareket servisi zaman aşımı", 4202: "hareket servisi hazır değil",
    7301: "yürüme durumu hazır değil (robot yürüme kipinde mi?)",
}


class SaatEsleyici:
    """Robotun kendi saatindeki damgayı bizim tek yönlü saate çevirir.

    İki saatin farkı bilinmez. Şimdiye kadarki EN HIZLI mesajın gecikmesi sıfır sayılır;
    daha geç gelen mesaj o kadar eski görünür. Yani her mesajda ortak olan gecikme
    ÖLÇÜLEMEZ, RobotProfili.gecikme içine katılmalıdır. Saatlerin yavaş kayması için
    milyonda 100'lük pay var; daha çok kayarsa veri eskir ve robot durur.
    """
    KAYMA = 1e-4

    def __init__(self):
        self.sifirla()

    def sifirla(self):
        self._fark = self._an = self._son = None

    def cevir(self, damga: float, varis: float) -> float | None:
        """Ölçüm anı; damga ilerlemiyorsa None."""
        if self._son is not None and damga <= self._son:
            return None
        fark = varis - damga
        if self._fark is not None:
            fark = min(fark, self._fark + self.KAYMA * max(0.0, varis - self._an))
        self._fark, self._an, self._son = fark, varis, damga
        return damga + fark


def _sdk():
    try:
        from unitree_sdk2py.core import channel
        return channel
    except ImportError as h:
        raise BaglantiHatasi(f"Unitree SDK yüklenemedi ({h}). "
                             "Kurmak için: pip install unitree_sdk2py") from h


class _UnitreeBaglantisi(RobotBaglantisi):
    KONUM_KONUSU = ""

    def __init__(self, ag_arayuzu: str, kayma: MekanKaymasi, *, hiz_ekseni: str,
                 konum_konusu: str | None = None, insan_kaynagi=None, ikinci_kaynagi=None,
                 varis_zamanini_kabul_et=False, rpc_suresi=0.15, dds_alani=0,
                 olculen_zaman_asimi: float | None = None,
                 saat=time.monotonic):
        """
        ag_arayuzu: robota bağlı ağ kartının adı, örn. "eth0".
        kayma: robot odometrisinden mekana geçiş; tahmin edilmez, verilmek zorunda.
        hiz_ekseni: durum mesajındaki hız "dunya" (odometri) mı "govde" ekseninde mi?
        insan_kaynagi: f() -> (Insan demeti, ölçüm anı) ya da None. Mekan ekseninde ve
            aynı tek yönlü saatte. SDK insan konumu vermez, o yüzden dışarıdan gelir.
        ikinci_kaynagi: f() -> IkinciKonum ya da None. Robotun kendi odometrisinden BAĞIMSIZ bir
            konum (tavandaki kamera gibi), mekan ekseninde, ölçüm anı aynı tek yönlü saatte.
            Verilirse zorunludur: gelmez ya da eskirse robot durur. Hazır kaynağı yoktur.
        varis_zamanini_kabul_et: robot damgayı boş bırakıyorsa varış anını kullan.
            O durumda gecikmiş veri taze görünür.
        olculen_zaman_asimi: program `kill -9` ile öldürülünce robotun kaç saniyede durmaya
            başladığı. ROBOTTA ÖLÇÜLMELİ; belgedeki sayıyı yazmayın. Boşsa geçit uyarır.
        """
        self.zaman_asimi = olculen_zaman_asimi
        if not ag_arayuzu or not isinstance(ag_arayuzu, str):
            raise ValueError("Robota bağlı ağ arayüzünün adını verin, örn. 'eth0'")
        if not isinstance(kayma, MekanKaymasi):
            raise ValueError("Odometriden mekana geçiş verilmedi: kayma=MekanKaymasi(x, y, yon_derece)")
        if hiz_ekseni not in ("dunya", "govde"):
            raise ValueError("hiz_ekseni belirlenmeli: 'dunya' ya da 'govde'. Nasıl ölçüleceği "
                             "belgeler/baglantilar.md içinde")
        if not 0.02 <= rpc_suresi <= 0.2:
            raise ValueError("rpc_suresi 0,02 ile 0,2 s arasında olmalı (geçit döngüsü beklemesin)")
        self.kayma, self._hiz_ekseni, self._saat = kayma, hiz_ekseni, saat
        self._insan_kaynagi, self._varis_kabul = insan_kaynagi, varis_zamanini_kabul_et
        self._ikinci_kaynagi, self.ikinci_kaynak = ikinci_kaynagi, ikinci_kaynagi is not None
        self._kilit = threading.Lock()
        self._esleyici = SaatEsleyici()
        self._durum: Durum | None = None
        self._kapandi = False
        self.atilan: Counter = Counter()

        kanal = _sdk()
        from unitree_sdk2py.idl.unitree_go.msg.dds_ import SportModeState_
        kanal.ChannelFactoryInitialize(dds_alani, ag_arayuzu)
        self._kur(kanal, rpc_suresi)
        self._abone = kanal.ChannelSubscriber(konum_konusu or self.KONUM_KONUSU, SportModeState_)
        # Kuyruk 0: SDK kuyruğu dolunca YENİ mesajı atar, eskisini tutar (utils/bqueue.py).
        self._abone.Init(self._durum_geldi, 0)

    def _kur(self, kanal, rpc_suresi):
        raise NotImplementedError

    def saati_yeniden_esle(self) -> None:
        """Robotun saati değiştiyse (yeniden başlama, NTP) bir insan görüp çağırır."""
        with self._kilit:
            self._esleyici.sifirla()
            self._durum = None

    def _durum_geldi(self, m) -> None:
        try:
            varis = self._saat()
            damga = m.stamp.sec + m.stamp.nanosec * 1e-9
            with self._kilit:
                if damga > 0:
                    t = self._esleyici.cevir(damga, varis)
                else:
                    t = varis if self._varis_kabul else None
                if t is None:
                    self.atilan["konum: damga ilerlemiyor" if damga > 0
                                else "konum: robot zaman damgası vermiyor"] += 1
                    return
                yon = float(m.imu_state.rpy[2])
                vx, vy = float(m.velocity[0]), float(m.velocity[1])
                if self._hiz_ekseni == "dunya":
                    c, s = math.cos(yon), math.sin(yon)
                    vx, vy = c * vx + s * vy, -s * vx + c * vy
                x, y = self.kayma.nokta(float(m.position[0]), float(m.position[1]))
                self._durum = Durum(t=t, x=x, y=y, yon=self.kayma.yon(yon), vx=vx, vy=vy,
                                    wz=float(m.yaw_speed))
        except Exception as h:      # noqa: BLE001 - DDS ipliğine hata sızmasın; veri eskir, durulur
            self.atilan[f"konum: {type(h).__name__}"] += 1

    def _eklem_olcumu(self) -> tuple[dict | None, float | None]:
        return None, None

    def durum_oku(self, simdi: float) -> Durum | None:
        with self._kilit:
            d = self._durum
        if d is None:
            return None
        insan = self._insan_kaynagi() if self._insan_kaynagi is not None else None
        eklemler, eklem_t = self._eklem_olcumu()
        return Durum(t=d.t, x=d.x, y=d.y, yon=d.yon, vx=d.vx, vy=d.vy, wz=d.wz,
                     insanlar=tuple(insan[0]) if insan else None,
                     insan_t=insan[1] if insan else None,
                     saat=datetime.now(), eklemler=eklemler, eklem_t=eklem_t,
                     ikinci=self._ikinci_kaynagi() if self.ikinci_kaynak else None,
                     ikinci_bekleniyor=self.ikinci_kaynak)

    @staticmethod
    def _kod(ne: str, kod) -> None:
        if kod != 0:
            raise BaglantiHatasi(f"{ne} başarısız, kod {kod}: {_KODLAR.get(kod, 'belgelenmemiş kod')}")

    def _acik_mi(self):
        if self._kapandi:
            raise BaglantiHatasi("Unitree bağlantısı kapalı")

    def kapat(self) -> None:
        if self._kapandi:
            return
        try:
            self.dur()
        finally:
            self._kapandi = True
            self._abone.Close()


class UnitreeG1(_UnitreeBaglantisi):
    """G1 EDU. Hız: "sport" servisi SetVelocity. Kollar (isteğe bağlı): rt/arm_sdk.

    LocoClient.Move ve StopMove, SetVelocity'yi çağırıp dönen hata kodunu ATAR (SDK 1.0.2).
    Hatayı görebilmek için burada SetVelocity doğrudan çağrılır; StopMove'un gövdesi
    zaten SetVelocity(0, 0, 0)'dır.
    """
    KONUM_KONUSU = "rt/odommodestate"

    def __init__(self, ag_arayuzu: str, kayma: MekanKaymasi, *, hiz_ekseni="dunya",
                 komut_suresi=0.5, kol_serbestlik: int | None = None, **ek):
        """
        komut_suresi: robotun hız komutunu en çok ne kadar sürdüreceği (SetVelocity duration).
            Program ölürse robotun durması buna dayanır. 1 s'den uzunu kabul edilmez.
        kol_serbestlik: None = kollar sürülmez. Sürülecekse robotun gerçek sayısı: 23 ya da 29.
        """
        if not 0.2 <= komut_suresi <= 1.0:
            raise ValueError("komut_suresi 0,2 ile 1,0 s arasında olmalı")
        self._kollar = g1_kol_eklemleri(kol_serbestlik) if kol_serbestlik is not None else frozenset()
        self._sure = float(komut_suresi)
        self._olcum: tuple | None = None        # (29 açı radyan, varış anı)
        self._son_tik = None
        self._hedef: dict[int, float] | None = None     # sıra -> radyan
        self._kol_kilidi = threading.Lock()
        super().__init__(ag_arayuzu, kayma, hiz_ekseni=hiz_ekseni, **ek)

    def _kur(self, kanal, rpc_suresi):
        from unitree_sdk2py.g1.loco.g1_loco_client import LocoClient
        # Durdurma ayrı istemciden gider: hız isteği yanıt beklerken "dur" onu beklemesin.
        self._istemci, self._dur_istemci = LocoClient(), LocoClient()
        for i in (self._istemci, self._dur_istemci):
            i.SetTimeout(rpc_suresi)
            i.Init()
        self._eklem_abone = self._kol_yayin = None
        if self._kollar:
            from unitree_sdk2py.idl.default import unitree_hg_msg_dds__LowCmd_
            from unitree_sdk2py.idl.unitree_hg.msg.dds_ import LowCmd_, LowState_
            from unitree_sdk2py.utils.crc import CRC
            self._kol_mesaji, self._crc = unitree_hg_msg_dds__LowCmd_(), CRC()
            self._kol_yayin = kanal.ChannelPublisher("rt/arm_sdk", LowCmd_)
            self._kol_yayin.Init()
            self._eklem_abone = kanal.ChannelSubscriber("rt/lowstate", LowState_)
            self._eklem_abone.Init(self._eklem_geldi, 0)

    def _eklem_geldi(self, m) -> None:
        """LowState'te zaman damgası yok, yalnızca birimi belgelenmemiş 'tick' var. Varış anı
        kullanılır; tick ilerlemiyorsa mesaj yeni sayılmaz."""
        try:
            with self._kilit:
                if m.tick == self._son_tik:
                    self.atilan["eklem: tick ilerlemiyor"] += 1
                    return
                self._son_tik = m.tick
                self._olcum = (tuple(float(m.motor_state[i].q) for i in range(29)), self._saat())
        except Exception as h:      # noqa: BLE001
            self.atilan[f"eklem: {type(h).__name__}"] += 1

    def _eklem_olcumu(self):
        with self._kilit:
            o = self._olcum
        if o is None:
            return None, None
        return {ad: math.degrees(o[0][G1_EKLEMLER[ad]]) for ad in self._kollar}, o[1]

    # ---- komut --------------------------------------------------------------
    def uygula(self, vx: float, vy: float, wz: float, eklemler: dict) -> None:
        self._acik_mi()
        for ad, derece in eklemler.items():
            if ad not in G1_EKLEMLER:
                raise BaglantiHatasi(f"G1'de '{str(ad)[:40]}' adlı eklem yok")
            if not self._kollar:
                raise BaglantiHatasi("Kol sürme kapalı. Açmak için kol_serbestlik=23 ya da 29 verin")
            if ad not in self._kollar:
                raise BaglantiHatasi(f"'{ad}' bu bağlantıyla sürülemez: yalnızca kol eklemleri; "
                                     "bacak ve bel dengeyi robotun kendi denetimine bırakır")
            if not math.isfinite(derece):
                raise BaglantiHatasi(f"'{ad}' hedefi sayı değil")
        self._kod("Hız komutu", self._istemci.SetVelocity(float(vx), float(vy), float(wz), self._sure))
        if eklemler or self._hedef is not None:
            self._kol_gonder(eklemler)

    def dur(self) -> None:
        """StopMove ile aynı istek: hız sıfır, robot dengede kalır. Kollar son hedefinde tutulur."""
        if self._kapandi:
            return
        try:
            self._kod("Durdurma", self._dur_istemci.SetVelocity(0.0, 0.0, 0.0))
        finally:
            if self._hedef is not None:
                self._kol_gonder({})

    def _kol_gonder(self, eklemler: dict, agirlik: float = 1.0) -> None:
        with self._kol_kilidi:
            if self._hedef is None:
                # arm_sdk ağırlığı bütün kol ve bel eklemlerini birden devralır. Komut
                # verilmeyenler boşta kalmasın diye hepsi şu anki açısında tutulur.
                with self._kilit:
                    o = self._olcum
                if o is None or self._saat() - o[1] > 0.5:
                    raise BaglantiHatasi("Eklem açıları okunamıyor, kollar devralınmadı")
                self._hedef = {i: o[0][i] for i in (*_BEL, *range(15, 29))}
            for ad, derece in eklemler.items():
                self._hedef[G1_EKLEMLER[ad]] = math.radians(derece)
            m = self._kol_mesaji
            m.motor_cmd[_AGIRLIK].q = float(agirlik)
            for i, q in self._hedef.items():
                c = m.motor_cmd[i]
                c.q, c.dq, c.tau, c.kp, c.kd = q, 0.0, 0.0, _KP, _KD
            m.crc = self._crc.Crc(m)
            if not self._kol_yayin.Write(m):
                raise BaglantiHatasi("Kol komutu gönderilemedi")

    def kol_birak(self, sure: float = 2.0) -> None:
        """Kolları robotun kendi denetimine yavaşça geri verir. Bundan sonra kolların nereye
        gideceğine robot karar verir; eklem sınırı artık UYGULANAMAZ."""
        if self._hedef is None:
            return
        n = max(1, round(sure / 0.02))
        for i in range(1, n + 1):
            self._kol_gonder({}, 1.0 - i / n)
            time.sleep(sure / n)
        self._hedef = None

    def kapat(self) -> None:
        if self._kapandi:
            return
        try:
            try:
                self.dur()
            finally:
                self.kol_birak()
        finally:
            super().kapat()
            for k in (self._eklem_abone, self._kol_yayin):
                if k is not None:
                    k.Close()


class UnitreeGo2(_UnitreeBaglantisi):
    """Go2 (SDK erişimi olan sürüm). Eklem sürülmez.

    hiz_ekseni zorunlu: Go2 durum mesajındaki hızın hangi eksende olduğunu resmi
    kaynakta bulamadık, tahmin de etmiyoruz.
    """
    KONUM_KONUSU = "rt/sportmodestate"

    def _kur(self, kanal, rpc_suresi):
        from unitree_sdk2py.go2.sport.sport_client import SportClient
        # Durdurma ayrı istemciden gider: hız isteği yanıt beklerken "dur" onu beklemesin.
        self._istemci, self._dur_istemci = SportClient(), SportClient()
        for i in (self._istemci, self._dur_istemci):
            i.SetTimeout(rpc_suresi)
            i.Init()

    def uygula(self, vx: float, vy: float, wz: float, eklemler: dict) -> None:
        self._acik_mi()
        if eklemler:
            raise BaglantiHatasi("Go2 bağlantısı eklem süremez")
        if vx == 0 and vy == 0 and wz == 0:
            self.dur()
            return
        # Move yanıt beklemez: 0 kodu yalnızca "gönderildi" demektir, "robot aldı" değil.
        self._kod("Hız komutu", self._istemci.Move(float(vx), float(vy), float(wz)))

    def dur(self) -> None:
        if not self._kapandi:
            self._kod("Durdurma", self._dur_istemci.StopMove())
