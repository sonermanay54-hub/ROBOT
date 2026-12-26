"""Çok deneme:  python toplu.py CIKTI_KLASORU PARCA/KACPARCA [liste adı]   Her deneme ayrı dosyaya yazılır, yarıda kalan sürdürülür."""
import gc, json, sys, time
from pathlib import Path
from kos import *
import bozmalar
SURE, SAKIN = 15.0, dict(kisi=1, kam=YUKSEK)
def liste(ad):
    if ad == "ana": return [(f"{k}_{s}_{t:02d}", dict(kip=k, surus=s, tohum=t)) for t in range(12) for s in ("insana", "gezin") for k in ("yok", "gercek", "kamera")]
    if ad == "sakin": return [(f"{k}_{s}_{t:02d}", dict(kip=k, surus=s, tohum=50 + t, **SAKIN)) for t in range(15) for s in ("insana", "gezin") for k in ("yok", "gercek", "kamera")]
    if ad == "boz": return [(f"boz_{b}_{t:02d}", dict(kip="kamera", surus="gezin", tohum=100 + t, bozuk=b, **SAKIN)) for t in range(5) for b in bozmalar.HEPSI] + [(f"gercek_{b}_{t:02d}", dict(kip="gercek", surus="gezin", tohum=100 + t, bozuk=b, **SAKIN)) for t in range(5) for b in ("konum_donuk", "konum_bayat")]
    if ad == "kor": return [(f"kor_insana_{t:02d}", dict(kip="kamera", surus="insana", tohum=100 + t, bozuk="kor", **SAKIN)) for t in range(8)]
    if ad == "oda": return [(f"{o}_{t:02d}", dict(kip="kamera", surus="gezin", tohum=200 + t, kisi=1, kural=f"kurallar/{o}.json")) for t in range(4) for o in ("otel-lobisi", "ev")]
    if ad == "kor2": return [(f"{n}_{t:02d}", dict(kip="kamera", surus="insana", tohum=100 + t, bozuk=b, **SAKIN, **e)) for t in range(8) for n, b, e in (
        ("ikikam-biri-kor", "kor", dict(kam2=KOSE)), ("ikikam-ikisi-kor", "kor_hepsi", dict(kam2=KOSE)), ("lidar-kamera-kor", "kor", dict(lidar={})),
        ("lidar-ortuldu", "kor_lidar_ortuldu", dict(lidar={})), ("lidar-donuk", "kor_lidar_donuk", dict(lidar={})), ("lidar-yarim", "kor_lidar_yarim", dict(lidar={})))]
    if ad == "kalabalik": return [(f"{n}_{s}_{t:02d}", dict(kip=k, surus=s, tohum=t, **e)) for t in range(12) for s in ("insana", "gezin") for n, k, e in (
        ("ikikam", "kamera", dict(kam2=KOSE)), ("lidar", "kamera", dict(lidar={})), ("lidar360", "kamera", dict(lidar=dict(tam=True))), ("yalnizlidar", "lidar", dict(lidar=dict(tam=True))))]
    if ad == "ayri": return [(f"ayri_{n}_{t:02d}", dict(kip="kamera", surus="gezin", tohum=50 + t, **SAKIN, **k)) for t in range(6) for n, k in (("tutmasiz", dict(tutma=0.0)), ("cevresiz", dict(cevre=False)), ("bosoda", dict(bos_oda=True)), ("robotinsan", dict(insansi=False)))]
if __name__ == "__main__":
    c = Path(sys.argv[1]); c.mkdir(parents=True, exist_ok=True); p, n = map(int, sys.argv[2].split("/")); alg = YoloxAlgilayici(KOK / "algilama/model/yolox_tiny.onnx", islemci=True, ip=1)
    for ad, k in liste(sys.argv[3] if len(sys.argv) > 3 else "ana")[p::n]:
        if (c / f"{ad}.json").exists(): continue
        gc.collect(); t = time.time(); k = dict(k); b = k.pop("bozuk", None); o = kos(alg=alg, sure=SURE, bozuk={**bozmalar.HEPSI, **bozmalar.EK}[b]() if b else None, kayit=c / f"{ad}.jsonl", **k); (c / f"{ad}.json").write_text(json.dumps(o, ensure_ascii=False)); print(ad, round(time.time() - t), flush=True)
