# Robot Sınırı: kamerayla insan algılama

Webcam görüntüsünde insanları bulur, ayaklarının yerini zeminde metreye çevirir ve çekirdeğin "insana yaklaşma" kuralına verir. **Prototiptir, güvenlik sensörü değildir.** Tek kamera görmediği insanı bildiremez.

## Windows'ta dene
Windows'ta henüz denenmedi, Linux'ta denendi.

1. Python 3.11, 3.12, 3.13 veya 3.14'ü python.org'dan kur (3.15 olmuyor, ekran kartı paketi onu desteklemiyor; "Add python.exe to PATH" işaretli olsun).
2. Zip'i bir klasöre çıkar, `baslat.bat` dosyasına çift tıkla. İlk açılışta gerekli paketleri kendi klasörüne indirir.
3. Tarayıcıda açılan sayfadaki adımları izle. Odanın duvar olan kenarlarını işaretle: işaretsiz kenarın dışından insan gelebilir sayılır. Kamerayı **2,3 m veya daha yükseğe**, aşağı bakacak şekilde koy. Alçakta, ayağı gizli kalan insanın yeri bulunamaz.
4. Haritadaki sarı daireyi sürükle, sonra kameranın önünde ona doğru yürü. Dairenin çevresi de görüntüde olmalı. Yaklaşınca üstte "Durur" yazmalı.

Ekran kartını DirectML ile kullanır, olmazsa işlemciye geçer. Zorlamak için: `baslat.bat --islemci`. Başka kamera: `baslat.bat --kamera 1`. Kendi kuralların: uygulamadan indirdiğin dosyayı `baslat.bat` üstüne bırak. Bu ekran saat, sorumlu telefonu ve kol kurallarını denemez, kaçını atladığını yazar.

Görüntü bilgisayardan çıkmaz ve diske yazılmaz. `kurulum.json` yalnız noktaları ve ölçüleri tutar.

## "Kimse yok" ile "bilmiyorum" ayrı
Bu tablo, **etkin bir "insana yaklaşma" kuralı varsa** geçerli. O kural yoksa motor kameraya hiç bakmaz ve robot durmaz.

| Durum | Motora giden | Sonuç |
|---|---|---|
| Görüntü sağlam, kimse görünmüyor | boş liste | robot gidebilir |
| Kamera koptu, dondu, karanlık, belirgin kaydı, kurulum yok, algılama hatası | `None` | robot durur |
| Robotun çevresini kamera görmüyor | `None` | robot durur |
| İnsan görünüyor, yeri hesaplanamıyor | `None` | robot durur |
| Ayaklar gizli | bütün olası yerler | en yakın olasılığa göre durur |

## Koddan kullanma
```python
from robot_algilama import *
bekci = YerBekcisi(); bekci.kur(ilk_kare)      # kamera kayarsa haber verir
kaynak = InsanKaynagi(Kamera(0).baslat(), YoloxAlgilayici("model/yolox_tiny.onnx"), zemin, bekci).baslat()
gecit = Gecit(motor, InsanliBaglanti(robot, kaynak, motor, duvar=("sol", "uzak"), robot_eni=0.45, robot_boyu=1.32), kayit)
```
Oda, mesafe, hız ve gövde ölçüsü motordaki kurallardan her adımda okunur. `ilk_kare`, zemin noktaları işaretlenirken alınan görüntüdür; `bekci` verilmezse kameranın kaydığı anlaşılmaz.

Unitree G1 bu algılayıcıya insan gibi görünüyor (12 karenin 10'unda). G1 ile `robot_insansi=True` kullan: robotun beklenen yerine tam oturan tek kutu atılır. Bedeli: robotla tam aynı yerde ve boyda görünen bir insan da atılabilir. Boş oda denetimi açıkken robotun kendisi de yeni cisim sayılabiliyor; benzetimde robot 6 denemenin toplamında yalnız 1,5 m yürüdü. Kamera 2,2 m'den alçaksa bu ayıklama kapanır ve robot kendini insan sanıp durur.

## İkinci algılama yolu (yalnız koddan, yalnız benzetimde denendi)
```python
uzak = UzaklikSensoru(duvar=("sol", "uzak"), kor_aci=(math.pi, math.radians(40)))      # robotun kapattığı yön
uzak.ver(t, (x, y), yon, acilar, mesafeler, (10, 8))                                   # her taramada; dönmeyen ışın NaN
bag = InsanliBaglanti(robot, kaynak, motor, ek_kameralar=[kaynak2], uzaklik=uzak)
```
- **Uzaklık sensörü** (2B lidar) insan tanımaz, bacak hizasındaki her cismi insan sayar. Kameranın algılayıcısı sessizce körleşse de çalışır. Kameranın "burada olabilir" dediği yerlerden yalnız boş olduğunu kanıtladıklarını çıkarır.
- Takılan her algılayıcı çalışmak zorundadır; biri susar, donar veya örtülürse robot durur. Duvarı olmayan yöndeki örtü anlaşılmaz.
- Göremediği: cam, ışını döndürmeyen kumaş, tarama yüksekliğinin üstünden uzanan kol. Bir ürünün sürücüsü yazılmadı, gerçek sensörle denenmedi.
- `bag.uyari` doluysa kamera, sensörün gördüğü bir cismi insan saymıyordur (sandalye de olabilir). Robotu durdurmaz.

## Tek kamera nerede yanılır
- **Az kayan kamera:** 8 piksellik kaymaların %70'i, 2 derecelik dönmelerin %49'u fark edilmedi. Kamerayı sağlam sabitle, dokunulduysa noktaları yeniden işaretle.
- **Önü kapalı:** dolap, robot veya başka biri kapatırsa insan yoktur. Tezgah arkasındaki 57 kişinin 8'inin yeri 1 ile 3 m yanlış bulundu.
- **Kalabalık:** iki kişi tek kutuda birleşebilir, arkadaki kaybolur.
- **Karanlık:** çok karanlıkta durur, loş ışıkta kaçırma artabilir.
- **Ayna, cam, afiş:** yansıma ve resim insan sanılır, robot boşuna durur.
- **Bazı giysiler:** kara çarşaflı kişi, boş oda denetimi olmadan 33 görünüşün 9'unda kaçtı.
- **Çocuk:** 48 yapay çocuğun hepsi bulundu. Yalnız dört model, hepsi ayakta ve yaklaşık 1,4 m; küçük çocuk ölçülmedi.
- **Yatan, eğilen, emekleyen, tekerlekli sandalye:** ölçülmedi.
- **Görünmeyen yerden hızla gelen insan:** kural buna yetişemez.

Ölçümler `OLCUM.md`, lisanslar `MODEL-LISANSI.md` içinde. Testler: `python -m pytest testler`.
