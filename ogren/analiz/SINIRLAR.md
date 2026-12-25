# Robotlara hangi sınırlar gerekiyor?

Kaynaklar: `kaynaklar.json` (16 olay, 12 standart/araştırma, 5 üretici; sayfalar 25 Aralık 2026'da okundu).
15'i sahada yaşanmış olay, 1'i (hastane robotu) yamalanmış güvenlik açığı. 15 olayın çoğunda bağımsız teknik
inceleme yok. "Şu sınır olsaydı engellerdi" sözü bizim çıkarımımızdır.
Olaylar basına yansıyanlardır; sayılar sıklık değil, yalnızca hangi sorunun görüldüğünü gösterir.

## Tablo
Dış katman = robotun kendi yazılımına dokunmadan, komut geçidinde uygulanabilir mi?

| Sınır | Görüldüğü olaylar | Ne ölçülmeli | Dış katman | Bizde | Öncelik |
|---|---|---|---|---|---|
| İnsana mesafe | 6: Tianjin, Sincan okul, Sincan tekme, Shaanxi, K5 Stanford, Starship | insan konumu + hızı | evet, algılama varsa | var | çekirdek |
| Yasak / izinli alan | 4: Shaanxi, K5 havuz, SPCA, Avride | robot konumu | evet | var | çekirdek |
| **Kol-bacak uzanma payı** | 5: Tianjin, Sincan okul, Sincan tekme, Shaanxi, Haidilao | yalnız robot modeli (+ eklem açısı) | evet | **eksik** | 1 |
| **Ulaşılır durdurma + kalp atışı** | 4: Tianjin, Sincan okul, Haidilao, K5 düğme | sorumlunun telefonu/düğmesi bağlı mı | evet | **eksik** | 2 |
| **Hareket (mod) kilidi** | 4: Sincan okul, Sincan tekme, Shaanxi, Haidilao | istenen hareketin adı + boş alan | evet, komut geçitten geçiyorsa | **eksik** | 3 |
| **Temas sonrası kilit** | 6: Moskova, Sincan tekme, Shaanxi, K5 Stanford, Starship, Avride | darbe: IMU, eklem torku, tampon | kısmen, robot veriyi veriyorsa | **eksik** | 4 |
| **Denge ön koşulu** | 3: H1 atölye, H1 vinç, Sincan okul | ayak teması, gövde eğimi | kısmen, robot veriyi veriyorsa | **eksik** | 5 |
| Geçişi kapatmama | 2: Serve, SPCA | kişinin yönü, geçiş genişliği | zor | yok | sonra |
| Geri giderken yavaşlık | 1: Starship | hareket yönü | evet | yok | sonra (küçük ek) |
| Komutun kimden geldiği | 1 açık: Aethon; ayrıca UniPwn araştırması | imzalı komut | evet | sıra ve zaman denetimi var | sonra |
| Temas kuvveti | 3: Moskova, Sincan tekme, Shaanxi | kuvvet sensörü | hayır, üreticinin işi | yok | bizim değil |
| Eklem açısı | 2 (dolaylı): H1 atölye, H1 vinç | eklem açısı | kısmen | var | yeterli |
| Hız sınırı | tek başına bağlanan olay yok; durma mesafesini kısaltır | hız | evet | var | yardımcı |
| Saat | olay yok; kolaylık özelliği | saat | evet | var | yardımcı |

## Şaşırtan üç bulgu
1. **Kol ve bacak bedenden epey dışarı çıkıyor.** Unitree G1 modelinde 1500 rastgele duruşta gövde ekseninden en uzak
   nokta: kol 0,68 m, bacak 0,85 m (simülasyon modeli; üst sınır değil, en az bu kadar). Çekirdeğin varsayılan
   profili `yaricap` 0,40 m + `pay` 0,10 m. Yani gövde yasak alanın dışında dururken kol 18 cm, bacak 35 cm içeri
   girebilir. Yürürken kollar kapalıysa 0,40 makul; dans/tekme sırasında değil.
2. **"Dur" her zaman güvenli değil.** Serve robotunda yol verme sistemi yayayı engelledi, tam duruş çarpışmayı önlemedi.
   IEEE raporu güç kesilince insansının devrilebileceğini yazıyor. SPEC'teki "kontrollü dur" kararı doğru.
3. **Standart boşluğu var.** Ayakta denge kuran robotların standardı (ISO 25785-1) hâlâ taslak ve endüstri dışını
   kapsamıyor. Etkinlikteki insansı robot ortada kalıyor. ISO 13482'nin yeni baskısı yayım aşamasında; kendi dengesini
   kuran robotları kapsayıp kapsamadığını doğrulayamadık.

## Mesafe için kaba hesap
ISO 13855 (Pilz özeti): yürüyen insan 1,6 m/s. Algılamadan tam duruşa 0,5 sn geçerse insan 0,8 m yaklaşır.
Buna uzanma payı eklenir: G1 kolunda gövdeden (0,40) taşan 0,28 m, bacakta 0,45 m. Toplam 1,1 - 1,3 m.
Varsayılan "1 m'de dur" gösteri yapan insansı için az; sakin duran robot için makul. Belgelendirme hesabı değildir.

## SPEC.md için sıradaki beş kural (birer birer)
Dosya biçimi önerisidir. SPEC.md'yi yalnız çekirdek işi değiştirir.

1. `uzanma_payi` {"kol": 0.70, "bacak": 0.85}
   Yarıçap, kol/bacak hareketi istenirken bu değere çıkar. Yeni sensör istemez.
   Sınama: kol kapalıyken 0,55 m'den geçer; el sallama komutunda aynı yerde "dur"; alan kenarında kol içeri giremez.
2. `sorumlu_baglantisi` {"en_cok_sessizlik": 2.0}
   Sorumlunun cihazından düzenli "buradayım" gelmezse kontrollü dur; geri gelince kendiliğinden başlamaz.
   Sınama: 1,9 sn geçer, 2,1 sn durur, eski mesajın tekrarı sayılmaz. Örnek: Spot'un kalp atışlı durdurması.
3. `hareket_kilidi` {"izinli": ["yuru","el_salla"], "bos_alan": 2.0}
   Listede olmayan adlı hareket reddedilir; listedeki de çevrede boş alan yoksa başlamaz.
   Sınama: "tekme" ret, bilinmeyen ad ret, 1,9 m'de insan varken "el_salla" ret.
4. `temas_kilidi` {"esik": ölçülecek}
   Darbe algılanınca dur ve bir insan onaylayana kadar kilitli kal. Eşik gerçek robotta ölçülmeden değer verilmez.
   Sınama: tek örneklik gürültü durdurmaz, gerçek darbe durdurur, yeni komut kilidi açmaz.
5. `denge_onkosulu` {"ayak_temasi": true, "en_cok_egim": ölçülecek}
   Ayak yerde değilse veya robot düştüyse hareket başlamaz.
   Sınama: askıda ret, düşünce ret, temas verisi yoksa ret.

## Doğrulayamadıklarımız
ISO 3691-4'ün sayıları; TS 15066 kuvvetleri ikincil kaynaktan; 1X'in kendi belgesi; Temi; Tianjin robotunun modeli.
Pudu/Keenon'un okuduğumuz kılavuzlarında sanal duvar geçmiyor, ama başka belgelerinde olabilir.
