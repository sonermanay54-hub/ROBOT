# Karar motoru

`kaynak/karar.js`, çekirdekteki `motor.py`, `kurallar.py`, `geometri.py` ve `kayit.py` dosyalarının tarayıcı karşılığıdır (çekirdek 0.3.0, SPEC karar hesabı v0.3). Çekirdek değişirse burası ona uydurulur.

Uygulamanın eklediği tek şeyler:
- Sorumlunun telefonu sanaldır: sayfa 0,2 saniyede bir "buradayım" yollar, "Telefonun bağlantısını kes" denemesi bunu keser. **Gerçek robota sinyal gönderecek telefon tarafı yoktur.**
- Dur düğmesi: olayda id `_kullanici` (çekirdekteki `gecit.py` ile aynı).
- Kayda yalnız karar değişince satır düşer, aradaki adım sayısı `tekrar` alanındadır.
- Ekranda kayıttaki sözler biraz daha gündelik yazılır. Dosyadaki metin çekirdekle aynıdır.

Karşılaştırma: `python3 test/vaka_uret.py /tmp/v.json && node test/karsilastir.mjs /tmp/v.json`

Karşılaştırma üç şeyi oynatır: `cekirdek/ortak_vakalar.json`, rastgele adımlar ve kapalı döngü sürüşler (kol/bacak erişimi, bozuk veri, susan telefon, söz dinlemeyen robot dahil).
Son sonuç (26 Aralık 2026): 960 ortak adım ve 19.466 yeni adımda karar farkı 0; 1.281 kural dosyasında kabul/ret farkı 0.
