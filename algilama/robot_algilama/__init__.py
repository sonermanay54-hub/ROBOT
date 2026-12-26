"""Robot Sınırı / algılama: kameradan insanların zemindeki yerini bulur (prototip).

GÜVENLİK SENSÖRÜ DEĞİLDİR. Tek kamera görmediği insanı bildiremez.
"""
import importlib.util as _iu
import sys as _sys
from pathlib import Path as _Yol

if _iu.find_spec("robot_siniri") is None:       # çekirdek yan klasörde
    for _k in (_Yol(__file__).resolve().parents[1], _Yol(__file__).resolve().parents[2] / "cekirdek"):
        if (_k / "robot_siniri").is_dir():
            _sys.path.append(str(_k))
            break

from .algilayici import AlgilayiciHatasi, Kutu, VekilAlgilayici, YoloxAlgilayici
from .baglanti import InsanliBaglanti
from .bos_oda import BosOda
from .kamera import Kamera, YerBekcisi, kare_kusuru
from .kaynak import InsanKaynagi, Sonuc
from .takip import Takip
from .uzaklik import UzaklikSensoru
from .zemin import Nokta, Zemin, ZeminHatasi

__version__ = "0.1.0"
