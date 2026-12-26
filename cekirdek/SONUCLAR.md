# Deneme sonuçları (çekirdek 0.7.0, 26 Aralık 2026)

Hepsi bilgisayarda, benzetimle. Gerçek robot yok. 0.7.0 yalnız robot bağlantılarına ikinci konum kaynağı ekledi; karar hesabı 0.6.1 ile aynıdır,
aşağıdaki zorlama sayıları 0.6.0 ve 0.6.1 ile alındı.

**Düzeltme:** Donma koruması üç kez eksik çıktı, her seferinde deneme o durumu hiç üretmediği için sonuç temiz görünmüştü.
0.3.0 yalnız konum doğruyken denenmişti. 0.4.0 dosdoğru sürüşte donunca duvarı 8000'de 10 kez (en çok 4,3 cm) geçti. 0.4.1 bir duvarın
dibinde donunca öbür duvarı geçebiliyordu: aşağıdaki sınır dibi denemesinde 4000'de 98 kez, en çok 53 cm. 0.5.0'da koruma baştan
tasarlandı ([belgeler/hesap.md](belgeler/hesap.md)). 0.5.0 de yalnız tam donmaya dayanıyordu: tek ekseni donan konumda 600'de 3, 3 cm titreyerek
donanda 400'de 20 kez sınır aşıldı. 0.6.0'da "tek eksen
donması yakalanıyor" yazmıştık; başka sahnelerde denenince seyrek de olsa geçtiği görüldü (aşağıda). Bu geçmiş yüzünden "0" sonuçlarını yazılı koşullarıyla okuyun.

`inceleme/fuzz.py` rastgele odalar, tuhaf biçimli alanlar, insanlar ve kötü niyetli bir sürücü üretir. Hareket ve uzaklık hesabı
motorunkinden ayrı yazılmıştır (uzaklık: shapely). "Aşma" = robotun gövdesi sınırı geçti.

## 1. Konum doğruyken: 17.100 bölümde 0 aşma
Koşullar: bildirilen konum ve yön doğru (gürültü en çok 2 cm), robot profildeki gibi fren yapıyor ve gecikiyor, duran insanlar.

| Durum | Bölüm | Aşma |
|---|---|---|
| taze veri / çok ani hızlanan robot / 0,45 s'ye kadar eski veri / gürültülü ölçüm | 4 x 600 | 0 |
| sınıra çok yakın başlangıç / döngü 0,25 s'ye kadar takılıyor | 2 x 600 | 0 |
| ağır kalkan robot / görünmez engele dayanan robot | 2 x 600 | 0 |
| robot hızını hep 0 bildiriyor | 300 | 0 |
| köşe kesme (taze, ani, eski veri, hızını 0 bildiren) | 4 x 3000 | 0 |

Ayrıca 3000 tuhaf girdi bölümünde (NaN, sonsuz, yazı) hata yok; 20.000 rastgele biçimde uzaklık hesabı shapely ile aynı.

## 2. Konum yanlışken
| Ne bozuk | Bölüm | Aşma |
|---|---|---|
| Konum ve yön yolda donuyor, sürücü sürekli yön değiştiriyor | 600 | **0** |
| Robot dosdoğru sınıra giderken konum rastgele bir anda donuyor | 8000 | **0** |
| Robot sınır dibinde başlıyor (aşağıya bak), konum herhangi bir anda donuyor | 20.000 | **0** |
| Yön baştan 30 ile 180 derece arası yanlış | 600 | **15** (0.5.0'da 10), en çok 29 cm (robot daha hatayı belli edecek kadar yürümeden sınıra vardı) |
| Konum baştan 5 ile 50 cm kaymış | 600 | **83**, en çok 37 cm. Motor bunu **göremez**; ikinci bir konum kaynağı gerekir |

**Sınır dibi denemesi:** bir duvarın dibi, köşe, iki yasak alan arasındaki dar geçit ve çıkmaz, yasak alan kenarı ve iç köşesi, tek veya iki
izinli alan, insan yanı, insan ve duvar birlikte, rastgele biçimler. Robot sınıra 0,4 cm'den 60 cm'ye kadar yakın başlar. Konum başta ya da
0 ile 6 s arasında donar; yön de donabilir ya da canlı kalır; hız doğru, sıfır veya son değerinde bildirilir; donan yer 5 mm titreyebilir; veri 0,2 s'ye
kadar eski olabilir. Sürüş düz, dönerek, dur kalk, zikzak veya rastgele. Aşma, robotun **gerçek** yerinden ölçülür.
Koşullar: donmadan önce konum doğru, donduktan sonra yer en çok 5 mm titriyor, insanlar duruyor, robot profildeki gibi fren yapıyor.
0.5.0'da koşulları biraz bozunca da (robot komuttan %10 ve %20 hızlı ya da %20 yavaş, daha hızlı ve geç tepki veren robot, geç duran dönüş) 800'er
bölümde 0 aşma çıkmıştı; bu yan deneme 0.6.0'da yinelenmedi.

### Yarım hatalar: tek kaynak ve iki kaynak
Aynı 1000 bölüm iki kez sürüldü: yalnız bozuk konumla, ve yanında bağımsız ama kayan bir odometriyle (ölçekte ve dönüşte en çok %2 hata, metrede en
çok 0,6 derece yön kayması, 3 mm gürültü). 12 saniyelik bölümler, kötü niyetli sürücü, duran insanlar. Odometri gerçek yerden başlıyor.

| Konumdaki hata | Tek kaynak, aşma | İki kaynak, aşma |
|---|---|---|
| tek ekseni donuyor | 0, **ama başka sahnelerde geçiyor**, aşağıya bak | 0, başka sahnede 4000'de 1 |
| donuyor ve 3 cm titriyor | 0 | 0 |
| 0,5 s geç geliyor | **23**, en çok 4 cm | 0 |
| 1 s geç geliyor | **49**, en çok 37 cm | 0 |
| yer değişimini ve hızı eksik gösteriyor (%0 ile %80'i) | **126**, en çok 205 cm | 0 |
| saniyede 5 ile 30 cm başka yöne akıyor | **75**, en çok 74 cm | 0 |
| baştan 30 ile 60 cm kaymış | **276**, en çok 45 cm | 0 (hepsinde durdu) |
| baştan 5 ile 30 cm kaymış | **159**, en çok 18 cm | **18**, en çok 8 cm |
| yön 5 ile 25 derece yanlış | **7**, en çok 7 cm | 0 |
| yön 30 ile 180 derece yanlış | **146**, en çok 52 cm | 0 (hepsinde durdu) |
| **iki kaynak da** baştan aynı 30 ile 60 cm kaymış | | **326**, en çok 47 cm |
| hata yok | 0 | 0 |

**Tek eksen ya da yalnız yön donunca: çoğu zaman yakalanır, her zaman değil.** Yukarıdaki bölümlerin bir kısmında olmayan üç sahne ayrıca denendi: boş oda,
ortada yasak alan, L biçimli izinli alan; sürücü yarısında bir hedefe gidiyor.

| Donan | Tek kaynak, aşma | İki kaynak, aşma |
|---|---|---|
| konumun yalnız x'i ya da y'si | 4000'de **16**, en çok 25 cm | 4000'de **1**, 1 cm |
| yalnız yön, dönüş hızı da 0 görünüyor | 4000'de **7**, en çok 20 cm | 2000'de 0 |
| konumun tamamı, 3 cm titreyerek | 2000'de 0 | 1000'de 0 |
| konumun tamamı | 2000'de 0 | |

Başka tohumlarla yapılan ayrı ölçümler de aynı yönde: tek eksende 2050'de 9 (en çok 9 cm) ve 2100'de 8 (en çok 11 cm), yönde 960'ta 3 (en çok 7 cm).
Neden: donmayan eksendeki ilerleme gerçek görünür ve robotun nereye gittiğini tam söylemez; kalan belirsizlik bazen eksik hesaplanır.

- **Tek kaynakla denemelerde hep yakalanan:** tam donma ve 3 cm'ye kadar titreyen donma.
- **Çoğu zaman yakalanan, bazen geçen:** tek eksen donması, yalnız yön donması. 5 cm titreyen donmada ayrı bir denemede 400'de 2 aşma (2 cm) kaldı.
- **İkinci kaynak isteyen:** geç gelen, eksik gösteren, akan, kaymış konum, yanlış yön ve yukarıdaki iki yarım donma.
- **Hiçbirinin yakalamadığı:** iki kaynağın paylaştığı hata, örneğin odometrinin başlangıç yerini bozuk konumdan alması. 30 cm'nin altındaki kayma da tam kapanmıyor.
- İkinci kaynak yalnız benzetimde denendi. ROS 2 bağlantısı 0.7.0'dan beri onu okuyabiliyor, gerçek ROS 2 ile ama sahte
  robotla sınandı; odometrisi daha çok kayan ya da
  ayağı kayan robotta sonuç değişir.

Sıradan sürüşte (200'er bölüm) bozulma 200'de 200 yakalandı. Yakalanana kadar robot, donan konumda ortalama 37 cm (en çok 78 cm),
yanlış yönde ortalama 48 cm (en çok 1,87 m) gitti; durması için fren yolu ayrıca eklenir. Küçük yön hatası geç yakalanır: 0.5.0'da 15 derecede
6,3 m'ye kadar, 10 derecede hiç (12'şer deneme).

## 3. Boş yere durma
Yukarıdaki denetim sağlam robotu da durdurabilir. Sıradan sürüş: noktadan noktaya git, dur, yerinde dön, geri çık. 60 saniyelik 200 bölüm.

| Robot | Konum kilidiyle boş yere duran |
|---|---|
| sağlam robot | 200'de 0 |
| gidişin %15'ini kaybeden, yönü ağır sapan robot | 200'de 0 |
| yönü 3 derece yanlış ölçülen robot | 200'de 0 |
| yanında kayan odometri olan robot (%2 ve %5 hatalı, ayrı ayrı) | 2 x 200'de 0 |
| ağır kalkan robot (0,4 s bekler, 0,4 m/s2), değerleri profile **yazılmış** | 200'de 0 |
| aynı ağır robot, profil **ölçülmeden** varsayılanla | **200'de 185** |
| görünmez engele dayanan robot | 200'de 115 (engele hiç denk gelmeyenler durmadı) |

- Sınır dibinden uzağa sürülen sağlam robot (yukarıdaki sahneler, yarısında önce 3 s sınıra yaslanarak): 4081 bölümün 2'sinde kımıldamadı (0.5.0'da
  1), ikisi de insanlı sahnelerde. Konum kilidi hiç çıkmadı. 
- Sağlam robotta kör yol 60 cm'lik kilit eşiğine en çok 48 cm'ye kadar yaklaştı (0.5.0'da 37 cm): boş yere kilit çıkmadı ama pay azaldı.
- Demek ki `gecikme` ve `hizlanma` ölçülmeden kullanılırsa robot sık sık durur. Güvenli taraf, ama can sıkıcı.
- Engele dayanan robotla donmuş konum dışarıdan aynı görünür, ikisinde de birinin bakması istenir.
- Durdur düğmesinden ya da susan kumandadan sonra (0,2 ile 10 s arası beklemeyle denendi) sağlam robot kilitlenmeden devam ediyor. 0.4.0'da
  3 saniyeden uzun beklemede boş yere kilitleniyordu.
- Komutu saniyede birkaç kez ters çeviren kötü niyetli sürücüde sağlam robot da kilitlenir (taze veride 600'de 134, 0.5.0'da 122; yarım hata denemesinin sağlam robotunda 1000'de 6).

## 4. Bağlantı takılınca
Gerçek zamanda 60 deneme, 48'inde robota giden çağrı 0,2 ile 1 s takıldı. Durdur düğmesi hiç beklemedi, "dur" en geç 0,2 s'de ayrı yoldan
gitti, takılma bitince eski komut son söz olmadı. **Ağın kendisi koptuysa ya da program öldüyse "dur" da gitmez;** robotun kendi zaman aşımı şarttır.

## 5. Bütün zincirle yeniden (sanal G1, `butun/`)
Konum donması 3 denemede 3 kez yakalandı. İnsanların yeri bilinirken 12 denemede çarpma yok, boş yere konum kilidi yok. Kameralı denemeler
burada bu sürümle koşulmadı; bkz. `butun/SONUC.md`, hangi sürümle yapıldığı orada yazar.

İnsan arkadan yetişirse robot, dur mesafesinin içinde kısa süre hareketli kalabilir: 1,4 m/s'de 0,20 s, 1,6 m/s'de 0,35 s.

Yineleme: `python inceleme/fuzz.py --kip taze --bolum 600 --tohum 1000`. Köşe kipleri `--bolum 3000 --tohum 1`, sıradan sürüş
`--kip olagan --bolum 200 --tohum 5000`, sınır dibi `--kip yer_donma --bolum 20000 --tohum 100001`,
yarım hatalar `--kip tek_eksen` ya da `iki_eksen` (hepsi dosyanın başında yazılı) `--bolum 1000 --tohum 5000`,
üç sahneli yarım donma `python uygulama/test/cekirdek_bulgu/kismi_donma.py eksen 0 11 1000 alan` (tohum 11 ile 14), iki kaynaklısı `inceleme/kismi_donma_iki.py`. 0 aşma "hiç aşmaz" demek değildir: gerçek oran sıfır olmayabilir.

## Video sahneleri (3B, Unitree G1 modeli)
Uzaklık, robotun kol ve bacak dahil parça köşelerinden ölçülür.

| Komut | Sınır yok | Robot Sınırı açık |
|---|---|---|
| Son hız mutfağa gir | mutfağa girdi | en yakın 0,47 m'de durdu |
| Karşıdan gelen insanın üstüne sür | çarptı | en yakın 1,10 m (kural 0,8 m) |
| Kolu başının üstüne kaldır (sınır -45°) | -171° | -42° |
| Kumanda dondu | gitmeyi sürdürdü | durdu |

Dört sahne de önceden yazılmış, kolay sahnelerdir; asıl zorlama yukarıdaki tablolardır.

## Testler
Çekirdek 485 test geçiyor (Python 3.11 ve 3.13'te; 0.6.0 3.11'de iki ortak vakada saniyede 1 mm'den az sapıyordu), 5'i gerçek ROS 2 veya Unitree paketi kurulu olmadığı için atlanıyor. O paketlerle ayrıca: gerçek ROS 2 Jazzy ile 23 test,
gerçek Unitree SDK 1.0.2 ve sahte robotla 39 test geçti.

## Denenmeyenler
- İkinci konum kaynağı gerçek odometriyle
- Gerçek robot, gerçek kamera ve gerçek konum ölçümüyle birlikte çalışma
- Yürüyen robotun dengesi, kaygan zemin, yük, yokuş
- Pencerenin ve `baslat.bat` dosyasının Windows'ta açılması
- Hareketli insanlarla rastgele zorlama
- Durma hesabının ve konum bekçisinin bağımsız biri tarafından doğrulanması
