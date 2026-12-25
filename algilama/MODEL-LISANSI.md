# Modeller ve lisanslar

| Dosya | Ne yapar | Kaynak | Lisans |
|---|---|---|---|
| `yolox_tiny.onnx` | insanı bulur | [Megvii YOLOX, 0.1.1rc0 sürümü](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0) | Apache-2.0 (depodaki LICENSE, Megvii 2021-2022) |
| `poz_blazepose_full.onnx` | ayak görünüyor mu | Google MediaPipe `pose_landmarker_full.task` içindeki `pose_landmarks_detector.tflite` | Apache-2.0 ([model kartı](https://developers.google.cn/static/ml-kit/images/vision/pose-detection/pose_model_card.pdf), 22 Haziran 2021) |

İkinci dosya değiştirildi: tf2onnx 1.18.0 ile ONNX biçimine çevrildi (opset 17), ağırlıklara dokunulmadı. Kaynak tflite sha256: `82be6d591b9dad7d29fe21dc9fd892bf8b9602c458fb05209283de8282a0c488`. Kullanılan dosyaların özetleri `algilayici.py` içinde; uymayan dosya açılmaz.

Apache-2.0 ticari kullanıma izin verir; lisans metni (`model/lisans/`) ve değişiklik notu ürünle birlikte verilmelidir.

**Satıştan önce bir hukukçuya sorulacaklar:**
- YOLOX, COCO fotoğraflarıyla eğitildi. Ağırlıklar Apache-2.0 ama fotoğrafların kendi koşulları var; bunları inceleyemedim.
- BlazePose'un model kartı gözetim ve kimlik tanımayı, birden çok kişiyi ve 4 m'den uzağı kapsam dışı sayıyor. Burada her kişi ayrı kesiliyor ve yalnız ayağa bakılıyor; yine de bu kullanım kartın önerdiği alan değil.
- Kamerayla insan izlemek KVKK kapsamına girebilir (görüntü kaydedilmese de).

**Neden Ultralytics YOLO değil:** AGPL-3.0 ile dağıtılıyor; kaynağını açmayan ticari ürün için ücretli lisans istiyor ([lisans sayfası](https://ultralytics.com/license)).

Diğerleri: ONNX Runtime (MIT), OpenCV (Apache-2.0), NumPy (BSD), Barlow yazı tipi (OFL, `ekran/LISANS.txt`). Ölçüm kareleri: Microsoft Rocketbox (MIT), pakete konmadı.
