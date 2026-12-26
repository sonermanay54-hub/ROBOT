# Karar motoru

`kaynak/karar.js`, çekirdekteki `motor.py`, `konum.py`, `kurallar.py`, `geometri.py` ve `kayit.py` dosyalarının tarayıcı karşılığıdır (çekirdek 0.6.0, SPEC karar hesabı v0.6). Çekirdek değişirse burası ona uydurulur.

Uygulamanın eklediği tek şeyler:
- Sorumlunun telefonu sanaldır: sayfa 0,2 saniyede bir "buradayım" yollar, "Telefonun bağlantısını kes" denemesi bunu keser. **Gerçek robota sinyal gönderecek telefon tarafı yoktur.**
- "Robotun konumunu dondur" denemesi: gerçek yer ilerler, motora aynı yer ve sıfır hız bildirilir. Düzeltip onaylama düğmesi `konumuOnayla` çağırır, kayda `konum_onayi` düşer.
- Dur düğmesi: olayda id `_kullanici` (çekirdekteki `gecit.py` ile aynı).
- Kayda yalnız karar değişince satır düşer, aradaki adım sayısı `tekrar` alanındadır.
- Ekranda kayıttaki sözler biraz daha gündelik yazılır. Dosyadaki metin çekirdekle aynıdır.

Karşılaştırma: `python3 test/vaka_uret.py /tmp/v.json && node test/karsilastir.mjs /tmp/v.json`

Karşılaştırma üç şeyi oynatır: `cekirdek/ortak_vakalar.json`, rastgele adımlar ve kapalı döngü sürüşler (kol/bacak erişimi, bozuk veri, susan telefon, söz dinlemeyen robot, donmuş, kaymış ya da yönü yanlış konum dahil).
Son sonuç (26 Aralık 2026): 36 ortak vakada (2.160 adım) fark 0. Dört ayrı tohumla 342.114 yeni adım (yarısı ikinci konum kaynağıyla): 87 adımda küçük fark, hepsi son basamak yuvarlamasından. `node --import ./test/kesin_hypot.mjs` ile aynı yuvarlama kullanılınca fark 0. 1.281 kural dosyasında kabul/ret farkı 0.

İkinci konum kaynağı motorda var ama uygulamanın sanal robotu onu vermez; ekranda "tek kaynak" diye yazar.

## Çekirdek 0.6.0'da bulunanlar (yalnız benzetim, tek konum kaynağı)
1. **Tek eksen donması tam kapanmadı.** Çekirdeğin kendisiyle 2.100 denemede 8 geçiş, en kötü 11 cm (`python3 test/cekirdek_bulgu/kismi_donma.py eksen 0 1 700 alan`, tohum 1, 2, 3). Tarayıcı motoruyla 1.920 denemede 10 geçiş, en kötü 13 cm. SONUCLAR.md'deki "1000'de 0" ve "tek kaynakla yakalanan" sözü bu yüzden fazla kesin. 0.5.0'da aynı 1.920 denemede 30 geçiş, en kötü 46 cm idi.
2. **Yalnız yönün donması (dönüş hızı da 0 görünürken):** tarayıcı motoruyla 960 denemede 3 geçiş, en kötü 7 cm; 0.5.0'da aynı denemelerde 0'dı. Geçen sürüşlerin girdileri çekirdeğe verilince kararlar birebir aynı. `kismi_donma.py yon` ile 2.100 denemede hiç çıkmadı, yani seyrek.
3. **Python sürümü sonucu biraz değiştiriyor.** 0.6.0'daki ortalama `sum()` kullanıyor; Python 3.12 ve sonrası hata telafili topluyor, 3.11 sıradan topluyor. 3.11'de çekirdek kendi ortak vakalarının 2'sini geçemiyor (16 adım, en çok 0,0008 m/s, karar türü aynı). Güvenlik etkisi görülmedi. `math.fsum` her sürümde aynı sonucu verir. karar.js 3.12+ ile aynı toplamayı yapar.

**Tutanlar, 0 geçiş:** tam donma 2.880, donup çözülen 1.920, seyrek gelen 960, 5 cm'ye kadar oynayan donmuş konum 1.920 deneme. Sağlam robot 960 denemede boş yere kilitlenmedi.
**Tek kaynağın yakalayamadığı (SONUCLAR.md ile aynı yönde):** 0,2 ile 1,5 s geciken konum 960'ta 29, az ilerlemiş gösteren konum ve hız 960'ta 112 geçiş.
