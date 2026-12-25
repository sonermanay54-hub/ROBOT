# Çekirdek incelemesi: bulgular (25 Aralık 2026)

**Hüküm: bu haliyle güvenli değil.** Düzgün döngü + taze veri + fren kadar hızlanan robotta sınır aştıramadım.
Veri bayatlayınca, robot çok çabuk hızlanınca, döngü takılınca veya geçit dururken aşılıyor.
İncelenen: `robot_siniri/` (25 Aralık 23:42 kopyası; bağlantılardan yalnız `temel.py`). Yalnız simülasyon.
Ölçü: robot yarıçapı 0,40 m; merkez-sınır uzaklığı 0,40'ın altı = sınır aşıldı.

Kısa örneklerde ortak başlangıç (`cekirdek/testler` içinden çalıştırın):
```python
import sys, time, math; sys.path.insert(0, "../inceleme")
from ortak import *; from robot_siniri import Gecit, Kayit, dogrula
import fuzz
```

## Yüksek

### Y1. Motor, yolda olan komutları unutuyor (köşeden kesme) — `motor.py` `_zarf`
Durma zarfı yalnız ölçülen hıza ve yeni komuta bakıyor. Son `gecikme + veri yaşı` içinde verilmiş, henüz
ölçüme yansımamış komutlar yok sayılıyor. Robot boşlukta ileri koşup sonra yana kırınca, iki komut ayrı ayrı
güvenli görünüyor ama birlikte kutunun köşesine giriyor.
```python
def kose(ivme, yas, cx, ileri):          # yas: veri kaç döngü eski
    c = [[cx,5.52],[cx+3,5.52],[cx+3,9],[cx,9]]
    m = motor(yasak(c), w=20, d=20); r = fuzz.Robot(5,5,0,m.profil,ivme); g = []
    for i in range(ileri+12):
        g.append((r.t,r.x,r.y,r.a,r.vx,r.vy,r.w))
        k = (1.,0.) if i < ileri else (0.,1.)
        z = m.karar_ver(r.t, Durum(*g[max(0,i-yas)]), Komut(*k, t=r.t, sira=i))
        r.ver((z.vx,z.vy,z.wz)); r.ilerle(.05)
    r.ver((0,0,0)); r.ilerle(2)
    return min(fuzz.Polygon(c).distance(fuzz.Point(q)) for q in r.iz)
print(kose(2.0, 9, 5.7, 9))              # 0.213
```
| veri yaşı | hızlanma 0,8 m/s2 | hızlanma 2 m/s2 |
|---|---|---|
| 0 | 0,498 | 0,467 |
| 0,10 s | 0,493 | 0,417 |
| 0,20 s | 0,480 | **0,379** |
| 0,30 s | 0,458 | **0,322** |
| 0,45 s | 0,413 | **0,213** (19 cm aşma) |

Taze veride ivme taraması: 3 m/s2 → 0,444; 5 → **0,397**; 10 → **0,284**. Profilde hızlanma sınırı yok, yani
SPEC bu varsayımı söylemiyor. Yön değiştirmeli komut ararken taze veri ve 2 m/s2'de uzaklık 0,42'ye indi:
0,10 m'lik "konum hatası payı" sessizce bunun için harcanıyor.

**Öneri:** verilen son komutları (an, vx, vy, wz) sakla, zarfa kat. Denenmiş taslak: `zarf_onerisi.patch`.
Aynı tablo onunla en az 0,495; taze veride 10 m/s2 ile 0,502; var olan 139 test geçti; düz duvarda robot yine
0,50 m'de durdu (önce 0,502). Sınırı: `yeniden_degerlendir` içindeki erken "dur" komutu geçmişe yazılmıyor
(temkinli taraf). Kapalı biçimde ispatlanmadı, yalnız denendi. Ayrıca profile azami hızlanma ekleyin.

### Y2. Geçit: eski karar "dur"dan SONRA robota gidebiliyor — `gecit.py` `adim`, `bitir`
Karar ile `uygula` arasında kayıt yazımı var. Yazım takılırsa bekçi `dur` der, yazım bitince eski komut yine
gönderilir. `bitir()` yalnız 1 s bekliyor; ip daha geç uyanırsa komut kapanıştan sonra gider ve arkasından `dur` gelmez.
```python
class R:
    def __init__(s): s.c = []
    def durum_oku(s, t): return Durum(t, 5, 4)
    def uygula(s, *a): s.c.append(("UYGULA", a[0]))
    def dur(s): s.c.append("dur")
class Y:
    def ekle(s, *a): time.sleep(1.5)
r = R(); g = Gecit(motor(), r, Y()); g.komut_ver(1.0, sira=1)
g.baslat(); time.sleep(.2); g.bitir(); time.sleep(1); print(r.c[-2:])   # ['dur', ('UYGULA', 1.0)]
```
**Öneri:** `uygula`/`dur` tek kilit altında; her `dur` bir sayaç artırsın, `uygula` öncesi sayaç değiştiyse,
`_bitti` kurulduysa veya karar 1-2 döngüden eskiyse gönderme. Kaydı ayrı ipe al.

### Y3. Geçit: yavaş sensör okuması bayat veriyi taze sayıyor — `gecit.py:47`
`simdi` okuma BAŞLAMADAN alınıyor. Okuma 2 s sürerse 2 s'lik konum ve komut yaşı 0 görünüyor.
```python
class S(R):
    def durum_oku(s, t): time.sleep(2); return Durum(t, 5, 4)
r = S(); g = Gecit(motor(), r); g.komut_ver(1.0, sira=1); print(g.adim().karar, r.c)  # gecir, UYGULA 1.0
```
**Öneri:** `simdi`yi okumadan sonra al, `uygula`dan hemen önce geçen süreyi bir daha denetle.

### Y4. Döngü gecikirse durma hesabı tutmuyor — `_zarf` (T) ve `gecit._bekci`
Hesap döngüyü hep 0,05 s sayıyor, bekçi ise ancak 0,25 s'de araya giriyor (gerçek saatle 5 ölçüm: 0,250-0,251 s).
Düz duvara 1 m/s ile giderken en az uzaklık, gerçek döngü süresine göre:
0,05 s → 0,499; 0,10 → 0,455; 0,15 → 0,425; 0,20 → **0,375**; 0,25 → **0,335**; 0,30 → **0,275**.
Yineleme: `python fuzz.py --kip atlama --bolum 500 --tohum 1000` → 500 bölümün 85'inde aşma, en çok 9 cm.
**Öneri:** T'de `dongu` yerine bekçi süresini kullan (veya bekçiyi 2 döngüye indir, T'ye o süreyi yaz);
son çağrıdan geçen süre bunu aşarsa daha yavaş başlat.

## Orta

- **O1. 11,6 günden uzun açık kalan makinede her komut "dur".** `_sonlu` 1e6 üstünü reddediyor, saat de buradan geçiyor
  (`motor.py:106`). `motor().karar_ver(1_000_001., Durum(1_000_001.,5,4), Komut(.5,t=1_000_001.,sira=1))` →
  "Sistem saati okunamıyor". `time.time()` ile de aynı. Zarar yönü güvenli, ama robot çalışmaz. Öneri: zaman için ayrı, geniş sınır.
- **O2. Kural yenilenince eklem yeni sınırı aşıyor.** Kol 27 derecede, son hedef daha ilerideyken üst sınır 90'dan 30'a
  indirildi; kol 40,5 dereceye gitti (60 derece/s izleyen kol modeli). Neden: `bas` olarak ölçülen açı yerine 15 dereceye kadar ilerideki
  eski hedef alınıyor, "dur" kararı da eski hedefi yineliyor (`_eklem`, `_durdur`). Öneri: kural değişince
  `_son_eklem`i ölçülen açıyla sıfırla; ölçülen açı sınır içindeyse çıkan hedefi her zaman sınıra kırp.
  ```python
  m = motor(eklem(-45, 90)); a = 0.
  for i in range(80):
      t = i*.05
      if i == 9: m.kurallari_degistir(kurallari_coz(dosya(eklem(-45, 30))))   # a = 27
      k = m.karar_ver(t, Durum(t,5,4,eklemler={OMUZ:a},eklem_t=t), Komut(t=t,sira=i,eklemler={OMUZ:80.}))
      a += max(-3, min(3, k.eklemler[OMUZ]-a))
  print(a)   # 40.5
  ```
  (`from robot_siniri.kurallar import kurallari_coz`)
- **O3. Yön ve hız tutarlılığı denetlenmiyor.** Yön bir döngüde 180 derece sıçrayınca 1 m/s "gecir". Konum her döngü
  0,2 m kayıp (4 m/s) ölçülen hız 0 iken 40 karardan hiçbiri "dur" değil, alarm da aranmıyor.
  Öneri: yön için sıçrama sınırı; konum farkından hız hesapla, bildirilenle çelişirse dur.
- **O4. Hızı doldurmayan bağlantı sessizce "0 hız" sayılıyor** (`Durum` varsayılanı). `--kip hizsiz`: 1000 bölümün 44'ünde
  aşma, en çok 15 cm (robot 50 m/s2 hızlanır). Tek örnek, 2 m/s2: 0,233 m kaldı. Öneri: varsayılan None, None ise dur.
- **O5. Büyük kural dosyası motoru döngüden yavaş yapıyor.** 10 alan x 200 köşe: karar 0,103 s; 50 x 200: 0,565 s (dosya
  kabul ediliyor, döngü 0,05 s). Sonuç Y3/Y4 ile birleşir. 5 x 50: 0,010 s. Öneri: toplam köşe sınırı, kutu ile ön eleme, karar süresini ölç.
- **O6. Kayıtta aynı anahtar iki kez yazılabiliyor.** Bir satırın başına `"karar": "dur", "konum": [99, 99], ` eklemek
  `dogrula(..., mühür, anahtar)` sonucunu bozmuyor (Python son değeri alır); insan veya başka okuyucu ilkini görür.
  Öneri: `dogrula` içinde yinelenen anahtarı reddet; ham satır, yeniden yazılan satıra bayt bayt eşit olmalı.
- **O7. Disk bir an dolarsa kayıt kalıcı bozuluyor.** Yazılamayan satır arabellekte kalıyor, sonra iki satır aynı
  `onceki_ozet` ile yazılıyor. Dosya boyu sınırıyla denendi: sonuç "önceki satırla bağ kopuk", `Kayit(yol)` yeniden açılmıyor.
  Öneri: arabelleksiz (`buffering=0`) yaz, hata olunca son sağlam boya `truncate` et.

## Düşük

- **D1.** `karar_ver(10**400, ...)` OverflowError fırlatıyor; söz "asla hata fırlatmaz". `_sonlu(simdi)` try dışında (`motor.py:208`); geçit döngüsü bunu yakalıyor.
- **D2.** `yeniden_degerlendir` yalnız sıra ve zamana bakıyor: vx=0,1 kabul edilmişken aynı sıra/zamanla vx=-1, wz=1 geçti. Kurallar yine uygulanıyor. Öneri: `komut == son_komut`.
- **D3.** Çok büyük tek bir sıra no (2**60) veya yeniden başlayan kumanda sonrası her komut "Eski komut" oluyor; sıfırlama yolu yok. `komut_ver()` sıra verilmezse de hep dur.
- **D4.** Taban "dur" iken motor eklem hedefini ilerletiyor ama geçit yalnız `dur()` çağırıyor: hedef robota gitmiyor, kol duvar dibinde kilitli kalıyor.
- **D5.** `devam()` bir `adim` ortasında gelirse durdurmadan önceki komut bir döngü gidiyor (1,0 m/s gönderildi).
- **D6.** `insanlar` bir üreteçse ikinci bakışta boş sayılıyor ("Sınır yok"); `{}` de "kimse yok" oluyor. Öneri: yalnız tuple/list kabul et.
- **D7.** Saat dilimli `datetime` (UTC) yerel sayılıyor: 22:30 TR, 19:30 UTC verilince gece kuralı uygulanmadı. Öneri: dilimli saati reddet veya çevir.
- **D8.** Kapanışta yazılmamış `tekrar` sayısı kayboluyor (20 adımdan 19'u). Aynı kural sürerken 1 s içinde değişen istek ve uygulanan hız da yazılmıyor.
- **D9.** Dönmeyi kesmeyen (wz=1) veya komutun tersine giden robot için alarm yok; SPEC alarmı "robot komuta uymuyor gibi" diye anlatıyor.

## Tasarım sınırları (hata değil)

- Sınıra 0,45 m kala, hız ölçümü 0,05 m/s gürültülüyse robot uzaklaşırken bile kararların %28,5'i "dur"; 0,55 m'de %0.
- İnsan bir karede kaybolursa hemen tam hız: 1,0 / 0,0 / 1,0... Algılamada kısa süre bellek gerekir.
- Robotun kendisi insan listesine girerse hep durur. İnsan `dur` içindeyken robot geri de çekilemez.
- İzinli alanların örtüşmesi 0,70 m ise robot ortada "Elle kurtarın" diyor; örtüşme en az 2 x 0,50 m olmalı, SPEC yazmalı.
- Mühürden sonra eklenen satırların sahte olup olmadığı anlaşılmaz (zincir anahtarsız).

## Denendi, sağlam çıktı

`python fuzz.py --kip K --bolum N --tohum T` (bölüm = 160 döngü, 8 s; kose bölümleri 2-26 döngü):

| kip | bölüm (tohumlar) | aşan | en çok |
|---|---|---|---|
| taze veri (hızlanma 0,8 veya 2) | 5000 (1000-5999) | 0 | |
| ani hızlanma (50 m/s2) | 5000 (1000-5999) | 0 | |
| gürültülü ölçüm | 5000 (1000-5999) | 0 | |
| bayat veri | 5000 (1000-5999) | 1 (tohum 4770) | 2,8 cm |
| pay bölgesinde başlayan (dar) | 400 (1-400) | 0 | |
| döngü atlama | 1000 (1000-1999) | 171 | 15 cm |
| hızı bildirmeyen bağlantı | 1000 (1000-1999) | 44 | 15 cm |
| kose_taze | 3000 (1-3000) | 0 | |
| kose_ani | 3000 (1-3000) | 1 | 5,5 cm |
| kose_bayat | 3000 (1-3000) | 6 | 12,5 cm |
| kose_hizsiz | 3000 (1-3000) | 16 | 16 cm |
| geometri | 200000 (10000-209999), 197470'i kabul edilen çokgen | 0 | |
| girdi | 15000 (10000-24999) | yalnız D1 | |

Taslak yamayla (ayrı koşu): ani 600, bayat 600, dar 400, kose_taze/ani/bayat 3000'er: 0 aşma;
kose_hizsiz 3000'de 3 aşma, en çok 3,3 cm (O4 ayrıca düzeltilmeli).
- Hedefli arama (taze veri): 0,8 ve 2 m/s2 ile yaklaşık 4,5'er dakikalık iki arama; en yakın 0,461 ve 0,422 m. Aşma yok, ama Y1'deki aşınma var.
- Geometri: içbükey, ince, minik, L, 40 köşeli çokgenlerde uzaklık ve içeride testi shapely ile aynı (fark < 1e-7).
- NaN, sonsuz, bool, metin, None, numpy değerleri: D1 dışında dur veya doğru ölçek. np.float32 ve np.int64 reddediliyor.
- Değişmezler: çıkış = istenen x s, 0 <= s <= 1; "dur" iken hız 0; hız sınırı hiç aşılmadı.
- Eklem komutunu eklemler arasında değiştirmek hız sınırını aşırmadı. Donmuş konumda düz gidiş 0,5 s'de durdu.

Denenmedi: gerçek robot, `ros2.py`/`unitree.py`, kol-bacak erişimi, geçidin dışından giden komutlar, süreç ölümü.

Bu inceleme belgelendirme değildir.
