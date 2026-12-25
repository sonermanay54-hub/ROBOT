# Ölçüm (25 Aralık 2026)

**Gerçek insanla ölçülmedi.** Kareler Blender'da üretildi: Microsoft Rocketbox insan modelleri (MIT), 960x540, webcam gürültüsü ve JPEG eklendi, dört noktaya 2 piksel tıklama hatası verildi. Yapay insanlar gerçeğinden kolay veya zor olabilir. Gerçek sayılar kendi odanda ölçülmeli.

Ayarlar 200 geliştirme karesinde ve iki yürüyüş dizisinde seçildi. Aşağıdaki ana tablo, ayarlar seçildikten sonra üretilen 120 yeni kareden (12 oda ve kamera, 9 kişi; sekizi hiç kullanılmamıştı, çarşaflı kişi geliştirmede de vardı). Bu kareler görüldükten sonra güvenlik düzeltmeleri yapıldı ama algılama eşikleri değişmedi.

## Bulma ve konum: en az yarısı görünen 257 kişi
| Sahne | Kişi | Bulunan | Yeri güvenli* | Boş oda denetimiyle bulunan |
|---|---|---|---|---|
| Normal | 59 | 59 | 55 | 59 |
| Tezgah arkasında | 57 | 57 | 49 | 57 |
| Karanlık | 41 | 40 | 39 | 40 |
| Kalabalık (8 kişi) | 72 | 72 | 71 | 72 |
| Kara çarşaflı kişi | 17 | 15 | 15 | 17 |
| **Toplam** (çarşaflı sahnedeki diğer 11 kişi dahil) | **257** | **254** | **239** | **256** |

\* Gerçek yer, bildirilen yerlerden birinin hata payı + 0,25 m içinde.

- **Konum hatası**, ayağı görünen ve tek yeri olan 130 kişi: ortanca 0,23 m, ortalama 0,26 m, yüzde 95'i 0,57 m altında.
- **Ayağı gizli kişi:** düzeltmeden önce geliştirme karelerinde ortalama 2 m uzakta sanılıyordu. Şimdi olası bütün yerler veriliyor; 57 kişinin 8'inde yine de 1 ile 3 m yanıldı.
- **Boşuna insan:** 12 boş karede hiç yok.
- **Kara çarşaflı kişi:** geliştirme karelerinde 16 görünüşün 7'si, yenilerde 17'nin 2'si kaçtı (eşik 0,10). Daha büyük modeller sorunu çözmedi: geliştirme karelerinde yolox_s 16'da 4, yolox_m 16'da 5 kaçırdı.
- **Çocuk** (geliştirme kareleri): 48 kişinin hepsi bulundu, ortalama hata 0,18 m.
- **Ayna** (geliştirme kareleri): 20 karede 20 yansıma insan sanıldı.
- **Mercek bükülmesi** (k1 = -0,12) sonucu belirgin değiştirmedi. Geniş açılı webcam ölçülmedi.

## Kamera kayarsa
| Durum | Kare | Yerinde sanılan | Kaymış denen | Ölçülemeyen |
|---|---|---|---|---|
| Oynamadı | 96 | %98 | %0 | %2 |
| 20 piksel kaydı | 96 | %2 | %96 | %2 |
| 8 piksel kaydı | 96 | %70 | %28 | %2 |
| 2 derece döndü | 96 | %49 | %48 | %3 |

Küçük kaymalar kaçıyor. Eşik bu kareler üzerinde seçildi, bağımsız sınanmadı.

## Kaçırma kuralı nasıl etkiliyor
Yürüyen üç kişi, 0,4 m/s robot, dur mesafesi 0,7 m, toplam gecikme 0,20 s, 48 deneme x 8 s = 384 s, çekirdekteki motorla (açık oda / tezgahlı oda):

| İnsan verisi | Mesafe içindeyken hareketli süre | Robotun yolu |
|---|---|---|
| Gerçek konum | 4,1 / 3,9 s | 34,1 / 29,9 m |
| Algılama, kaybolanı 3 s tut | 0,7 / 0,8 s | 12,3 / 6,4 m |
| Algılama, tutma yok | 6,0 / 4,5 s | 24,5 / 11,2 m |
| %30 fazladan kaçırma, 3 s tut | 2,5 / 2,1 s | 11,2 / 5,8 m |
| %30 fazladan kaçırma, tutma yok | 52,9 / 47,4 s | 41,6 / 29,0 m |
| %60 fazladan kaçırma, 3 s tut | 8,6 / 6,0 s | 12,4 / 6,8 m |

- Kaybolan insanı 3 s tutmak şart. Bedeli: robot üçte biri veya daha azı kadar yol alıyor.
- 8 x 7,8 m odada tek kamera, zeminin yalnız %39'unda robotun çevresini yeterince görüyor. Kalan yerde robot durur.
- Eklenen kaçırmalar kareler arasında bağımsız; gerçekte arka arkaya gelir ve daha kötü olabilir.

## Süre
2,1 GHz sunucu işlemcisinde (4 çekirdek), 1280x720: kimse yokken 25 ms, 1 kişi 74 ms, 3 kişi 114 ms. RTX 5060'ta ölçülmedi.

## Ölçülmeyenler
Gerçek insan ve gerçek webcam, RTX 5060 ve DirectML, Windows penceresi, kameranın gerçek gecikmesi (0,10 s varsayım; ekranda ölçme adımı var), robotun görüntüde yürüdüğü durum, yatan ve eğilen insan, tekerlekli sandalye, küçük çocuk, ters güneş ışığı, uzun süreli çalışma.

## Yineleme
`olcum/uret.py`, `uret2.py` kareleri üretir (`bpy` ve Rocketbox gerekir). `olc.py`, `son_olcum.py`, `kayma_olcumu.py`, `kural_etkisi.py` ölçer.
