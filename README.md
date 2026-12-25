# Robot Sınırı

Robota giden komutla robotun arasına giren bir yazılım katmanı. Mekanın sahibi sınırları koyar
(girilmez alan, en yüksek hız, insana uzaklık, saat, kol sınırı), katman da sınırı aşacak komutu
yavaşlatır veya durdurur. Her kararın nedenini yazar.

> **Bu bir prototiptir, sertifikalı güvenlik ürünü DEĞİLDİR.** Yalnız bilgisayar benzetiminde
> denendi, hiçbir gerçek robotta denenmedi. İnsanların yanında güvenlik önlemi olarak kullanmayın;
> robotun kendi acil durdurması her zaman elinizin altında olsun.

## Neyi yapamaz
- Yalnız **kendisinden geçen** komutu sınırlar. Kapalı robotun kendi kararını, üreticinin uygulamasını
  veya Bluetooth kumandasını göremez.
- Durma mesafeleri robotun fren ve gecikme değerlerine dayanır. Buradakiler varsayımdır, ölçülmelidir.
- Gücü kesmez, "kontrollü dur" komutu yollar. Robot bu komuta uymazsa yalnız alarm verebilir.

## Klasörler
- [SPEC.md](SPEC.md): kural dosyasının biçimi ve karar hesabı
- [cekirdek/](cekirdek/): karar motoru, kurcalanınca belli olan kayıt, ROS 2 ve Unitree bağlantıları, testler

## Denemek için
Python 3.10 veya üstü gerekir:

    cd cekirdek
    python -m pip install pytest
    python -m pytest testler

Lisans henüz seçilmedi: aksi yazılana kadar bütün hakları depo sahibinindir.
