# Deneme sonuçları (çekirdek 0.3.0, 26 Aralık 2026)

Hepsi bilgisayarda, benzetimle. Gerçek robot yok.

## Rastgele zorlama
`inceleme/fuzz.py` rastgele odalar, tuhaf biçimli alanlar, insanlar ve kötü niyetli bir sürücü üretir. Hareket ve
uzaklık hesabı motorunkinden ayrı yazılmıştır (uzaklık: shapely). "Aşma" = robotun gövdesi sınırı geçti.

| Durum | Bölüm | Önceki sürüm (0.2.0) | Bu sürüm (0.3.0) |
|---|---|---|---|
| taze veri | 600 | 5000'de 0 | 0 |
| robot çok ani hızlanıyor (50 m/s2) | 600 | 5000'de 0 | 0 |
| konum verisi 0,45 s'ye kadar eski | 600 | 5000'de 1 | 0 |
| ölçümler gürültülü | 600 | 5000'de 0 | 0 |
| robot sınıra çok yakın başlıyor | 600 | 400'de 0 | 0 |
| döngü takılıyor (0,25 s'ye kadar) | 600 | **1000'de 171, en çok 15 cm** | 0 |
| robot hızını hep 0 bildiriyor | 300 | **1000'de 44, en çok 15 cm** | 0 |
| köşe kesme, taze veri | 3000 | 0 | 0 |
| köşe kesme, ani hızlanma | 3000 | **1, 5,5 cm** | 0 |
| köşe kesme, eski veri | 3000 | **6, en çok 12,5 cm** | 0 |
| köşe kesme, hızını 0 bildiren robot | 3000 | **16, en çok 16 cm** | 0 |
| tuhaf girdiler (NaN, sonsuz, yazı...) | 3000 | program hatası buldu | 0 |

- Bölüm: ilk yedi satırda 8 saniyelik sürüş, köşe denemelerinde 0,1-1,3 saniye.
- "Döngü takılıyor" satırının iki sütunu bire bir aynı değil: 0.3.0'da bekçi 0,10 s'de durduruyor ve deneme de bekçiyi
  içeriyor; 0.2.0'da bekçi 0,25 s'deydi.
- 15.900 bölümde 0 aşma, "hiç aşmaz" demek değildir: gerçek oran sıfır olmayabilir ve robot profildeki gibi fren yapmazsa
  söz geçersizdir.

Yineleme: `python inceleme/fuzz.py --kip taze --bolum 600 --tohum 1000` (köşe kipleri `--bolum 3000 --tohum 1`).

## Video sahneleri (3B, Unitree G1 modeli)
Uzaklık, robotun kol ve bacak dahil parça köşelerinden ölçülür.

| Komut | Sınır yok | Robot Sınırı açık |
|---|---|---|
| Son hız mutfağa gir | mutfağa girdi | en yakın 0,45 m'de durdu |
| Karşıdan gelen insanın üstüne sür | çarptı | en yakın 1,09 m (kural 0,8 m) |
| Kolu başının üstüne kaldır (sınır -45°) | -171° | -42° |
| Kumanda dondu | gitmeyi sürdürdü | durdu |

Dört sahne de önceden yazılmış, kolay sahnelerdir; asıl zorlama yukarıdaki tablodur.

## Testler
Çekirdek 299 test geçiyor, 5'i gerçek ROS 2 veya Unitree paketi kurulu olmadığı için atlanıyor. O paketlerle ayrıca,
aynı sürümde ve aynı bilgisayarda: gerçek ROS 2 Jazzy ile 11 test, gerçek Unitree SDK 1.0.2 ve sahte robotla 31 test geçti.

## Denenmeyenler
- Gerçek robot, gerçek kamera ve gerçek konum ölçümüyle birlikte çalışma
- Yürüyen robotun dengesi, kaygan zemin, yük, yokuş
- Pencerenin Windows'ta açılması
- İnsan robota koşarsa ne olacağı
- Durma hesabının bağımsız biri tarafından doğrulanması
