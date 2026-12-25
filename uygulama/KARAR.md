# Karar motoru

`kaynak/karar.js`, çekirdekteki `motor.py`, `kurallar.py`, `geometri.py` ve `kayit.py` dosyalarının tarayıcı karşılığıdır (SPEC karar hesabı v0.2). Çekirdek değişirse burası ona uydurulur.

Uygulamanın eklediği tek şeyler:
- Dur düğmesi: olayda id `_kullanici` (çekirdekteki `gecit.py` ile aynı).
- Kayda yalnız karar değişince satır düşer, aradaki adım sayısı `tekrar` alanındadır.
- Ekranda kayıttaki sözler biraz daha gündelik yazılır. Dosyadaki metin çekirdekle aynıdır.

Karşılaştırma: `python3 test/vaka_uret.py /tmp/v.json && node test/karsilastir.mjs /tmp/v.json`
