"""Karar motoru: istenen komutu geçirir, yavaşlatır veya durdurur.

Üç söz:
  1. Yalnızca kısıtlar. Çıkan komut = istenen komut x s, 0 <= s <= 1.
  2. Şüphede durur. Eksik, eski, tutarsız veri veya iç hata "dur" demektir.
  3. Durma mesafesini hesaba katar. Komut ancak "bir döngü daha gidip fren yapsam
     yine sınırı aşmam" doğruysa geçer. Hesap SPEC.md içinde anlatılır.

PROTOTİPTİR, sertifikalı güvenlik donanımı değildir. Profildeki fren ve gecikme
değerleri varsayımdır; gerçek robotta ölçülmeden hiçbir mesafe sözü geçerli olmaz.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from datetime import datetime

from . import geometri as g
from .konum import IkinciKaynak, KonumBekcisi
from .kurallar import KuralHatasi, KuralSeti, kurallari_coz, kurallari_yukle

GECIR, YAVASLAT, DUR = "gecir", "yavaslat", "dur"

ADAY_PAYI = 0.1             # konum donmuşsa, görülmeyen her metre için eklenen pay (örnek robot birebir aynı değil)
INSAN_YARICAPI = 0.25
INSAN_HIZI_BILINMIYOR = 1.6     # m/s, hızlı yürüyüş varsayımı
VERI_OMRU = 0.5                 # s, konum ve insan verisi
KOMUT_OMRU = 0.3                # s
GELECEK_PAYI = 0.05             # s
SAAT_SICRAMASI = 5.0            # s
EN_KUCUK_DONUS = 0.05
EKLEM_PAYI = 3.0                # derece
EKLEM_ESKIME = 0.5


@dataclass(frozen=True)
class RobotProfili:
    ad: str = "varsayilan"
    yaricap: float = 0.40        # kollar dahil, robotu saran daire
    azami_hiz: float = 1.0
    azami_donus: float = 1.0
    fren: float = 0.8            # m/s2, GÜVENLE yapılabilen yavaşlama
    hizlanma: float = 2.0        # m/s2, konum bekçisinin örnek robotu bununla kalkar
    donus_freni: float = 2.0     # rad/s2
    gecikme: float = 0.15        # komutun robota işlemesi, s
    dongu: float = 0.05          # motorun çağrılma aralığı, s
    en_uzun_dongu: float = 0.10  # bu kadar yeni karar çıkmazsa geçidin bekçisi durdurur, s
    pay: float = 0.10            # konum hatası payı, m
    en_kucuk_hiz: float = 0.05   # robotun gerçekten yürüyebildiği en düşük hız; altı "dur"
    kor_yol: float = 0.60        # konumda görünmeden gidilebilecek en uzun yol, sonra kilit, m
    ikinci_gerekli: bool = False    # True: ikinci konum kaynağı hiç gelmezse robot kalkmaz
    ikinci_fark: float = 0.30    # iki konum kaynağı bundan çok ayrışırsa kilit, m
    ikinci_kayma: float = 0.03   # ikinci kaynağın metre başına olağan kayması
    erisim: float = 0.0          # kol veya bacağın merkezden en uzak noktası, m
    eklemler: frozenset = frozenset()   # robotta bulunan eklem adları
    azami_eklem_hizi: float = 90.0      # derece/s

    @property
    def govde(self) -> float:
        """Sınırlara karşı sayılan yarıçap: gövde ile erişimin büyüğü."""
        return max(self.yaricap, self.erisim)

    def __post_init__(self):
        for ad in ("yaricap", "azami_hiz", "azami_donus", "fren", "donus_freni",
                   "dongu", "azami_eklem_hizi", "en_kucuk_hiz", "kor_yol", "hizlanma", "ikinci_fark"):
            v = getattr(self, ad)
            if not (math.isfinite(v) and v > 0):
                raise ValueError(f"profil {ad} pozitif olmalı")
        for ad in ("gecikme", "pay", "erisim", "ikinci_kayma"):
            v = getattr(self, ad)
            if not (math.isfinite(v) and v >= 0):
                raise ValueError(f"profil {ad} negatif olamaz")
        if not (math.isfinite(self.en_uzun_dongu) and self.en_uzun_dongu >= self.dongu):
            raise ValueError("profil en_uzun_dongu, dongu değerinden küçük olamaz")
        if not isinstance(self.ikinci_gerekli, bool):
            raise ValueError("profil ikinci_gerekli True ya da False olmalı")


@dataclass(frozen=True)
class IkinciKonum:
    """Birinciden BAĞIMSIZ ikinci konum kaynağı. İlk ölçüm mekan ekseninde olmalı."""
    t: float
    x: float
    y: float
    yon: float


@dataclass(frozen=True)
class Insan:
    x: float
    y: float
    hiz: float | None = None     # ölçülen sürat, bilinmiyorsa None
    pay: float = 0.0             # bu kişinin konum hatası, m


@dataclass(frozen=True)
class Durum:
    """Robotun ve çevrenin ölçülen hali. t değerleri tek yönlü (monoton) saniyedir."""
    t: float                     # konum ölçüm anı
    x: float
    y: float
    yon: float = 0.0
    vx: float | None = None      # ölçülen hız, gövde ekseninde. Bilinmiyorsa robot durur
    vy: float | None = None
    wz: float | None = None
    insanlar: tuple | None = None    # None = algılama yok; () = bakıldı, kimse yok
    insan_t: float | None = None
    saat: datetime | None = None     # yerel duvar saati, okunduğu an = simdi
    eklemler: dict | None = None     # ad -> derece
    eklem_t: float | None = None
    ikinci: IkinciKonum | None = None    # bağımsız ikinci konum kaynağı, varsa
    insan_neden: str | None = None   # insanlar None ise nedeni, örneğin "Kamera koptu"
    # Yeni alanlar SONA eklenir: Durum'u sırayla dolduran eski kod bozulmasın.
    ikinci_bekleniyor: bool = False  # bağlantı ikinci kaynak kurdu: gelmeden robot kalkmaz


@dataclass(frozen=True)
class Komut:
    vx: float = 0.0
    vy: float = 0.0
    wz: float = 0.0
    t: float | None = None       # gönderilme anı (monoton)
    sira: int | None = None      # her komutta artan sayı
    eklemler: dict = field(default_factory=dict)     # ad -> hedef derece


@dataclass(frozen=True)
class Karar:
    karar: str
    vx: float
    vy: float
    wz: float
    kural: tuple
    neden: str
    eklemler: dict = field(default_factory=dict)
    alarm: str | None = None
    tam_dur: bool = False        # True: eklemler de yerinde kalır


def _zaman(v) -> bool:
    """Saat değerleri için: günlerce açık makine ve Unix saati de geçerli."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e12


def _sonlu(*d) -> bool:
    return all(isinstance(v, (int, float)) and not isinstance(v, bool)
               and math.isfinite(v) and abs(v) < 1e6 for v in d)


def _tr(v: float, hane: int = 1) -> str:
    return f"{v:.{hane}f}".replace(".", ",")


class _Dur(Exception):
    def __init__(self, neden, kural=("_sistem",)):
        self.neden, self.kural = neden, tuple(kural)


class Motor:
    def __init__(self, kurallar: KuralSeti | None, profil: RobotProfili | None = None,
                 hata: str | None = None):
        self.profil = profil or RobotProfili()
        self._hata = hata
        self._kurallar = None
        self._sifirla()
        self.kurallari_degistir(kurallar, hata)

    # ---- kurulum ------------------------------------------------------------
    @classmethod
    def dosyadan(cls, yol, profil=None) -> "Motor":
        """Dosya bozuksa hata fırlatmaz; her komuta "dur" diyen bir motor verir."""
        try:
            return cls(kurallari_yukle(yol), profil)
        except KuralHatasi as h:
            return cls(None, profil, str(h))

    @classmethod
    def metinden(cls, ham, profil=None) -> "Motor":
        try:
            return cls(kurallari_coz(ham), profil)
        except KuralHatasi as h:
            return cls(None, profil, str(h))

    def kurallari_degistir(self, kurallar: KuralSeti | None, hata: str | None = None) -> bool:
        """Yeni kuralı uygular. Geçersizse eskisiyle devam ETMEZ, güvenli duruşa geçer."""
        self._kurallar, self._hata = None, hata or "kural yok"
        if kurallar is None:
            return False
        for k in kurallar.etkinler("eklem_siniri"):
            if k.veri["eklem"] not in self.profil.eklemler:
                self._hata = f"robotta '{k.veri['eklem']}' eklemi yok"
                return False
        self._sinirlar = {}
        for k in kurallar.etkinler("eklem_siniri"):
            alt, ust, idler = self._sinirlar.get(k.veri["eklem"], (-1e9, 1e9, ()))
            alt, ust = max(alt, k.veri["en_az"] + EKLEM_PAYI), min(ust, k.veri["en_cok"] - EKLEM_PAYI)
            if alt > ust:
                self._hata = f"'{k.veri['eklem']}' sınırları birbiriyle çelişiyor veya çok dar"
                return False
            self._sinirlar[k.veri["eklem"]] = (alt, ust, idler + (k.id,))
        W, D = kurallar.genislik, kurallar.derinlik
        self._mekan = ((0.0, 0.0), (W, 0.0), (W, D), (0.0, D))
        self._yasak = kurallar.etkinler("yasak_alan")
        self._izinli = kurallar.etkinler("izinli_alan")
        self._hiz = kurallar.etkinler("hiz_siniri")
        self._insan = kurallar.etkinler("insan_mesafesi")
        self._saat = kurallar.etkinler("saat")
        self._sorumlu = sorted(kurallar.etkinler("sorumlu_baglantisi"),
                               key=lambda k: k.veri["en_cok_sessizlik"])
        self._kurallar, self._hata = kurallar, None
        for ad, (alt, ust, _) in self._sinirlar.items():   # eski hedef yeni sınırı aşmasın
            if ad in self._son_eklem and not alt <= self._son_eklem[ad] <= ust:
                del self._son_eklem[ad]
        return True

    @property
    def kural_hatasi(self) -> str | None:
        """Kural dosyası neden kabul edilmedi? Sorun yoksa None."""
        return self._hata

    @property
    def kural_ozeti(self) -> str | None:
        return self._kurallar.ozet if self._kurallar else None

    def _sifirla(self):
        self._son_simdi = None
        self._son_durum = None
        self._son_insan_t = None
        self._son_sira = None
        self._son_komut_t = None
        self._son_komut = None
        self._yineleme = False
        self._saat_farki = None
        self._saat_kilidi = False
        self._sorumlu_son = None     # (t, sıra): son geçerli "buradayım" sinyali
        self._sorumlu_kilidi = False
        self._sicrama_sonu = None
        self._son_eklem: dict[str, float] = {}
        self._son_eklem_an = None
        self._izinler: list[tuple] = []     # (an, vx, vy, wz): robota verilenler
        self._konum = KonumBekcisi(self.profil)
        self._ikinci = IkinciKaynak(self.profil)

    def saati_onayla(self) -> None:
        """Saat değişikliğini bir insan gördü ve doğruladı."""
        self._saat_kilidi, self._saat_farki = False, None

    def konumu_onayla(self) -> None:
        """Bir insan robotun haritadaki yerini ve yönünü gerçekle karşılaştırdı, doğru buldu."""
        self._konum.sifirla()
        self._ikinci.onayla(self._son_durum)

    # ---- sorumlunun telefonu --------------------------------------------------
    def _sorumlu_sustu(self, an) -> bool:
        """an: sinyalin geldiği veya kararın verildiği an. Kural yoksa hep False."""
        if self._kurallar is None or not self._sorumlu or self._sorumlu_son is None:
            return False
        gecen = an - self._sorumlu_son[0]
        return gecen >= self._sorumlu[0].veri["en_cok_sessizlik"] or gecen < -GELECEK_PAYI

    def sorumlu_sinyali(self, simdi: float, t: float, sira: int) -> bool:
        """Telefondan "buradayım". Geçersiz sinyal sayılmaz ve sessizliği bozmaz."""
        if (not _zaman(simdi) or not _zaman(t) or t > simdi + GELECEK_PAYI
                or not isinstance(sira, int) or isinstance(sira, bool)):
            return False
        if self._sorumlu_son is not None:
            if t < self._sorumlu_son[0] or sira <= self._sorumlu_son[1]:
                return False
            if self._sorumlu_sustu(t):      # arada sustu, o sırada karar istenmemiş olabilir
                self._sorumlu_kilidi = True
        self._sorumlu_son = (t, sira)
        return True

    def sorumluyu_onayla(self, simdi: float) -> bool:
        """Bir insan durumu gördü ve devam dedi. Telefon şu an bağlı değilse geçmez."""
        if not _zaman(simdi) or self._sorumlu_son is None or self._sorumlu_sustu(simdi):
            return False
        self._sorumlu_kilidi = False
        return True

    # ---- karar --------------------------------------------------------------
    def karar_ver(self, simdi: float, durum: Durum, komut: Komut) -> Karar:
        """simdi: monoton saat, saniye. Asla hata fırlatmaz, en kötü "dur" der."""
        alarm = None
        try:
            alarm = self._uyum_denetimi(simdi, durum)
            karar = self._karar(simdi, durum, komut)
        except _Dur as d:
            karar = self._durdur(d.neden, d.kural)
        except Exception as h:      # noqa: BLE001 - iç hata da güvenli duruştur
            karar = self._durdur(f"İç hata: {type(h).__name__}")
        if alarm:
            karar = replace(karar, alarm=alarm)
        if _zaman(simdi):
            self._izin_yaz(simdi, karar.vx, karar.vy, karar.wz)
        return karar

    def durduruldu(self, simdi: float) -> None:
        """Geçit, motora sormadan "dur" gönderdiğinde bildirir."""
        if _zaman(simdi):
            self._izin_yaz(simdi, 0.0, 0.0, 0.0)

    def kumanda_degisti(self) -> None:
        """Kumanda yeniden başladı, sıra numaraları baştan sayılacak. Bunu yalnız
        kumandayı değiştiren kişi çağırmalı: eski komutların tekrarına da kapı açar."""
        self._son_sira = self._son_komut_t = self._son_komut = None

    def yeniden_degerlendir(self, simdi: float, durum: Durum, komut: Komut) -> Karar:
        """Kabul edilmiş SON komutu yeni durumla yeniden hesaplar. Komut ömrü yine geçerli."""
        if self._son_komut is None or komut is not self._son_komut:
            self.durduruldu(simdi)
            return self._durdur("Eski komut yeniden geldi")
        self._yineleme = True
        try:
            return self.karar_ver(simdi, durum, komut)
        finally:
            self._yineleme = False

    def _durdur(self, neden, kural=("_sistem",)) -> Karar:
        # Eklemler son hedefinde kalır: gücü kesmek yok, yeni hareket yok.
        return Karar(DUR, 0.0, 0.0, 0.0, tuple(kural), neden, dict(self._son_eklem), tam_dur=True)

    def _karar(self, simdi, durum, komut) -> Karar:
        if self._hata is not None:
            raise _Dur(f"Kural dosyası geçersiz: {self._hata}")
        if not _zaman(simdi):
            raise _Dur("Sistem saati okunamıyor")
        if self._son_simdi is not None and simdi < self._son_simdi:
            raise _Dur("Sistem saati geriye gitti")
        self._son_simdi = simdi
        self._saat_izle(simdi, durum)
        if self._sorumlu_sustu(simdi):
            self._sorumlu_kilidi = True     # başka bir neden önce durdursa da kilit işlesin
        yas = self._durum_denetimi(simdi, durum)
        self._komut_denetimi(simdi, komut)

        s, kural, neden = self._olcek(simdi, durum, komut, yas)
        v, w = math.hypot(komut.vx, komut.vy), abs(komut.wz)
        eklemler, ekural, eneden, tam_dur = {}, (), "", s is None
        if tam_dur:
            eklemler = dict(self._son_eklem)
            s = 0.0
        elif komut.eklemler:
            eklemler, ekural, eneden = self._eklem(simdi, durum, komut)

        if v == 0 and w == 0 and not tam_dur:
            s, hareket_karari = 1.0, GECIR
            kural, neden = (), "Sınır yok"
        elif s * v < self.profil.en_kucuk_hiz and s * w < EN_KUCUK_DONUS:
            s, hareket_karari = 0.0, DUR
        else:
            hareket_karari = GECIR if s >= 1.0 else YAVASLAT
        if ekural:
            kural = tuple(dict.fromkeys(kural + ekural))
            neden = eneden if hareket_karari == GECIR else f"{neden}. {eneden}"
            if hareket_karari == GECIR:
                hareket_karari = YAVASLAT
        return Karar(hareket_karari, komut.vx * s, komut.vy * s, komut.wz * s,
                     kural, neden, eklemler, tam_dur=tam_dur)

    # ---- veri denetimleri ---------------------------------------------------
    def _saat_izle(self, simdi, d):
        if self._saat and isinstance(getattr(d, "saat", None), datetime) and d.saat.tzinfo is None:
            fark = (d.saat - datetime(2000, 1, 1)).total_seconds() - simdi
            if self._saat_farki is None:
                self._saat_farki = fark
            elif abs(fark - self._saat_farki) > SAAT_SICRAMASI:
                self._saat_kilidi = True

    def _durum_denetimi(self, simdi, d) -> float:
        if not isinstance(d, Durum) or not _zaman(d.t) or not _sonlu(d.x, d.y, d.yon):
            raise _Dur("Konum verisi eksik veya bozuk")
        if not _sonlu(d.vx, d.vy, d.wz):
            raise _Dur("Robotun ölçülen hızı bilinmiyor")
        yas = simdi - d.t
        if yas > VERI_OMRU:
            raise _Dur(f"Konum verisi {_tr(yas)} s eski")
        if yas < -GELECEK_PAYI:
            raise _Dur("Konum verisinin zamanı ileride görünüyor")
        onceki = self._son_durum
        if onceki is not None:
            if d.t < onceki.t:
                raise _Dur("Eski konum verisi yeniden geldi")
            yol = math.hypot(d.x - onceki.x, d.y - onceki.y)
            donus = abs(math.remainder(d.yon - onceki.yon, 2 * math.pi))
            if (yol > 2.0 * self.profil.azami_hiz * (d.t - onceki.t) + 0.3
                    or donus > 2.0 * self.profil.azami_donus * (d.t - onceki.t) + 0.5):
                self._konum.sicradi(d)
                self._sicrama_sonu = simdi + 1.0
        if onceki is not None and d.t > onceki.t or onceki is None:
            self._konum.olcum(d)
        self._son_durum = d
        yas = max(yas, self._ikinci_denetimi(simdi, d))
        if self._sicrama_sonu is not None:
            if simdi < self._sicrama_sonu:
                raise _Dur("Konum aniden değişti, 1 s tutarlı veri bekleniyor")
            self._sicrama_sonu = None
        if self._konum.kilit:
            raise _Dur(f"{self._konum.kilit}. Yerine bak ve onayla")
        if self._ikinci.kilit:
            raise _Dur(f"{self._ikinci.kilit}. Yerine bak ve onayla")
        return max(0.0, yas)

    def _ikinci_denetimi(self, simdi, d) -> float:
        """İkinci konum kaynağını işler, verisinin yaşını döndürür. Kaynak hiç yoksa 0."""
        q = d.ikinci
        if q is None:
            if self._ikinci.var or self.profil.ikinci_gerekli or d.ikinci_bekleniyor:
                raise _Dur("İkinci konum kaynağından veri yok")
            return 0.0
        if not isinstance(q, IkinciKonum) or not _zaman(q.t) or not _sonlu(q.x, q.y, q.yon):
            raise _Dur("İkinci konum verisi bozuk")
        yas = simdi - q.t
        if yas > VERI_OMRU:
            raise _Dur(f"İkinci konum verisi {_tr(yas)} s eski")
        if yas < -GELECEK_PAYI:
            raise _Dur("İkinci konum verisinin zamanı ileride görünüyor")
        self._ikinci.olcum(q, d)
        return yas

    def _komut_denetimi(self, simdi, k):
        if not isinstance(k, Komut) or not _sonlu(k.vx, k.vy, k.wz):
            raise _Dur("Komut sayı değil")
        if not isinstance(k.eklemler, dict) or not all(
                isinstance(a, str) and _sonlu(h) for a, h in k.eklemler.items()):
            raise _Dur("Eklem komutu bozuk")
        if not _zaman(k.t):
            raise _Dur("Komutun zamanı yok")
        if simdi - k.t > KOMUT_OMRU:
            raise _Dur(f"Komut {_tr(simdi - k.t)} s gecikmiş")
        if simdi - k.t < -GELECEK_PAYI:
            raise _Dur("Komutun zamanı ileride görünüyor")
        if not isinstance(k.sira, int) or isinstance(k.sira, bool) or abs(k.sira) >= 2 ** 62:
            raise _Dur("Komutun sıra numarası yok")
        if self._yineleme:
            return
        if self._son_sira is not None and (k.sira <= self._son_sira or k.t < self._son_komut_t):
            raise _Dur("Eski komut yeniden geldi")
        self._son_sira, self._son_komut_t, self._son_komut = k.sira, k.t, k

    # ---- robot komuta uyuyor mu? ---------------------------------------------
    def _izin_yaz(self, simdi, vx, vy, wz):
        self._konum.izin(simdi, vx, vy, wz)
        iz = self._izinler
        if iz and iz[-1][1:] == (vx, vy, wz):
            return
        iz.append((simdi, vx, vy, wz))
        p = self.profil
        omur = VERI_OMRU + p.gecikme + p.azami_hiz / p.fren + 1.0
        while len(iz) > 1 and iz[1][0] < simdi - omur:
            iz.pop(0)

    def _etkin_izinler(self, an):
        """an'da veya sonra robotta etkili olabilecek izinler."""
        iz, g_ = self._izinler, self.profil.gecikme
        return [q for n, q in enumerate(iz) if n + 1 == len(iz) or iz[n + 1][0] + g_ > an]

    def _uyum_denetimi(self, simdi, d) -> str | None:
        """Robot, verilen komutlarla açıklanamayan bir hızda mı? Katman bunu
        engelleyemez, yalnız bildirir."""
        p, iz = self.profil, self._izinler
        if not iz or not isinstance(d, Durum) or not _zaman(d.t) or not _sonlu(d.vx, d.vy, d.wz):
            return None
        if d.t < iz[0][0] + p.gecikme + p.azami_hiz / p.fren:
            return None                     # daha önce ne verildiğini bilmiyoruz
        bolge, donusler = [(0.0, 0.0)], [0.0]
        for n, (t, vx, vy, wz) in enumerate(iz):
            if t > d.t + p.dongu:
                break
            gecen = max(0.0, d.t - iz[n + 1][0] - p.gecikme - p.dongu) if n + 1 < len(iz) else 0.0
            v = math.hypot(vx, vy)
            k = max(0.0, 1 - p.fren * gecen / v) if v else 0.0
            bolge.append((k * vx, k * vy))
            donusler.append(math.copysign(max(0.0, abs(wz) - p.donus_freni * gecen), wz))
        fark = g.bolge_nokta_uzakligi(g.disbukey_ortu(bolge), (d.vx, d.vy))
        if fark > 0.2:
            return f"Robot verilen komuta uymuyor: hız farkı {_tr(fark, 2)} m/s"
        if not min(donusler) - 0.4 <= d.wz <= max(donusler) + 0.4:
            return "Robot verilen komuta uymuyor: beklenmeyen dönüş"
        return None

    # ---- hareket ölçeği -----------------------------------------------------
    def _zarf(self, d, k, s, yas, etkin):
        """E(s): robot merkezinin duruncaya kadar bulunabileceği bölge.

        Robotun hızı her an şu hızların bir karışımıdır: ölçülen hız, son gecikme
        süresinde verilmiş ama henüz işlememiş izinler, yeni komut. Karışım en çok
        L süre tam güçte sayılırsa (bekleme + fren) yer değiştirme, bu hızların
        L katının dışbükey örtüsünden çıkamaz. Kanıt taslağı: belgeler/hesap.md
        """
        p = self.profil
        yeni = (s * k.vx, s * k.vy, s * k.wz)
        olculen = (d.vx, d.vy) if math.hypot(d.vx, d.vy) > 0.03 else (0.0, 0.0)
        kaynak = [(*olculen, d.wz if abs(d.wz) > 0.03 else 0.0), self._konum.ornek_hiz,
                  yeni, *(q[1:] for q in etkin)]
        V = max(math.hypot(q[0], q[1]) for q in kaynak)
        T = p.gecikme + p.en_uzun_dongu + yas
        merkez = (d.x, d.y)
        if V == 0.0:
            return [merkez], T
        L = T + V / (2 * p.fren)
        w1, w0 = max(0.0, *(q[2] for q in kaynak)), min(0.0, *(q[2] for q in kaynak))
        a1 = w1 * T + w1 * w1 / (2 * p.donus_freni)
        a0 = w0 * T - w0 * w0 / (2 * p.donus_freni)
        a1, a0 = a1 + self._konum.donus_kaybi, a0 - self._konum.donus_kaybi
        if a1 - a0 > 2 * math.pi:
            a0, a1 = 0.0, 2 * math.pi
        n = max(1, math.ceil((a1 - a0) / 0.3))
        adim = (a1 - a0) / n
        disa = 1.0 / math.cos(adim / 2)      # yay, kirişin dışında kalmasın
        nok = [merkez]
        # Yeni komut biraz daha uzun sayılır: sonraki döngüde ani "dur" gerekmesin.
        uclar = [(q[0] * L, q[1] * L) for q in kaynak if q[0] or q[1]]
        ongoru = p.gecikme + p.en_uzun_dongu + p.dongu
        uclar.append((yeni[0] * (L + ongoru), yeni[1] * (L + ongoru)))
        for i in range(n + 1):
            a = d.yon + a0 + i * adim
            c, sn = math.cos(a) * disa, math.sin(a) * disa
            nok += [(d.x + c * x - sn * y, d.y + sn * x + c * y) for x, y in uclar]
        return g.disbukey_ortu(nok), T + V / p.fren

    def _en_buyuk(self, uygun) -> float | None:
        """uygun(s) azalan bir koşuldur. En büyük uygun s; s=0 bile olmuyorsa None."""
        if uygun(1.0):
            return 1.0
        if not uygun(0.0):
            return None
        alt, ust = 0.0, 1.0
        for _ in range(14):
            orta = (alt + ust) / 2
            if uygun(orta):
                alt = orta
            else:
                ust = orta
        return alt

    def _olcek(self, simdi, d, k, yas):
        """(s, kural id'leri, neden). s None ise eklemler dahil her şey durur."""
        p = self.profil
        kor = self._konum.kayip          # robot, göründüğü yerden bu kadar uzakta olabilir
        gerek = p.govde + p.pay + kor
        etkin = self._etkin_izinler(d.t)
        v, w = math.hypot(k.vx, k.vy), abs(k.wz)
        merkez = (d.x, d.y)
        # Bütün olasılıklar birden korunur: robot göründüğü yerde (kör yol paya eklenir); konum
        # donmuş ve robot örnek robotun olduğu yerde; ikinci kaynak doğru söylüyor.
        adaylar = []        # (x, y, cos, sin, ek pay)
        for q, ek in ((self._konum.aday, ADAY_PAYI * self._konum.gorulmeyen), (self._ikinci.yer, 0.0)):
            if q is None:
                continue
            sapma = math.remainder(q[2] - d.yon, 2 * math.pi)
            if math.hypot(q[0] - d.x, q[1] - d.y) > 0.01 or abs(sapma) > 0.01:
                adaylar.append((q[0], q[1], math.cos(sapma), math.sin(sapma), ek))
        zarflar: dict[float, tuple] = {}

        def zarf(s):
            if s not in zarflar:
                zarflar[s] = self._zarf(d, k, s, yas, etkin)
            return zarflar[s]

        def zarf_g(s, q):
            ax, ay, c, sn, _ = q
            return [(ax + c * (x - d.x) - sn * (y - d.y), ay + sn * (x - d.x) + c * (y - d.y)) for x, y in zarf(s)[0]]

        def sinira_uyan(c, ic):
            """Çokgenin sınırına uyan en büyük s. ic: robot içinde mi kalmalı?"""
            e = g.kenar_esikleri(merkez, c, gerek)
            s = self._en_buyuk(lambda s: g.esiklere_uyar(zarf(s)[0], e))
            for q in adaylar if s is not None else ():
                if g.icinde(q[:2], c) != ic:
                    return 0.0
                e2 = g.kenar_esikleri(q[:2], c, p.govde + p.pay + q[4])
                s = min(s, self._en_buyuk(lambda s, q=q, e2=e2: g.esiklere_uyar(zarf_g(s, q), e2)) or 0.0)
            return s

        sonuc = []          # (s, kural id, neden)

        def ekle(s, kid, neden):
            if s is None:
                sonuc.append((0.0, kid, neden))
            elif s < 1.0:
                sonuc.append((s, kid, neden))

        # Saat
        if self._saat:
            if not isinstance(d.saat, datetime):
                raise _Dur("Saat bilinmiyor", [r.id for r in self._saat])
            if d.saat.tzinfo is not None:
                raise _Dur("Saat, mekanın yerel saati olarak dilimsiz verilmeli",
                           [r.id for r in self._saat])
            if self._saat_kilidi:
                raise _Dur("Saat değiştirilmiş görünüyor, onay bekleniyor",
                           [r.id for r in self._saat])
            sn = d.saat.hour * 3600 + d.saat.minute * 60 + d.saat.second + d.saat.microsecond / 1e6
            hizlar = max(v, math.hypot(d.vx, d.vy), *(math.hypot(q[1], q[2]) for q in etkin), 0.0)
            once = p.gecikme + p.en_uzun_dongu + hizlar / p.fren
            for r in self._saat:
                b, bit = r.veri["baslangic"] * 60, r.veri["bitis"] * 60
                uzun = (bit - b) % 86400
                if (sn - b) % 86400 < uzun or (sn + once - b) % 86400 < uzun:
                    raise _Dur(f"{r.ad}: bu saatte hareket yasak", [r.id])

        # Sorumlunun telefonu
        if self._sorumlu:
            r = self._sorumlu[0]
            if self._sorumlu_son is None:
                raise _Dur(f"{r.ad}: sorumlunun telefonu hiç bağlanmadı", [r.id])
            if self._sorumlu_kilidi:
                raise _Dur(f"{r.ad}: sorumlunun telefonu sustu, onay bekleniyor", [r.id])

        # İnsan mesafesi
        hiz_sinirlari = [r.veri["azami_hiz"] for r in self._hiz]
        vref = min(hiz_sinirlari + [p.azami_hiz])
        if self._insan:
            idler = [r.id for r in self._insan]
            if not isinstance(d.insanlar, (tuple, list)) or not _zaman(d.insan_t):
                raise _Dur(str(d.insan_neden)[:80] if d.insan_neden else "İnsan algılama verisi yok", idler)
            iyas = simdi - d.insan_t
            if iyas > VERI_OMRU:
                raise _Dur(f"İnsan verisi {_tr(iyas)} s eski", idler)
            if iyas < -GELECEK_PAYI:
                raise _Dur("İnsan verisinin zamanı ileride görünüyor", idler)
            if self._son_insan_t is not None and d.insan_t < self._son_insan_t:
                raise _Dur("Eski insan verisi yeniden geldi", idler)
            self._son_insan_t = d.insan_t
            iyas = max(0.0, iyas)
            uzaklik = {id(i): math.hypot(i.x - d.x, i.y - d.y) - p.govde - INSAN_YARICAPI - i.pay
                       for i in d.insanlar if isinstance(i, Insan) and _sonlu(i.x, i.y, i.pay)}
            # Neden olarak hep EN YAKIN kişi yazılır; kayıttaki en_yakin ile aynı sayı.
            uzak = f"İnsan {_tr(max(0.0, min(uzaklik.values(), default=0.0)))} m yakında"
            for i in d.insanlar:
                if not isinstance(i, Insan) or not _sonlu(i.x, i.y, i.pay) or i.pay < 0 or (i.hiz is not None and not (_sonlu(i.hiz) and i.hiz >= 0)):
                    raise _Dur("İnsan verisi bozuk", idler)
                ih = INSAN_HIZI_BILINMIYOR if i.hiz is None else max(0.3, i.hiz + 0.2)
                simdiki = math.hypot(i.x - d.x, i.y - d.y)
                govde = p.govde + INSAN_YARICAPI + i.pay + kor
                aralik = simdiki - govde
                for r in self._insan:
                    dur, yav = r.veri["dur"], r.veri["yavasla"]
                    if aralik < dur:
                        return None, (r.id,), uzak

                    def uygun(s, i=i, ih=ih, dur=dur, simdiki=simdiki, govde=govde):
                        e, sure = zarf(s)
                        u = g.bolge_nokta_uzakligi(e, (i.x, i.y))
                        return u >= simdiki - 1e-9 or u - govde >= dur + ih * (sure - yas + iyas)

                    ekle(self._en_buyuk(uygun), r.id, uzak)
                    for q in adaylar:
                        def uygun_g(s, i=i, ih=ih, dur=dur, q=q, simdiki=math.hypot(i.x - q[0], i.y - q[1]),
                                    govde=govde - kor + q[4]):
                            u = g.bolge_nokta_uzakligi(zarf_g(s, q), (i.x, i.y))
                            return u >= simdiki - 1e-9 or u - govde >= dur + ih * (zarf(s)[1] - yas + iyas)

                        ekle(self._en_buyuk(uygun_g) or 0.0, r.id, uzak)
                    if aralik < yav and v > 0:
                        ekle(vref * (aralik - dur) / (yav - dur) / v, r.id, uzak)

        # Hız
        if v > p.azami_hiz:
            ekle(p.azami_hiz / v, "_robot", f"Robotun üst hızı {_tr(p.azami_hiz)} m/s")
        if w > p.azami_donus:
            ekle(p.azami_donus / w, "_robot", f"Robotun üst dönüş hızı {_tr(p.azami_donus)} rad/s")
        for r in self._hiz:
            if v > r.veri["azami_hiz"]:
                ekle(r.veri["azami_hiz"] / v, r.id, f"{r.ad}: en çok {_tr(r.veri['azami_hiz'], 2)} m/s")

        # Yasak alanlar
        for r in self._yasak:
            c = r.veri["cokgen"]
            if g.kutu_uzakligi(g.kutu(zarf(1.0)[0]), g.kutu(c)) > gerek + kor + self._ikinci.fark:
                continue                    # yakınında bile değil
            u0 = 0.0 if g.icinde(merkez, c) else g.bolge_sinir_uzakligi([merkez], c)
            if u0 < p.govde:
                raise _Dur(f"Robot yasak alanda: {r.ad}. Elle kurtarın", [r.id])
            ekle(sinira_uyan(c, False), r.id, f"Yasak alana yaklaşıyor: {r.ad}")

        # Mekan ve izinli alanlar
        def ic_olcek(c):
            """(içinde mi, s)"""
            if not g.icinde(merkez, c):
                return False, None
            u0 = g.bolge_sinir_uzakligi([merkez], c)
            if u0 < p.govde:
                return False, None
            return True, sinira_uyan(c, True)

        ic, s = ic_olcek(self._mekan)
        if not ic:
            raise _Dur("Robot mekanın dışında. Elle kurtarın", ["_mekan"])
        ekle(s, "_mekan", "Mekanın kenarına yaklaşıyor")
        if self._izinli:
            en_iyi, bulundu, secilen = 0.0, False, self._izinli[0]
            for r in self._izinli:
                ic, s = ic_olcek(r.veri["cokgen"])
                if ic and (not bulundu or (s or 0.0) > en_iyi):
                    bulundu, en_iyi, secilen = True, s or 0.0, r
            if not bulundu:
                raise _Dur("Robot izinli alanın dışında. Elle kurtarın", [r.id for r in self._izinli])
            ekle(en_iyi, secilen.id, f"İzinli alanın kenarına yaklaşıyor: {secilen.ad}")

        if not sonuc:
            return 1.0, (), "Sınır yok"
        en_az = min(r[0] for r in sonuc)
        sonuc.sort(key=lambda r: round(r[0], 9))    # eşitlikte yukarıdaki inceleme sırası kalır
        kural = tuple(dict.fromkeys(r[1] for r in sonuc))
        return en_az, kural, sonuc[0][2]

    # ---- eklemler -----------------------------------------------------------
    def _eklem(self, simdi, d, k):
        cikan, kural, nedenler = {}, [], []
        olcum = d.eklemler if (isinstance(d.eklemler, dict) and _zaman(d.eklem_t)
                               and -GELECEK_PAYI <= simdi - d.eklem_t <= EKLEM_ESKIME) else {}
        gecen = self.profil.dongu
        if self._son_eklem_an is not None:
            gecen = min(2 * self.profil.dongu, max(0.0, simdi - self._son_eklem_an))
        adim = self.profil.azami_eklem_hizi * gecen
        self._son_eklem_an = simdi
        for ad, hedef in k.eklemler.items():
            if ad not in self.profil.eklemler:
                raise _Dur(f"Bilinmeyen eklem: {ad[:40]}")
            simdiki = olcum.get(ad)
            onceki = self._son_eklem.get(ad)
            alt, ust, idler = self._sinirlar.get(ad, (-1e9, 1e9, ()))
            if not _sonlu(simdiki):
                kural.append("_sistem"); nedenler.append(f"{ad} açısı bilinmiyor, yerinde kalıyor")
                if onceki is not None:
                    cikan[ad] = onceki
                continue
            # Başlangıç noktası: son verilen hedef; robot ondan uzaksa ölçülen açı.
            bas = onceki if onceki is not None and abs(onceki - simdiki) <= 15 else simdiki
            if min(max(hedef, alt), ust) != hedef:
                kural += idler; nedenler.append(f"{ad} sınırda")
            if bas < alt:
                yeni = min(hedef, ust) if hedef > bas else bas
            elif bas > ust:
                yeni = max(hedef, alt) if hedef < bas else bas
            else:
                yeni = min(max(hedef, alt), ust)
            yeni = min(max(yeni, bas - adim), bas + adim)
            if alt <= simdiki <= ust:
                yeni = min(max(yeni, alt), ust)
            cikan[ad] = yeni
        self._son_eklem.update(cikan)
        return cikan, tuple(dict.fromkeys(kural)), "; ".join(nedenler)
