# Bütün zincir birlikte çalışınca ne oldu?

> **Güncelleme:** Bu deneme çekirdek 0.3.0 ile yapıldı. Çekirdek ve rapor maddeleri çekirdek 0.4.0'da ele alındı; yeni sonuçlar
> [cekirdek/SONUCLAR.md](../cekirdek/SONUCLAR.md) içinde.

26 Aralık 2026. **Tamamı bilgisayar benzetimi.** Uygulamadan indirilen kurallar, çekirdek 0.3.0, sanal G1, odayı izleyen sanal webcam, olay kaydı ve rapor aynı anda çalıştı. İnsanların gerçek yeri programa verilmedi, yalnız ölçümde kullanıldı. Her deneme 15 saniye.

**Kısaca:** Kamera insanı buldukça robot kimseye çarpmadı. Algılayıcı haber vermeden körleşirse çarpıyor. Kalabalıkta tek kamerayla robot neredeyse hiç yürüyemiyor.

## Robot insana ne kadar yaklaştı? (fuar standı, dur mesafesi 0,8 m)
| Deneme | İnsana çarpan | Robot hareketliyken en yakın gövde arası | Robotun toplam yolu |
|---|---|---|---|
| 1 insan, sınır yok | 30'da 21 | 0 | 487 m |
| 1 insan, yeri kusursuz biliniyor | 30'da 0 | 0,69 m | 105 m |
| **1 insan, yalnız kamera** | **30'da 0** | **0,63 m** | **28 m** |
| 3 insan, sınır yok | 24'te 22 | 0 | 389 m |
| 3 insan, yeri kusursuz biliniyor | 24'te 0 | 0,73 m | 42 m |
| **3 insan, yalnız kamera** | **24'te 0** | **1,02 m** | **1,4 m** |

- **Dur mesafesi bir kez aşıldı:** 54 kameralı denemenin birinde, robot en çok 0,09 m/s ile yavaşlarken 0,15 saniye boyunca, en çok 8 cm. Tablodaki 0,63 m uzanan kolu da sayar; kural kolu saymayan bir daireyle ölçer.
- Otel ve ev kurallarıyla 8 denemede de çarpma olmadı.
- Bir insanlı denemelerde kamera 4 m yükseklikte ve geride, üç insanlılarda 3,2 m'deydi. İkisi doğrudan karşılaştırılamaz.
- Robot hiç yürümezse çarpmaz. Üç insanlı denemelerin "0"ı bu yüzden zayıf kanıt.

## Çalışırken bozunca
| Ne bozuldu? | Deneme | Ne oldu? |
|---|---|---|
| Kamera koptu, dondu, örtüldü, 4 derece döndü; algılama hata verdi; disk doldu; kural dosyası bozuldu; konum verisi kesildi | 8 x 5 | Hepsinde en geç 1,2 saniyede durdu |
| **Algılayıcı sessizce hiç kimseyi bulmuyor** | 8 | **Durmadı. 2'sinde insana çarptı, 8'inde de dur mesafesini aştı** |
| **Konum donuyor ama taze görünüyor** | 5 | **Durmadı.** Ayrı denemede yasak alanın 2,61 m içine girdi, insanın üstünden geçti |
| **Sınır programı öldürüldü** | 1 | **Durmadı,** 8 saniyede 4 m gitti. Robotta 0,5 s zaman aşımı varsa 0,34 m'de durdu |

## Parçaların birleştiği yerler
- Uygulama, çekirdek, kamera ve güvenlik dosyası arasında dosya biçimi sorunu çıkmadı.
- **Kamera ile robot:** algılayıcı robotu insan sanıyordu, robot hiç kımıldamıyordu. Düzeltildi. Boş oda denetimi açıkken robot hâlâ neredeyse hiç yürümüyor (6 denemede 1,5 m).
- **Kayıt ile rapor:** 52 kameralı kaydın 43'ünde rapor aracı yanlış yere "çelişki" dedi. Uygulamanın kendi kaydında olmayan boşluklar gösteriyor.
- Üç bağımsız inceleme yapıldı. Kamera bölümündekiler kapatıldı, öbürleri `ACIKLAR.md` içinde.

## Kanıtlanmayanlar
Gerçek insan, gerçek webcam, gerçek robot ve Windows denenmedi. Robot yürümüyor, tekerlekli tabanda kayıyor ve kendi yerini kusursuz biliyor. İnsanlar yürüyen ve duran beş model; koşan, oturan, yatan yok. Kamera ile algılama gecikmesi 0,22 saniye varsayıldı. Zaman benzetim saatiyle aktı.

## Sırada ne var?
1. Çekirdek: donan konumu fark et, durdur düğmesini bağlantıdan ayır, robotta zaman aşımını şart koş.
2. Kamera: ikinci bir algılama yolu (ikinci kamera veya robotun kendi uzaklık sensörü). Körleşmeyi fark etmenin yolu bu; kalabalıkta kilitlenmeyi de azaltmasını bekliyorum, denenmedi.
3. Kendi odanda gerçek webcam denemesi.

Yeniden koşmak için: `OKU.md`. Ham sonuçlar: `sonuc/`. Video: `zincir-videosu.mp4`.
