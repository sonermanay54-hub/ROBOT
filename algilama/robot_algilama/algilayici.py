"""Karede insan arayan parçalar. Çıktı: piksel kutuları. Yüz tanıma yoktur."""
from __future__ import annotations

import hashlib
import math
import threading
from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import numpy as np

# Kaynak ve lisans: MODEL-LISANSI.md
OZETLER = {
    "yolox_tiny.onnx": "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7",
    "poz_blazepose_full.onnx": "91e55391cc26577b26687a18db3d9c38b4737c911b5cca5ccf643e08d2b1a222",
    "yolox_s.onnx": "c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063",
}


EN_COK_POZ = 6      # bir karede ayağına bakılan en çok insan; kalanı 'bilinmiyor'


class AlgilayiciHatasi(RuntimeError):
    pass


@dataclass(frozen=True)
class Kutu:
    x1: float
    y1: float
    x2: float
    y2: float
    puan: float
    ayak: bool | None = None    # ayaklar görünüyor mu; None = bilinmiyor (gizli sayılır)
    tur: str = "insan"          # veya "bilinmeyen": boş odada olmayan cisim


def _oturum_ac(yol, islemci, ip):
    """(oturum, uyarı). Ekran kartı varsa onu dener, olmazsa işlemciye döner."""
    import onnxruntime as ort
    yol = Path(yol)
    if not yol.is_file():
        raise AlgilayiciHatasi(f"Model dosyası yok: {yol.name}")
    if hashlib.sha256(yol.read_bytes()).hexdigest() != OZETLER.get(yol.name):
        raise AlgilayiciHatasi(f"Model dosyası bozuk veya tanınmıyor: {yol.name}")

    def ac(saglayici):
        ayar = ort.SessionOptions()
        ayar.log_severity_level = 3
        ayar.intra_op_num_threads = ip
        if "DmlExecutionProvider" in saglayici:     # DirectML belgelerinin istediği ayarlar
            ayar.enable_mem_pattern = False
            ayar.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        o = ort.InferenceSession(str(yol), ayar, providers=saglayici)
        g = o.get_inputs()[0]
        o.run(None, {g.name: np.zeros(g.shape, np.float32)})
        return o

    var = ort.get_available_providers()
    istenen = [] if islemci else [s for s in ("CUDAExecutionProvider", "DmlExecutionProvider") if s in var]
    if istenen:
        try:
            return ac(istenen + ["CPUExecutionProvider"]), None
        except Exception as h:      # noqa: BLE001 - kart olmadı, işlemciyle dene
            return ac(["CPUExecutionProvider"]), f"Ekran kartı kullanılamadı ({type(h).__name__}), işlemciyle çalışıyor"
    return ac(["CPUExecutionProvider"]), None


class YoloxAlgilayici:
    """YOLOX insanı bulur, BlazePose ayaklarının görünüp görünmediğine bakar (ikisi de Apache-2.0)."""

    gercek = True

    def __init__(self, yol, esik=0.10, ortusme=0.60, islemci=False, ip=0, poz=None):
        """poz: vücut noktaları modeli. Verilmezse model klasöründeki aranır; yoksa bütün
        ayaklar 'bilinmiyor' sayılır (daha temkinli, daha çok durur)."""
        self._oturum, self.uyari = _oturum_ac(yol, islemci, ip)
        self._kilit = threading.Lock()
        self._hazirla(esik, ortusme)
        poz = Path(poz) if poz else Path(yol).with_name("poz_blazepose_full.onnx")
        self._ayak = AyakDenetimi(poz, islemci, ip) if poz.is_file() else None
        if self._ayak is None:
            self.uyari = "Ayak denetimi modeli yok: her insan için daha geniş yer varsayılıyor"
        self.nerede = {"CUDAExecutionProvider": "ekran kartı (CUDA)", "DmlExecutionProvider": "ekran kartı (DirectML)"
                       }.get(self._oturum.get_providers()[0], "işlemci")
        self.ad = Path(yol).stem

    def _hazirla(self, esik, ortusme):
        g = self._oturum.get_inputs()[0]
        self._giris, self._boy = g.name, int(g.shape[2])
        self.esik, self.ortusme = esik, ortusme
        izg, adim = [], []
        for s in (8, 16, 32):
            n = self._boy // s
            yy, xx = np.mgrid[:n, :n]
            izg.append(np.stack([xx, yy], -1).reshape(-1, 2))
            adim.append(np.full((n * n, 1), s))
        self._izgara = np.concatenate(izg).astype(np.float32)
        self._adim = np.concatenate(adim).astype(np.float32)

    def bul(self, kare) -> list[Kutu]:
        """kare: BGR uint8. Yalnız 'insan' sınıfı döner. İki ip aynı anda çağırabilir."""
        with self._kilit:
            return self._bul(kare)

    def _bul(self, kare):
        h, w = kare.shape[:2]
        o = min(self._boy / h, self._boy / w)
        kucuk = cv2.resize(kare, (round(w * o), round(h * o)), interpolation=cv2.INTER_LINEAR)
        tuval = np.full((self._boy, self._boy, 3), 114, np.uint8)
        tuval[:kucuk.shape[0], :kucuk.shape[1]] = kucuk
        c = self._oturum.run(None, {self._giris: tuval.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
        if not np.isfinite(c).all():
            raise AlgilayiciHatasi("Model sayı olmayan sonuç verdi")
        puan = c[:, 4] * c[:, 5]            # 5: COCO "person"
        sec = puan >= self.esik
        if not sec.any():
            return []
        merkez = (c[sec, :2] + self._izgara[sec]) * self._adim[sec] / o
        boy = np.exp(np.clip(c[sec, 2:4], -10, 10)) * self._adim[sec] / o
        sol = merkez - boy / 2
        puan = puan[sec]
        kal = cv2.dnn.NMSBoxes(np.hstack([sol, boy]).tolist(), puan.tolist(), self.esik, self.ortusme)
        s = []
        for i in np.array(kal).reshape(-1):
            x1, y1 = sol[i]
            x2, y2 = sol[i] + boy[i]
            if min(w, x2) - max(0, x1) < 2 or min(h, y2) - max(0, y1) < 2:
                continue
            s.append(Kutu(float(max(0, x1)), float(max(0, y1)), float(min(w, x2)), float(min(h, y2)),
                          float(puan[i])))
        if self._ayak is not None:
            s.sort(key=lambda k: -(k.x2 - k.x1) * (k.y2 - k.y1))
            s = [replace(k, ayak=self._ayak.gorunuyor(kare, k)) for k in s[:EN_COK_POZ]] + s[EN_COK_POZ:]
        return s


class AyakDenetimi:
    """Kutudaki insanın ayakları görünüyor mu? Eşikler yapay sahnelerde seçildi (OLCUM.md)."""

    BILEK, KALCA = 0.80, 0.57

    def __init__(self, yol, islemci=False, ip=0):
        self._o, _ = _oturum_ac(yol, islemci, ip)
        self._giris = self._o.get_inputs()[0].name

    def gorunuyor(self, kare, k) -> bool:
        cx, cy = (k.x1 + k.x2) / 2, (k.y1 + k.y2) / 2
        o = 128 / (max(k.x2 - k.x1, k.y2 - k.y1) * 0.625)
        kesit = cv2.warpAffine(kare, np.float32([[o, 0, 128 - cx * o], [0, o, 128 - cy * o]]), (256, 256))
        c = self._o.run(None, {self._giris: kesit[None, :, :, ::-1].astype(np.float32) / 255})[0].reshape(39, 5)
        bilek = 1 / (1 + math.exp(-float(np.clip(c[27:29, 3].max(), -50, 50))))
        kalca = ((float(c[23:25, 1].mean()) - 128) / o + cy - k.y1) / (k.y2 - k.y1)
        return bilek >= self.BILEK and kalca <= self.KALCA


class VekilAlgilayici:
    """VEKİL: insan aramaz, kendisine verilen işlevin kutularını döndürür. Yalnız test içindir."""

    gercek = False
    ad, nerede, uyari = "VEKİL (insan aramaz)", "yok", None

    def __init__(self, islev=lambda kare: []):
        self._islev = islev

    def bul(self, kare):
        return list(self._islev(kare))
