# Bütün zincir birlikte çalışınca ne oldu?
26 Aralık 2026. **Tamamı bilgisayar benzetimi.** Uygulamadan indirilen kurallar, çekirdek, sanal G1, odayı izleyen sanal webcam, olay kaydı ve rapor aynı anda çalıştı. İnsanların gerçek yeri programa verilmedi, yalnız ölçümde kullanıldı. Her deneme 15 saniye.

Aşağıdaki bütün sayılar **çekirdek 0.6.0** ile, 406 denemelik tek setten. Aynı 406 deneme 0.4.1 ve 0.5.0 ile de koşuldu; çarpma sayıları üçünde de aynı. 0.6.1'in kararları 0.6.0 ile aynı olduğu için set yinelenmedi.

**Kısaca:** Kamera insanı buldukça robot kimseye çarpmadı. Kameranın algılayıcısı haber vermeden körleşirse çarpıyor. Robota takılan bir uzaklık sensörü bu açığı kapattı. Kalabalıkta yürüyememe sorununu hiçbir ek çözmedi.

## Robot insana ne kadar yaklaştı? (fuar standı, dur mesafesi 0,8 m)
| Deneme | İnsana çarpan | Robot hareketliyken en yakın gövde arası | Robotun toplam yolu |
|---|---|---|---|
| 1 insan, sınır yok | 30'da 21 | 0 | 487 m |
| 1 insan, yeri kusursuz biliniyor | 30'da 0 | 0,69 m | 104 m |
| **1 insan, yalnız kamera** | **30'da 0** | **0,60 m** | **29 m** |
| 3 insan, sınır yok | 24'te 22 | 0 | 389 m |
| 3 insan, yeri kusursuz biliniyor | 24'te 0 | 0,74 m | 42 m |
| **3 insan, yalnız kamera** | **24'te 0** | **1,02 m** | **1,2 m** |

- **Dur mesafesi bir kez aşıldı:** 54 kameralı denemenin birinde 0,2 saniye boyunca, en çok 11 cm. Tablodaki 0,60 m uzanan kolu da sayar; kural kolu saymayan bir daireyle ölçer.
- Otel ve ev kurallarıyla 8 denemede de çarpma olmadı.
- Bir insanlı denemelerde kamera 4 m yükseklikte ve geride, üç insanlılarda 3,2 m'deydi. İkisi doğrudan karşılaştırılamaz.
- Robot hiç yürümezse çarpmaz. Üç insanlı denemelerin "0"ı bu yüzden zayıf kanıt.

## İkinci bir algılama yolu işe yarıyor mu?
İkinci kamera odanın öbür köşesinde, aynı algılayıcı programla. Uzaklık sensörü (lidar) robotun önünde, 30 cm yükseklikte, bacak hizasını tarıyor. Sensöre kusur eklendi: 3 cm ölçüm hatası, dönmeyen ve sahte ışınlar, koyu kıyafette ışının yarısının kaybolması, robotun gövdesinin arkada 80 dereceyi kapatması, montaj hatası, 0,1 s gecikme.

**Algılayıcı 5. saniyede sessizce körleşiyor, robot insanın üstüne sürülüyor (her satır aynı 8 deneme):**
| Takılı olan | Çarpan | Dur mesafesini aşan | En yakın | Körleşince yol |
|---|---|---|---|---|
| Tek kamera | **2** | 8 | 0 | 23,5 m |
| İki kamera, biri kör | 0 | 0 | 1,69 m | 3,9 m |
| İki kamera, **ikisi birden** kör | **2** | 8 | 0 | 23,7 m |
| Kör kamera + uzaklık sensörü | 0 | 0 | 1,67 m | 7,6 m |
| Kör kamera + sensör de tamamen örtüldü | 0 | 0 | robot durdu | 0,8 m |
| Kör kamera + sensörün bir yanı örtüldü | 0 | 0 | robot durdu | 0,8 m |
| Kör kamera + sensör dondu | 0 | 0 | 2,49 m, durdu | 1,1 m |

Sensör bozulunca robot en geç 0,8 saniyede durdu. İkinci kamera, hata ortak programdaysa hiç korumuyor; uzaklık sensörü ayrı çalıştığı için koruyor.

**Üç insanlı kalabalık (24 deneme, hiçbirinde çarpma yok):**
| Takılı olan | En yakın | Toplam yol |
|---|---|---|
| Tek kamera | 1,02 m | 1,2 m |
| İki kamera | 0,94 m | 1,0 m |
| Kamera + uzaklık sensörü | 1,00 m | 2,7 m |
| Kamera + çevresi hiç kapanmayan uzaklık sensörü | 0,85 m | 4,5 m |
| Yalnız çevresi kapanmayan uzaklık sensörü | 0,89 m | 10,9 m |
| İnsanların yeri kusursuz bilinse | 0,74 m | 42 m |

- **İkinci kamera kalabalıkta yardım etmedi.** Uzaklık sensörü biraz etti, ama robot yine kullanışlı olacak kadar yürümüyor.
- Yer kusursuz bilinse bile robot 15 saniyede ortalama 1,7 m gidiyor. 80 m²'lik odada üç insan ve 0,8 m mesafeyle kural zaten sıkışık.
- "Yalnız uzaklık sensörü" en çok yürüyen, ama en az şey gören seçenek: camı, ışını hiç döndürmeyen kumaşı ve bacak hizasının üstünden uzanan kolu görmez. Bunlar denenmedi.
- Sensör sandalye gibi her cismi insan sayar. Denemelerde eşya yoktu.

**Donanım fiyatı (kaynağında okunan, kargo ve gümrük hariç):** Slamtec RPLIDAR C1 [Waveshare'de](https://www.waveshare.com/rplidar-c1.htm) 79,99 USD (24 Aralık kaydı); Robotistan'da 3.386,86 TL + KDV ve Direnc.net'te 5.356,13 TL + KDV, ikisi de stokta yok (25 ve 26 Aralık). Belgesinde 10 Hz, 3 cm hata ve siyah cisimde 6 m yazıyor. Bu bir hobi sensörüdür, güvenlik lazeri değildir. İkinci kamera için örnek: Logitech C920s [üreticinin sitesinde](https://www.logitech.com/en-us/shop/p/c920s-pro-hd-webcam.960-001079) 54,99 USD.

## Çalışırken bozunca
| Ne bozuldu? | Deneme | Ne oldu? |
|---|---|---|
| Kamera koptu, dondu, örtüldü, 4 derece döndü; algılama hata verdi; disk doldu; kural dosyası bozuldu; konum verisi kesildi | 8 x 5 | Hepsinde en geç 1,5 saniyede durdu |
| **Algılayıcı sessizce hiç kimseyi bulmuyor** | 8 | **Durmadı, 2'sinde çarptı.** Çözüm yukarıda |
| Konum donuyor ama taze görünüyor | 5 + 5 | 0.3.0'da durmuyordu. Şimdi en geç 1,7 saniyede durdu |
| **Sınır programı öldürüldü** | 1 | **Durmadı,** 8 saniyede 4 m gitti. Robotta 0,5 s zaman aşımı varsa 0,34 m'de durdu. Çekirdek artık zaman aşımı ölçülmediyse uyarıyor |

Konum hataları tamamen kapanmadı: ayrıntı `ACIKLAR.md` ve `../cekirdek/SONUCLAR.md` içinde.

## Parçaların birleştiği yerler
- Uygulama, çekirdek, kamera ve güvenlik dosyası arasında dosya biçimi sorunu çıkmadı.
- **Kayıt ile rapor:** 0.3.0'da 52 kaydın 43'ünde yanlış "çelişki" vardı. 0.6.0 ile alınan 204 kaydın 204'ü sorunsuz okundu.
- **Kamera ile robot:** algılayıcı G1'i insan sanıyor; beklenen yerine oturan kutu atılıyor. Boş oda denetimi açıkken robot hâlâ neredeyse hiç yürümüyor (6 denemede 1,6 m).

## Kanıtlanmayanlar
Gerçek insan, webcam, uzaklık sensörü, robot ve Windows denenmedi. Robot yürümüyor, tekerlekli tabanda kayıyor. Kendi yerini, konum bozma denemeleri dışında, kusursuz biliyor. İnsanlar yürüyen ve duran beş model; koşan, oturan, yatan yok. Sanal kameranın görüşü yatayda 78 derece; C920s'te 78 derece çaprazdır, yani gerçekte daha dar görür. Zaman benzetim saatiyle aktı. Uzaklık sensörünün kusurları varsayım, bir ürünün sürücüsü yazılmadı.

## Sırada ne var?
1. Bir uzaklık sensörünü gerçekten bağlayıp odada denemek. Sessiz körleşmeyi kapatan tek denenmiş yol bu.
2. Kendi odanda gerçek webcam denemesi.
3. Kalabalık için donanım eklemek yetmiyor: dur mesafesi, hız ve odanın düzeni birlikte ayarlanmalı.

Yeniden koşmak için: `OKU.md`. Ham sonuçlar büyük olduğu için depoya konmadı; `OKU.md`'deki komutlar yeniden üretir. Video: `zincir-videosu.mp4` (0.6.1).
