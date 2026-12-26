# Karar motoru

`kaynak/karar.js`, çekirdekteki `motor.py`, `konum.py`, `kurallar.py`, `geometri.py` ve `kayit.py` dosyalarının tarayıcı karşılığıdır (çekirdek 0.5.0, SPEC karar hesabı v0.5). Çekirdek değişirse burası ona uydurulur.

Uygulamanın eklediği tek şeyler:
- Sorumlunun telefonu sanaldır: sayfa 0,2 saniyede bir "buradayım" yollar, "Telefonun bağlantısını kes" denemesi bunu keser. **Gerçek robota sinyal gönderecek telefon tarafı yoktur.**
- "Robotun konumunu dondur" denemesi: gerçek yer ilerler, motora aynı yer ve sıfır hız bildirilir. Düzeltip onaylama düğmesi `konumuOnayla` çağırır, kayda `konum_onayi` düşer.
- Dur düğmesi: olayda id `_kullanici` (çekirdekteki `gecit.py` ile aynı).
- Kayda yalnız karar değişince satır düşer, aradaki adım sayısı `tekrar` alanındadır.
- Ekranda kayıttaki sözler biraz daha gündelik yazılır. Dosyadaki metin çekirdekle aynıdır.

Karşılaştırma: `python3 test/vaka_uret.py /tmp/v.json && node test/karsilastir.mjs /tmp/v.json`

Karşılaştırma üç şeyi oynatır: `cekirdek/ortak_vakalar.json`, rastgele adımlar ve kapalı döngü sürüşler (kol/bacak erişimi, bozuk veri, susan telefon, söz dinlemeyen robot, donmuş, kaymış ya da yönü yanlış konum dahil).
Son sonuç (26 Aralık 2026): 28 ortak vakada (1.680 adım) fark 0. Dört ayrı tohumla 206.040 yeni adım: 5 adımda küçük fark, hepsi son basamak yuvarlamasından. `node --import ./test/kesin_hypot.mjs` ile aynı yuvarlama kullanılınca fark 0. 1.281 kural dosyasında kabul/ret farkı 0.

## Çekirdek 0.5.0'ı kırma denemesi (yalnız benzetim)
**Tutanlar, 0 geçiş:** konumun tamamı (x, y, yön) dönerken veya düz giderken donuyor, 10.080 deneme (hız sıfır, doğru ya da donuk; duvar, yasak alan, köşeli izinli alan). Donup çözülen ve sıçrayan konum 1.920, seyrek gelen konum 960, yalnız yönü donan 1.920 deneme. Sağlam robot 960 denemede hiç boş yere kilitlenmedi.

**Açık kalanlar.** Tekrar için `python3 test/cekirdek_bulgu/kismi_donma.py TÜR DEĞER TOHUM DENEME`, boş odada çekirdeğin kendisiyle:
1. **Tek eksen donması** (x donar, y ve hız doğru): 2.000 denemede 9 geçiş, en kötü 13 cm. Alanlı mekânlarda tarayıcı motoruyla 1.920 denemede 30 geçiş, en kötü 46 cm. Neden: bildirilen yer herhangi bir yöne 5 cm değişince donma adayının TAMAMI bildirilen yere eşitleniyor ve görülmeyen yol sıfırlanıyor. Öbür eksen hâlâ donmuş olabilir. Öneri: adayı yalnız görülen ilerleme yönünde eşitlemek, dik bileşeni tutmak.
2. **Donmuş ama birkaç cm oynayan konum, hız sıfır:** 600'er denemede oynama 1 cm iken 0, 2 cm iken 3, 3 cm iken 17, 5 cm iken 23 geçiş; en kötü 39 cm (alanlı mekânlarda 82 cm). Neden aynı: gürültü 5 cm'lik çapayı aşınca aday sıfırlanıyor, ayrıca kör yolu ilerleme sanıp siliyor.
3. **Geciken konum** (taze damgalı, D saniye eski): D 0,2 ve 0,3 s iken 0, 0,5 s iken 34, 1 s iken 44 geçiş (600'er deneme), en kötü 40 cm.
4. **Olduğundan az ilerlemiş gösteren konum ve hız** (ikisi de aynı oranda küçük): 960 denemede 79 geçiş, metrelerce taşabiliyor. Bu SPEC'te yazılı "tutarlı biçimde yanlış veri" sınırına giriyor, yalnız ikinci bir algılayıcıyla yakalanır.

Eski bulgular (`gecit_kilit.py`, `donma_ani.py`, `kose_donma.py`) 0.5.0'da düzelmiş durumda.
