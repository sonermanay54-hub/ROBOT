# Karar motoru

`kaynak/karar.js`, çekirdekteki `motor.py`, `konum.py`, `kurallar.py`, `geometri.py` ve `kayit.py` dosyalarının tarayıcı karşılığıdır (çekirdek 0.4.0, SPEC karar hesabı v0.4). Çekirdek değişirse burası ona uydurulur.

Uygulamanın eklediği tek şeyler:
- Sorumlunun telefonu sanaldır: sayfa 0,2 saniyede bir "buradayım" yollar, "Telefonun bağlantısını kes" denemesi bunu keser. **Gerçek robota sinyal gönderecek telefon tarafı yoktur.**
- "Robotun konumunu dondur" denemesi: gerçek yer ilerler, motora aynı yer ve sıfır hız bildirilir. Düzeltip onaylama düğmesi `konumuOnayla` çağırır, kayda `konum_onayi` düşer.
- Dur basılıyken de konum bekçisine ölçüm verilir. Çekirdekteki `gecit.py` bunu yapmıyor, aşağıdaki ilk bulguya bak.
- Dur düğmesi: olayda id `_kullanici` (çekirdekteki `gecit.py` ile aynı).
- Kayda yalnız karar değişince satır düşer, aradaki adım sayısı `tekrar` alanındadır.
- Ekranda kayıttaki sözler biraz daha gündelik yazılır. Dosyadaki metin çekirdekle aynıdır.

Karşılaştırma: `python3 test/vaka_uret.py /tmp/v.json && node test/karsilastir.mjs /tmp/v.json`

Karşılaştırma üç şeyi oynatır: `cekirdek/ortak_vakalar.json`, rastgele adımlar ve kapalı döngü sürüşler (kol/bacak erişimi, bozuk veri, susan telefon, söz dinlemeyen robot, donmuş, kaymış ya da yönü yanlış konum dahil).
Son sonuç (26 Aralık 2026): 21 ortak vakada (1.260 adım) fark 0. Dört ayrı tohumla 173.933 yeni adım: 53 adımda küçük fark. Hepsi son basamak yuvarlamasından: iki hız tam eşitken "hızlanıyor mu" sorusu öbür yana düşüyor. `node --import ./test/kesin_hypot.mjs` ile aynı yuvarlama kullanılınca fark 0. 1.281 kural dosyasında kabul/ret farkı 0.

## Çekirdek 0.4.0'da bulunanlar (yalnız benzetim)
1. **Boş yere kilit:** robot yürürken Dur'a basılır ya da komut kesilir, 3 saniye veya daha uzun beklenirse devamında "yeri ile ölçülen hızı birbirini tutmuyor" kilidi çıkıyor. Neden: o sırada `Gecit.adim` motora ölçüm vermiyor, bekçi tek uzun aralıkta hızın ortalamasını alıyor. `python3 test/cekirdek_bulgu/gecit_kilit.py`
2. **Donma anı:** konum, yarım saniyelik ölçüm bloğunun ortasında donarsa donmadan önceki ilerleme, sonra biriken kör yolun bir kısmını siliyor. Duvara doğru 1.000 denemenin 6'sında robot duvarı en çok 2,2 cm geçti. `python3 test/cekirdek_bulgu/donma_ani.py 1 250` (tohum 1, 2, 3, 4)
