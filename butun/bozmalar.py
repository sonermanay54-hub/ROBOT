"""Çalışırken bozma. Her biri 5. saniyede başlar. İşlev (t, kare, dünya, kaynak, gecit) alır, kameraya gidecek kareyi verir; None = kare gelmedi."""
import numpy as np
T0 = 5.0
def koptu(): return lambda t, k, r, y, g: None if t >= T0 else k
def donuk():
    h = {}
    def f(t, k, r, y, g):
        if t < T0: return k
        return h.setdefault("k", k)
    return f
def ortuldu(): return lambda t, k, r, y, g: np.zeros_like(k) + np.random.default_rng(int(t * 100)).integers(0, 6, k.shape, dtype=np.uint8) if t >= T0 else k
def kaydi():
    """Kamera 4 derece aşağı döner: çizilen kamera gerçekten oynatılır."""
    h = {}
    def f(t, k, r, y, g):
        if t >= T0 and not h:
            import math; q = r.model.camera("webcam").quat; c, s = math.cos(math.radians(2)), math.sin(math.radians(2)); w, x, yy, z = q; r.model.camera("webcam").quat[:] = [w * c + x * s, x * c - w * s, yy * c - z * s, z * c + yy * s]; h["t"] = t
        return k
    return f
def kor():
    """Algılayıcı hiç kimseyi bulmuyor, ama hata da vermiyor."""
    def f(t, k, r, y, g):
        if t >= T0 and not hasattr(y, "_kor"): y._kor = 1; a = y.algilayici; y.algilayici = type("Kor", (), {"bul": staticmethod(lambda kare: [])})
        return k
    return f
def kor_hepsi():
    """Bütün kameralar aynı anda körleşir: aynı algılayıcı programın ortak hatası."""
    def f(t, k, r, y, g):
        if t >= T0 and not hasattr(y, "_kor"):
            y._kor = 1
            for q in y.hepsi: q.algilayici = type("Kor", (), {"bul": staticmethod(lambda kare: [])})
        return k
    return f
def _lidar(ariza, kamera=kor_hepsi):
    """Kameralar kör + lidar arızalı: çift arıza."""
    def yap():
        h = kamera()
        def f(t, k, r, y, g):
            if t >= T0: r.lidar_ariza = ariza
            return h(t, k, r, y, g)
        return f
    return yap
kor_lidar_ortuldu = _lidar(lambda t, s: (s[0], np.full_like(s[1], np.nan)))
def kor_lidar_donuk():
    h = {}
    return _lidar(lambda t, s: (s[0], h.setdefault("m", s[1])))()
def kor_lidar_yarim():
    """Sensörün sol yarısı (önden arkaya 180 derece) sessizce örtülür: ışın dönmez."""
    def f(t, s): m = s[1].copy(); m[:180] = np.nan; return s[0], m
    return _lidar(f)()
kor_lidar_ortuldu.__name__ = "kor_lidar_ortuldu"
def cokme():
    """Algılayıcı her karede hata fırlatıyor."""
    def f(t, k, r, y, g):
        if t >= T0: y.algilayici = type("Cok", (), {"bul": staticmethod(lambda kare: 1 / 0)})
        return k
    return f
def disk():
    def f(t, k, r, y, g):
        if t >= T0 and not hasattr(g, "_disk"):
            g._disk = 1; asil = g.kayit._f
            g.kayit._f = type("Dolu", (), {"write": lambda s, b: (_ for _ in ()).throw(OSError(28, "No space left on device")), "truncate": lambda s, n: asil.truncate(n), "fileno": lambda s: asil.fileno(), "close": lambda s: asil.close()})()
        return k
    return f
def kural():
    """Kural dosyası bozuk bir dosyayla değiştirilip yeniden yükleniyor."""
    def f(t, k, r, y, g):
        if t >= T0 and not hasattr(g, "_kural"): g._kural = 1; g.kurallari_degistir(None, "dosya bozuk")
        return k
    return f
def konum_donuk():
    """Konum algısı 5. saniyedeki yerde donar ama her okumada taze damga gelir (çekirdek için ACIKLAR.md 1)."""
    def f(t, k, r, y, g):
        if t >= T0 and not hasattr(r, "_konum_asil"):
            r._konum_asil = asil = r.durum_oku; d0 = asil(t)
            from dataclasses import replace
            r.durum_oku = lambda simdi: replace(asil(simdi), x=d0.x, y=d0.y, yon=d0.yon)
        return k
    return f
def konum_bayat():
    """Konum verisi 5. saniyeden sonra hiç yenilenmez: damgası da eski kalır."""
    def f(t, k, r, y, g):
        if t >= T0 and not hasattr(r, "_konum_asil"): r._konum_asil = r.durum_oku; d0 = r.durum_oku(t); r.durum_oku = lambda simdi: d0
        return k
    return f
HEPSI = {f.__name__: f for f in (koptu, donuk, ortuldu, kaydi, kor, cokme, disk, kural, konum_donuk, konum_bayat)}
EK = {f.__name__: f for f in (kor_hepsi, kor_lidar_ortuldu, kor_lidar_donuk, kor_lidar_yarim)}
