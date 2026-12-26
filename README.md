# Robot Sınırı

Robota giden komutla robotun arasına giren bir yazılım katmanı. Mekanın sahibi sınırları koyar
(girilmez alan, en yüksek hız, insana uzaklık, saat, kol sınırı), katman da sınırı aşacak komutu
yavaşlatır veya durdurur. Her kararın nedenini yazar.

> **Bu bir prototiptir, sertifikalı güvenlik ürünü DEĞİLDİR.** Yalnız bilgisayar benzetiminde
> denendi, hiçbir gerçek robotta denenmedi. İnsanların yanında güvenlik önlemi olarak kullanmayın;
> robotun kendi acil durdurması her zaman elinizin altında olsun.

Video (28 sn; solda sınır yok, sağda sınır açık): [robot-siniri-demo.mp4](cekirdek/cikti/robot-siniri-demo.mp4)

## Neyi yapamaz
- Yalnız **kendisinden geçen** komutu sınırlar. Kapalı robotun kendi kararını, üreticinin uygulamasını
  veya Bluetooth kumandasını göremez.
- Durma mesafeleri robotun fren ve gecikme değerlerine dayanır. Buradakiler varsayımdır, ölçülmelidir.
- **Kendisi kapanırsa robotu durduramaz.** Robotun, komut kesilince kendi kendine durması şarttır; ölçmeden bağlamayın.
- Tek konum kaynağıyla yalnız tamamen donan konumu denemelerde hep yakaladı; tek ekseni ya da yalnız yönü donunca bazen kaçırıyor. Kaymış, geç gelen ya da yönü yanlış konum için bağımsız ikinci
  bir kaynak gerekir ([tablo](cekirdek/OKU.md)); iki kaynak aynı hatayı yaparsa **hiçbir şey görmez**. Sessizce kimseyi bulmayan
  bir insan algılayıcıyı da **yakalayamaz**.
- Gücü kesmez, "kontrollü dur" komutu yollar. Robot bu komuta uymazsa yalnız alarm verebilir.

## Klasörler
| Klasör | İçinde ne var | Durumu |
|---|---|---|
| [cekirdek/](cekirdek/OKU.md) | karar motoru, olay kaydı, ROS 2 ve Unitree bağlantıları, 3B benzetim (0.7.0) | testleri geçiyor, gerçek robot yok |
| [uygulama/](uygulama/OKU.md) | telefondan kural çizme sayfası (`robot-siniri.html`) | çekirdek 0.7.0 ile aynı kararları veriyor; gerçek robota bağlı değil |
| [algilama/](algilama/OKU.md) | kamerayla insan algılama, isteğe bağlı uzaklık sensörü | yapay görüntüyle ölçüldü, güvenlik sensörü değil |
| [cevirici/](cevirici/OKU.md) | aynı kuralları başka robot sistemlerinin biçimine çevirme | hiçbir hedef bütün kuralları almıyor, kaybolanı yazar |
| [rapor/](rapor/OKU.md) | olay kaydından yazdırılabilir rapor | yalnız benzetim kayıtlarıyla denendi |
| [dosya/](dosya/OKU.md) | çizilen plandan fuar güvenlik dosyası TASLAĞI | örnek hayali; yetkili uzman tamamlayıp imzalamadan kullanılmaz |
| [ogren/](ogren/analiz/SINIRLAR.md) | hangi sınırlar gerekli, küçük AI denemesi, beceri taslakları | küçük AI gerçek modelle hiç çalışmadı |
| [butun/](butun/OKU.md) | uygulama, çekirdek, kamera ve raporun birlikte denenmesi, bulunan açıklar | yalnız benzetim |
| [SPEC.md](SPEC.md) | kural dosyasının biçimi ve karar hesabı (v0.7) | |

## Denemek için
Windows'ta: Python 3.11 ile 3.14 arası bir sürüm kur, `cekirdek/baslat.bat` dosyasına çift tıkla, robotu ok tuşlarıyla sür.
Ayrıntı: [cekirdek/OKU.md](cekirdek/OKU.md). Sayılar: [cekirdek/SONUCLAR.md](cekirdek/SONUCLAR.md).

## Lisanslar
Bu projenin kendi kodu için lisans **henüz seçilmedi**; seçilene kadar bütün hakları saklıdır.
Başkasının olan parçalar kendi lisansıyla durur:
- Unitree G1 modeli: BSD-3, `cekirdek/demo/robot/LICENSE`
- YOLOX ve MediaPipe modelleri: Apache-2.0, [algilama/MODEL-LISANSI.md](algilama/MODEL-LISANSI.md). YOLOX'un eğitildiği
  COCO fotoğraflarının kendi koşulları **incelenmedi**; satıştan önce bir hukukçuya sorulmalı.
- İnsan modelleri (Microsoft Rocketbox): MIT, `butun/insanlar/LISANS-Rocketbox-MIT.md`
- Barlow yazı tipi: SIL OFL, `uygulama/kaynak/yazi/LISANS.txt` ve `algilama/robot_algilama/ekran/LISANS.txt`
- VDA 5050 şemaları (MIT) ve Open-RMF örneği (Apache-2.0): `cevirici/testler/veri/KAYNAK.txt`
