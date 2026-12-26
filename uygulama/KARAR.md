# Karar motoru

`kaynak/karar.js`, çekirdekteki `motor.py`, `konum.py`, `kurallar.py`, `geometri.py` ve `kayit.py` dosyalarının tarayıcı karşılığıdır (çekirdek 0.4.1, SPEC karar hesabı v0.4.1). Çekirdek değişirse burası ona uydurulur.

Uygulamanın eklediği tek şeyler:
- Sorumlunun telefonu sanaldır: sayfa 0,2 saniyede bir "buradayım" yollar, "Telefonun bağlantısını kes" denemesi bunu keser. **Gerçek robota sinyal gönderecek telefon tarafı yoktur.**
- "Robotun konumunu dondur" denemesi: gerçek yer ilerler, motora aynı yer ve sıfır hız bildirilir. Düzeltip onaylama düğmesi `konumuOnayla` çağırır, kayda `konum_onayi` düşer.
- Dur düğmesi: olayda id `_kullanici` (çekirdekteki `gecit.py` ile aynı).
- Kayda yalnız karar değişince satır düşer, aradaki adım sayısı `tekrar` alanındadır.
- Ekranda kayıttaki sözler biraz daha gündelik yazılır. Dosyadaki metin çekirdekle aynıdır.

Karşılaştırma: `python3 test/vaka_uret.py /tmp/v.json && node test/karsilastir.mjs /tmp/v.json`

Karşılaştırma üç şeyi oynatır: `cekirdek/ortak_vakalar.json`, rastgele adımlar ve kapalı döngü sürüşler (kol/bacak erişimi, bozuk veri, susan telefon, söz dinlemeyen robot, donmuş, kaymış ya da yönü yanlış konum dahil).
Son sonuç (26 Aralık 2026): 24 ortak vakada (1.440 adım) fark 0. Dört ayrı tohumla 173.936 yeni adım (durdur ve devam araları dahil): 2 adımda küçük fark, ikisi de son basamak yuvarlamasından. `node --import ./test/kesin_hypot.mjs` ile aynı yuvarlama kullanılınca fark 0. 1.281 kural dosyasında kabul/ret farkı 0.

## Çekirdekte bulunanlar (yalnız benzetim)
0.4.0'daki iki kusur 0.4.1'de düzeldi (`gecit_kilit.py`, `donma_ani.py` artık temiz).

**0.4.1'de açık: köşede donan konum.** Robot bir duvara 0,5 ile 0,9 m yakınken konumu donarsa önündeki öbür duvarı geçebiliyor. Köşe yakınında 600 denemenin 246'sında geçti, en kötüsü 46 cm. Neden: `_olcek` içindeki eşik `min(gerek, u0)`. u0 yandaki duvara olan donmuş uzaklık, kör yol büyüse de eşik u0'da kalıyor. Robot her karar için donmuş yerinden bakınca hâlâ yeterince uzak görünüyor ve kilide (0,60 m) kadar yavaşça sürünüyor. Aynı eşik yasak ve izinli alanlarda da kullanılıyor, onlar ayrıca denenmedi. `python3 test/cekirdek_bulgu/kose_donma.py 1 150 iz` (tohum 1, 2, 3, 4)
