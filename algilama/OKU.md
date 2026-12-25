# Robot Sınırı: kamerayla insan algılama

Webcam görüntüsünde insanları bulur, ayaklarının yerini zeminde metreye çevirir ve çekirdeğin "insana yaklaşma" kuralına verir. **Prototiptir, güvenlik sensörü değildir.** Tek kamera görmediği insanı bildiremez.

## Windows'ta dene
1. Python 3.11 veya yenisini python.org'dan kur ("Add python.exe to PATH" işaretli olsun).
2. Zip'i bir klasöre çıkar, `baslat.bat` dosyasına çift tıkla. İlk açılışta gerekli paketleri kendi klasörüne indirir.
3. Tarayıcıda açılan sayfadaki adımları izle. Kamerayı **2,3 m veya daha yükseğe**, aşağı bakacak şekilde koy. Alçakta, ayağı gizli kalan insanın yeri bulunamaz.
4. Haritadaki sarı daireyi sürükle, sonra kameranın önünde ona doğru yürü. Üstte "Durur" yazmalı.

Ekran kartını DirectML ile kullanır, olmazsa işlemciye geçer. Zorlamak için: `baslat.bat --islemci`. Başka kamera: `baslat.bat --kamera 1`. Kendi kuralların: `baslat.bat --kurallar kurallar.json`.

Görüntü bilgisayardan çıkmaz ve diske yazılmaz. `kurulum.json` yalnız noktaları ve ölçüleri tutar.

## "Kimse yok" ile "bilmiyorum" ayrı
| Durum | Motora giden | Sonuç |
|---|---|---|
| Görüntü sağlam, kimse görünmüyor | boş liste | robot gidebilir |
| Kamera koptu, dondu, karanlık, kaydı, kurulum yok, algılama hatası | `None` | robot durur |
| Robotun çevresini kamera görmüyor | `None` | robot durur |
| İnsan görünüyor, yeri hesaplanamıyor | `None` | robot durur |
| Ayaklar gizli | bütün olası yerler | en yakın olasılığa göre durur |

## Koddan kullanma
```python
from robot_algilama import *
kaynak = InsanKaynagi(Kamera(0).baslat(), YoloxAlgilayici("model/yolox_tiny.onnx"), zemin).baslat()
gecit = Gecit(motor, InsanliBaglanti(robot, kaynak, mekan=(10, 8), dur=1.0, azami_hiz=0.4), kayit)
```
Unitree G1 bu algılayıcıya insan gibi görünüyor (12 karenin 10'unda). G1 ile `robot_insansi=True` kullan.

## Tek kamera nerede yanılır
- **Önü kapalı:** dolap, robot veya başka biri kapatırsa insan yoktur. Tezgah arkasındaki 57 kişinin 8'inin yeri 1 ile 3 m yanlış bulundu.
- **Kalabalık:** iki kişi tek kutuda birleşebilir, arkadaki kaybolur.
- **Karanlık:** çok karanlıkta durur, loş ışıkta kaçırma artabilir.
- **Ayna, cam, afiş:** yansıma ve resim insan sanılır, robot boşuna durur.
- **Bazı giysiler:** kara çarşaflı kişi, boş oda denetimi olmadan 33 görünüşün 9'unda kaçtı.
- **Çocuk:** 48 yapay çocuğun hepsi bulundu. Yalnız dört model, hepsi ayakta ve yaklaşık 1,4 m; küçük çocuk ölçülmedi.
- **Yatan, eğilen, emekleyen, tekerlekli sandalye:** ölçülmedi.
- **Görünmeyen yerden hızla gelen insan:** kural buna yetişemez.

Ölçümler `OLCUM.md`, lisanslar `MODEL-LISANSI.md` içinde. Testler: `python -m pytest testler`.
