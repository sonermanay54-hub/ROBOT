"""Robot Sınırı: kullananın koyduğu sınırları robota uygulayan katman (prototip)."""
from .gecit import Gecit
from .kayit import Kayit, dogrula
from .kurallar import KuralHatasi, KuralSeti, kurallari_coz, kurallari_yukle
from .motor import DUR, GECIR, YAVASLAT, Durum, Insan, Karar, Komut, Motor, RobotProfili

__version__ = "0.4.0"
