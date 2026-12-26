"""Kurulum ekranının yerel sunucusu. Yalnız bu bilgisayardan açılır, görüntü dışarı gitmez,
diske kare yazılmaz. Kayıt dosyasında yalnız noktalar ve sayılar durur."""
from __future__ import annotations

import json
import math
import os
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

from robot_siniri import Durum, Gecit, Motor
from robot_siniri.baglanti.temel import RobotBaglantisi

from .baglanti import KENARLAR, InsanliBaglanti
from .kamera import Kamera, YerBekcisi
from .kaynak import InsanKaynagi
from .zemin import Zemin, ZeminHatasi

ATLANAN = ("eklem_siniri", "sorumlu_baglantisi", "saat")
EKRAN = Path(__file__).with_name("ekran")
TURLER = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
          ".css": "text/css; charset=utf-8", ".woff2": "font/woff2"}
ORNEK = {"surum": "0.1", "mekan": {"ad": "Oda", "genislik": 4.0, "derinlik": 4.0}, "kurallar": [
    {"id": "k2", "tur": "hiz_siniri", "ad": "Yavaş", "etkin": True, "azami_hiz": 0.3},
    {"id": "k1", "tur": "insan_mesafesi", "ad": "Uzak dur", "etkin": True, "yavasla": 1.2, "dur": 0.5}]}


class SanalRobot(RobotBaglantisi):
    """Haritadaki deneme robotu: yerinde durur, sürekli 'ileri git' komutu alır."""

    def __init__(self, x, y):
        self.x, self.y, self.yon = x, y, math.pi / 2

    def durum_oku(self, simdi):
        return Durum(t=simdi, x=self.x, y=self.y, yon=self.yon, vx=0.0, vy=0.0, wz=0.0, saat=datetime.now())

    def uygula(self, vx, vy, wz, eklemler):
        pass

    def dur(self):
        pass


class Ekran:
    def __init__(self, algilayici, kamera_no, kurulum_yolu, kurallar=None, kapi=8765, kamera=None):
        self.yol, self.kapi = Path(kurulum_yolu), kapi
        self.kurallar = json.loads(Path(kurallar).read_text("utf-8")) if kurallar else json.loads(json.dumps(ORNEK))
        self.dosyadan = bool(kurallar)
        self.uyari = self.onay = None
        self._kilit = threading.RLock()
        self._bitti = threading.Event()
        self._olcum = None
        self._kurulum = None
        self.kamera = kamera or Kamera(kamera_no)
        self.kaynak = InsanKaynagi(self.kamera, algilayici)
        self.robot, self.duvar = None, ()
        self._yukle()
        self._motor_kur()
        self.sunucu = ThreadingHTTPServer(("127.0.0.1", kapi), _istek_sinifi(self))
        self.sunucu.daemon_threads = True
        self.kapi = self.sunucu.server_address[1]
        self.kamera.baslat()
        self.kaynak.baslat()
        self._ip = threading.Thread(target=self._karar_dongusu, daemon=True)
        self._ip.start()

    def calis(self):
        self.sunucu.serve_forever(0.2)

    def bitir(self):
        self._bitti.set()
        self.sunucu.server_close()
        self.kaynak.bitir()
        self.kamera.bitir()

    # ---- karar ---------------------------------------------------------------
    def _motor_kur(self, ortala=False):
        k = dict(self.kurallar)
        # Deneme robotunun eklemi ve sorumlu telefonu yok; saat kuralı da akşam denemesini hep durdurur.
        k["kurallar"] = [r for r in k["kurallar"] if r.get("tur") not in ATLANAN]
        m = k["mekan"]
        x, y = (self.robot.x, self.robot.y) if self.robot and not ortala else (m["genislik"] / 2, m["derinlik"] / 2)
        self.robot = SanalRobot(min(x, m["genislik"]), min(y, m["derinlik"]))
        motor = Motor.metinden(json.dumps(k))
        self.bag = InsanliBaglanti(self.robot, self.kaynak, motor, duvar=self.duvar)
        self.gecit = Gecit(motor, self.bag)
        self._sira = 0

    def _karar_dongusu(self):
        while not self._bitti.wait(0.05):
            with self._kilit:
                self._sira += 1
                self.gecit.komut_ver(vx=0.5, sira=self._sira)
                self.gecit.adim()

    # ---- kurulum dosyası -----------------------------------------------------
    def _yukle(self):
        if not self.yol.is_file():
            return
        try:
            d = json.loads(self.yol.read_text("utf-8"))
            z = Zemin(d["pikseller"], d["metreler"], d["boyut"])
            g = float(d.get("gecikme", 0.10))
            duvar = [e for e in KENARLAR if e in d.get("duvar", ())]
            if not 0 <= g <= 0.45:
                raise ValueError("gecikme")
        except Exception:      # noqa: BLE001 - bozuk kurulumla çalışma, yeniden kurdur
            self.uyari = "Kayıtlı kurulum okunamadı. Dört noktayı yeniden gösterin"
            return
        if not self.dosyadan:
            self.kurallar["mekan"].update(genislik=d["mekan"][0], derinlik=d["mekan"][1])
        self.kamera.gecikme, self.duvar = g, duvar
        self._kurulum = d
        self.uyari = "Kayıtlı kurulum onayını bekliyor"
        self.onay = z           # kamera bu arada oynamış olabilir: kullanıcı onaylamadan kullanma

    def onayla(self):
        """Kullanıcı ekranda kayıtlı dört noktanın hâlâ işaretlerin üstünde olduğunu gördü."""
        if self.onay is None:
            raise ZeminHatasi("Onaylanacak kurulum yok")
        kare = self._saglam_kare()
        if (kare.shape[1], kare.shape[0]) != (self.onay.w, self.onay.h):
            raise ZeminHatasi("Görüntü boyutu değişmiş. Dört noktayı yeniden gösterin")
        b = YerBekcisi()
        b.kur(kare, self.kaynak.algilayici.bul(kare))
        with self._kilit:
            self.kaynak.kurulum(self.onay, b)
            self.onay = self.uyari = None
        return {}

    def _saglam_kare(self):
        kare = self.kaynak.son_kare
        if kare is None or self.kamera.kusur():
            raise ZeminHatasi(self.kamera.kusur() or "Kameradan görüntü yok")
        return kare

    def _yaz(self):
        gecici = self.yol.with_suffix(".yeni")
        gecici.write_text(json.dumps(self._kurulum), "utf-8")
        os.replace(gecici, self.yol)

    # ---- ekranın istekleri ---------------------------------------------------
    def kur(self, d):
        kare = self._saglam_kare()
        w, h = kare.shape[1], kare.shape[0]
        mekan = [float(v) for v in d["mekan"]]
        if not all(math.isfinite(v) and 1 <= v <= 100 for v in mekan):
            raise ZeminHatasi("Oda ölçüsü 1 ile 100 m arasında olmalı")
        p = [[float(u) * w, float(v) * h] for u, v in d["pikseller"]]
        m = [[float(x), float(y)] for x, y in d["metreler"]]
        z = Zemin(p, m, (w, h))
        b = YerBekcisi()
        izli = b.kur(kare, self.kaynak.algilayici.bul(kare))
        with self._kilit:
            if not self.dosyadan:
                self.kurallar["mekan"].update(genislik=mekan[0], derinlik=mekan[1])
            self.duvar = [e for e in KENARLAR if e in d.get("duvar", ())]
            self._kurulum = {"pikseller": p, "duvar": self.duvar, "metreler": m, "boyut": [w, h], "mekan": mekan,
                             "gecikme": self.kamera.gecikme}
            self.uyari = self.onay = None
            self.kaynak.kurulum(z, b)
            self._motor_kur(ortala=True)
            self._yaz()
        uyari = []
        if not izli:
            uyari.append("Odada ayırt edici çizgi az: kamera kayarsa bunu fark edemem")
        if z.kamera is None:
            uyari.append("Kameranın yüksekliği hesaplanamadı. Ayağı gizli kalan insanın yeri bulunamaz, "
                         "o anlarda robot durur")
        elif z.kamera_yeri[2] < 2.1:
            uyari.append(f"Kamera {z.kamera_yeri[2]:.1f} m yüksekte görünüyor. 2,2 m'den alçakta, ayağı gizli "
                         .replace(".", ",", 1) + "kalan insanın yeri bulunamaz ve robot durur. Yükselt")
        elif z.kamera_yeri[2] > 5:
            uyari.append(f"Kamera {z.kamera_yeri[2]:.1f} m yüksekte görünüyor. Yanlışsa ölçüleri denetleyin"
                         .replace(".", ",", 1))
        return {"uyari": uyari}

    def kontrol(self, d):
        z = self.kaynak.zemin
        if z is None:
            raise ZeminHatasi("Önce dört noktayı kaydedin")
        h = z.denetim_hatasi((d["piksel"][0] * z.w, d["piksel"][1] * z.h), [float(v) for v in d["metre"]])
        return {"hata": h if math.isfinite(h) else None}

    def bos_oda(self):
        """Üç saniyelik görüntünün ortancası; yalnız bellekte."""
        if self.kaynak.zemin is None:
            raise ZeminHatasi("Önce dört noktayı kaydedin")
        l, sira, son = [], 0, time.monotonic() + 3
        while time.monotonic() < son:
            y = self.kamera.bekle(sira)
            if y:
                sira = y[0]
                l.append(y[1].copy())
                time.sleep(0.2)
        if len(l) < 5 or self.kamera.kusur():
            raise ZeminHatasi("Yeterli görüntü gelmedi")
        if any(k.tur == "insan" for f in (l[0], l[len(l) // 2], l[-1]) for k in self.kaynak.algilayici.bul(f)):
            raise ZeminHatasi("Görüntüde hâlâ biri var. Herkes çıkınca yeniden deneyin")
        self.kaynak.bos_oda.ogren(l)
        return {}

    def gecikme(self, olay):
        """Ekran beyaza döndüğünde kameranın bunu ne kadar sonra gösterdiğini ölçer."""
        if olay == "basla":
            o = self._olcum = {"parlak": [], "beyaz": [], "bitti": threading.Event()}

            def topla():
                sira, son = 0, time.monotonic() + 15
                while not o["bitti"].is_set() and time.monotonic() < son:
                    y = self.kamera.bekle(sira)
                    if y:
                        sira = y[0]
                        o["parlak"].append((y[2] + self.kamera.gecikme, float(y[1][::8, ::8].mean())))
            threading.Thread(target=topla, daemon=True).start()
            return {}
        o = self._olcum
        if o is None:
            raise ZeminHatasi("Ölçüm başlamadı")
        if olay == "beyaz":
            o["beyaz"].append(time.monotonic())
            return {}
        o["bitti"].set()
        self._olcum = None
        s = gecikme_hesapla(o["parlak"], o["beyaz"])
        if len(s) < 3:
            raise ZeminHatasi("Kamera ekranın yanıp söndüğünü göremedi. Kamerayı ekrana çevirip yeniden deneyin")
        if max(s) > 0.45:
            raise ZeminHatasi(f"Kamera çok geç kalıyor ({max(s):.2f} s). Bu kamera kullanılamaz".replace(".", ",", 1))
        self.kamera.gecikme = max(s)
        if self._kurulum:
            self._kurulum["gecikme"] = max(s)
            self._yaz()
        return {"ortanca": float(np.median(s)), "en_cok": max(s)}

    def robot_koy(self, d):
        m = self.kurallar["mekan"]
        x, y, yon = float(d["x"]), float(d["y"]), float(d.get("yon", self.robot.yon))
        if not all(map(math.isfinite, (x, y, yon))):
            raise ZeminHatasi("Robotun yeri sayı değil")
        with self._kilit:
            self.robot.x, self.robot.y = min(max(x, 0), m["genislik"]), min(max(y, 0), m["derinlik"])
            self.robot.yon = yon
        return {}

    def durum(self):
        s, z, a = self.kaynak.son(), self.kaynak.zemin, self.kaynak.algilayici
        kare = self.kaynak.son_kare
        w, h = (kare.shape[1], kare.shape[0]) if kare is not None else (1, 1)
        k = self.gecit.son_karar
        m = self.kurallar["mekan"]
        gor = []
        if z is not None:        # kameranın gördüğü zemin parçası, 0,25 m'lik kareler
            n, q = min(60, math.ceil(m["genislik"] / 0.25)), min(60, math.ceil(m["derinlik"] / 0.25))
            gor = ["".join("1" if z.gorunuyor((i + .5) * m["genislik"] / n, (j + .5) * m["derinlik"] / q) else "0"
                           for i in range(n)) for j in range(q)]
        return {
            "kamera": {"neden": self.kamera.kusur(), "gecikme": self.kamera.gecikme, "w": w, "h": h},
            "alg": {"ad": a.ad, "gercek": a.gercek, "nerede": a.nerede, "uyari": a.uyari,
                    "sure": self.kaynak.ortalama_sure},
            "kurulum": None if z is None else {"pikseller": (z.pikseller / [z.w, z.h]).tolist(),
                                               "metreler": z.metreler.tolist(), "kamera": z.kamera_yeri,
                                               "izli": bool(self.kaynak.bekci and self.kaynak.bekci.var)},
            "onay": None if self.onay is None else {"pikseller": (self.onay.pikseller / [self.onay.w, self.onay.h]).tolist(),
                                                    "metreler": self.onay.metreler.tolist()},
            "duvar": list(self.duvar), "atlanan": sum(r.get("tur") in ATLANAN and bool(r.get("etkin")) for r in self.kurallar["kurallar"]),
            "bos_oda": self.kaynak.bos_oda.var, "uyari": self.uyari, "mekan": m, "mekan_kilitli": self.dosyadan,
            "kurallar": [r for r in self.kurallar["kurallar"] if r.get("etkin")], "gorunen": gor,
            "yas": None if s.t is None else time.monotonic() - s.t,
            "biliniyor": s.insanlar is not None, "neden": s.neden,
            "insanlar": [{"yer": [[n.x, n.y, n.pay] for n in y], "tutulan": t, "tur": k.tur}
                         for y, t, k in s.insanlar or ()],
            "kutular": [{"k": [q.x1 / w, q.y1 / h, q.x2 / w, q.y2 / h], "ayak": q.ayak, "tur": q.tur}
                        for q in s.kutular],
            "robot": {"x": self.robot.x, "y": self.robot.y, "yon": self.robot.yon},
            "karar": None if k is None else {"karar": k.karar, "neden": self.bag.neden or k.neden,
                                             "hiz": math.hypot(k.vx, k.vy)},
        }

    def kare_jpg(self):
        kare = self.kaynak.son_kare
        if kare is None:
            return None
        if kare.shape[1] > 960:
            kare = cv2.resize(kare, (960, round(kare.shape[0] * 960 / kare.shape[1])), interpolation=cv2.INTER_AREA)
        return cv2.imencode(".jpg", kare, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()


def gecikme_hesapla(parlak, beyaz):
    """Her beyaz anı için, parlaklığın yarı yolu geçtiği ilk karenin gecikmesi."""
    s = []
    for b in beyaz:
        once = [p for t, p in parlak if b - 0.3 <= t <= b]
        sonra = [(t, p) for t, p in parlak if b < t <= b + 0.7]
        if not once or not sonra:
            continue
        taban, tavan = float(np.median(once)), max(p for _, p in sonra)
        if tavan - taban < 8:
            continue
        s.append(next(t for t, p in sonra if p >= (taban + tavan) / 2) - b)
    return s


def _istek_sinifi(ekran):
    class Istek(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _ver(self, kod, govde, tur="application/json; charset=utf-8"):
            if not isinstance(govde, bytes):
                govde = json.dumps(govde, ensure_ascii=False).encode()
            self.send_response(kod)
            self.send_header("Content-Type", tur)
            self.send_header("Content-Length", str(len(govde)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(govde)

        def _yerel(self):
            """Başka bir site bu adresi kendi adıyla çağıramasın."""
            if self.headers.get("Host") in (f"127.0.0.1:{ekran.kapi}", f"localhost:{ekran.kapi}"):
                return True
            self.close_connection = True
            self._ver(403, {"hata": "Yalnız bu bilgisayardan"})
            return False

        def do_GET(self):
            if not self._yerel():
                return
            yol = self.path.split("?")[0]
            if yol == "/durum.json":
                return self._ver(200, ekran.durum())
            if yol == "/kare.jpg":
                j = ekran.kare_jpg()
                return self._ver(200, j, "image/jpeg") if j else self._ver(503, {"hata": "Görüntü yok"})
            ad = "ekran.html" if yol == "/" else yol[1:]
            f = EKRAN / ad
            if "/" in ad or "\\" in ad or f.suffix not in TURLER or not f.is_file():
                return self._ver(404, {"hata": "Yok"})
            self._ver(200, f.read_bytes(), TURLER[f.suffix])

        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if not self._yerel():
                return
            if self.headers.get("X-Robot-Siniri") != "1" or not 0 <= n <= 20000:
                self.close_connection = True
                return self._ver(403, {"hata": "İstek kabul edilmedi"})
            try:
                d = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(d, dict):
                    raise TypeError
                islem = {"/kur": lambda: ekran.kur(d), "/kontrol": lambda: ekran.kontrol(d),
                         "/bos-oda": ekran.bos_oda, "/onayla": ekran.onayla, "/robot": lambda: ekran.robot_koy(d),
                         "/gecikme": lambda: ekran.gecikme(d.get("olay"))}.get(self.path)
                if islem is None:
                    return self._ver(404, {"hata": "Yok"})
                self._ver(200, islem())
            except ZeminHatasi as h:
                self._ver(400, {"hata": str(h)})
            except (ValueError, KeyError, TypeError, IndexError):
                self._ver(400, {"hata": "Girilen değerler okunamadı"})
            except OSError as h:
                self._ver(500, {"hata": f"Kurulum dosyası yazılamadı ({h.strerror})"})
    return Istek
