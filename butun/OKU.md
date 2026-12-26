# Bütün zincir denemesi
Uygulamadan indirilen kural dosyası, çekirdek, sanal G1, kamerayla insan algılama, olay kaydı ve rapor birlikte çalışır. Yalnız benzetimdir. Sonuçlar `SONUC.md`, bulunan açıklar `ACIKLAR.md`.

    python -m pip install mujoco opencv-python onnxruntime numpy
    python kos.py --kip kamera --surus gezin --tohum 3 --kayit olaylar.jsonl     # tek deneme
    python toplu.py sonuc/sakin 0/1 sakin      # bir küme; öbürleri: ana, boz, ayri, kor, kor2 (iki algılama yolu), kalabalik, oda. 0/4, 1/4 ... ile bölünebilir
    python ozetle.py sonuc/sakin
    python olum.py                             # sınır programını öldürme
    python video.py cikti.mp4 56 15 1          # imageio, imageio-ffmpeg, pillow ister
    python ../rapor/rapor.py olaylar.jsonl --kurallar kurallar/fuar-standi.json -o rapor.html

Ekransız Linux'ta EGL gerekir (`libegl1`, `libegl-mesa0`). Windows'ta denenmedi.

- `kurallar/`: uygulamanın hazır şablonlarından, gerçek "İndir" düğmesiyle alındı (`uygulamadan_al.mjs`).
- `lidar.py`: robota takılan uzaklık sensörü ve kusurları. `CEKIRDEK=klasör` verilirse o çekirdek kopyası kullanılır.
- `dunya.py`: oda, insanlar, webcam. İnsanların gerçek yeri kamera kipinde motora hiç verilmez, yalnız ölçümde kullanılır.
- `bozmalar.py`: çalışırken bozma. `tekrar/`: açıkları yeniden üreten kısa betikler.
- `insanlar/`: Microsoft Rocketbox modelleri (MIT, lisans içinde), `insan_hazirla.py` ile üretildi. Gerçek kişi görüntüsü yok.
