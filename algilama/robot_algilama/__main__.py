"""Kurulum ekranı:  python -m robot_algilama [--kamera 0] [--kurallar kurallar.json] [--islemci]"""
import argparse
import sys
import webbrowser
from pathlib import Path

from .algilayici import AlgilayiciHatasi, YoloxAlgilayici
from .sunucu import Ekran

KOK = Path(__file__).resolve().parents[1]


def main():
    a = argparse.ArgumentParser(prog="robot_algilama", description="Kamerayla insanları haritada göster (prototip)")
    a.add_argument("--kamera", default="0", help="kamera numarası (0, 1, ...) veya video dosyası")
    a.add_argument("--kurallar", help="kurallar.json; verilmezse örnek mesafe kuralı kullanılır")
    a.add_argument("--kurulum", default=str(KOK / "kurulum.json"), help="dört noktanın saklandığı dosya")
    a.add_argument("--model", default=str(KOK / "model" / "yolox_tiny.onnx"))
    a.add_argument("--esik", type=float, default=0.10)
    a.add_argument("--islemci", action="store_true", help="ekran kartını kullanma")
    a.add_argument("--kapi", type=int, default=8765)
    a.add_argument("--tarayici-acma", action="store_true")
    a.add_argument("dosya", nargs="?", help="baslat.bat üstüne bırakılan kurallar.json")
    a = a.parse_args()
    kural = a.kurallar or a.dosya
    if kural and not Path(kural).is_file():
        sys.exit(f"Kural dosyası bulunamadı: {kural}")
    kamera = int(a.kamera) if a.kamera.isdigit() else a.kamera
    print("Model yükleniyor...")
    try:
        alg = YoloxAlgilayici(a.model, esik=a.esik, islemci=a.islemci)
        e = Ekran(alg, kamera, a.kurulum, kural, a.kapi)
    except (AlgilayiciHatasi, OSError, ValueError) as h:
        sys.exit(f"Başlatılamadı: {h}")
    if alg.uyari:
        print("Uyarı:", alg.uyari)
    adres = f"http://127.0.0.1:{a.kapi}/"
    print(f"Çalışıyor ({alg.nerede}). Tarayıcıda aç: {adres}\nKapatmak için Ctrl+C.")
    if not a.tarayici_acma:
        webbrowser.open(adres)
    try:
        e.calis()
    except KeyboardInterrupt:
        pass
    finally:
        e.bitir()


if __name__ == "__main__":
    main()
