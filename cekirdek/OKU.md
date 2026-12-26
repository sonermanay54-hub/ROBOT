# Çekirdek: karar motoru, kayıt ve robot bağlantıları

**Prototip. Sertifikalı güvenlik ürünü değildir, gerçek robotta denenmedi.**

## Windows'ta dene (kod yazmadan)
1. [python.org](https://www.python.org/downloads/) adresinden Python 3.11 ile 3.14 arası bir sürüm kur. Kurarken
   **Add python.exe to PATH** kutusunu işaretle.
2. Zip'i bir klasöre çıkar, **baslat.bat** dosyasına çift tıkla. İlk açılışta gerekli paketleri
   kendi klasörüne indirir, birkaç dakika sürebilir.
3. Açılan pencerede robotu ok tuşlarıyla sür ve sınırı aşmaya çalış. Kararın nedeni siyah pencerede yazar.

| Tuş | Ne yapar |
|---|---|
| Yukarı / aşağı ok | ileri / geri (üst üste bas, hızlanır) |
| Sol / sağ ok | dön |
| Boşluk | komutu bırak |
| L | sınırı kapat, bir daha basınca aç |
| K | kolu kaldır / indir |
| R | baştan başla |
| O | "robotun yerine baktım, doğru" (konum kilidini açar) |

Telefon uygulamasından aldığın `kurallar.json` dosyasını baslat.bat dosyasının üstüne sürükleyip bırakırsan
robot senin çizdiğin sınırlarla açılır.

Her sürüş `kayitlar` klasörüne bir olay kaydı yazar; adı siyah pencerede görünür. Bu dosyayı depodaki `rapor/rapor.py` rapora çevirir.

Pencere Linux'ta denendi, **Windows'ta denenmedi**.

## Benzetimde ne basitleştirildi?
- Robot yürümüyor, tekerlekli platformda duruyor. Denge ve adım denenmiyor.
- Robotun ve insanların yeri kusursuz biliniyor. Gerçekte kamera ve konum ölçümü yanılır.
- Fren ve gecikme bizim yazdığımız sayılar. Gerçek robotta ölçülmeden hiçbir mesafeye güvenilmez.

## Gerçek robota bağlamadan önce ŞART: robotun kendi zaman aşımı
Bu program çökerse, bilgisayar kapanırsa ya da ağ koparsa robota "dur" diyecek bir şey kalmaz. Son komutu sürdüren bir
robot benzetimde 8 saniyede 4 metre gitti; 0,5 saniyelik zaman aşımı olan robot 0,34 metrede durdu.
1. Robotu havaya kaldır, düşük hızda sür, programı aniden öldür (`kill -9` ya da Görev Yöneticisi) ve kaç saniyede durduğunu ölç.
2. Kendi kendine durmuyorsa bu katmanı o robotta kullanma.
3. Ölçtüğün süreyi bağlantıya `olculen_zaman_asimi` olarak yaz. Yazılmazsa geçit açılırken "DOĞRULANMADI" diye uyarır.

Bağlantının `dur()` işlevi, `uygula()` takılıyken de başka bir iplikten çalışabilmeli.

## Konum yanlışsa ne olur?
| Konumdaki hata | Tek kaynakla | Bağımsız ikinci kaynakla |
|---|---|---|
| Tamamen donuyor, 3 cm'ye kadar titreyerek donuyor | yakalanır | yakalanır |
| Yalnız tek ekseni ya da yalnız yönü donuyor | **çoğu zaman yakalanır, her zaman değil** (4000'de 16 ve 7 aşma, en çok 25 cm) | yakalanır (tek eksende 4000'de 1 aşma, 1 cm) |
| Yön 30 dereceden çok yanlış | **güvenilmez**: çoğu yakalanır ama sınıra yakınsa geç kalır | yakalanır |
| 0,5 s ya da daha geç geliyor, yer değişimini eksik gösteriyor, yavaşça başka yöne kayıyor | **güvenilmez**, bazen geçer | yakalanır |
| Baştan 30 cm'den çok kaymış (harita yanlış oturmuş) | **görülmez** | yakalanır |
| Baştan 30 cm'den az kaymış, yönü birkaç derece yanlış | **görülmez** | kısmen: iki yer birden korunur ama ikinci kaynak zamanla birinciye uydurulur |
| İki kaynak **aynı** hatayı yapıyor (ikincisi başlangıç yerini birinciden almış, ikisi aynı kameraya bakıyor) | görülmez | **görülmez** |

"Yakalanır", yanında sayı yoksa benzetimdeki denemelerde sınır hiç aşılmadı demektir; sayılar ve koşullar [SONUCLAR.md](SONUCLAR.md) içinde.

İkinci kaynak isteğe bağlıdır: `Durum(..., ikinci=IkinciKonum(t, x, y, yon))`. Örneğin kameranın yanında tekerlek ya da bacak odometrisi.
Yalnız değişimleri kullanılır, metrede 3 cm kayması olağan sayılır. **İlk yeri birinci kaynaktan alınmamalı**, elle ya da ayrı ölçülmeli; yoksa baştan
kaymış konum görülmez. İkisi 30 cm'den ya da 20 dereceden çok ayrışırsa, veya bir kez görülen ikinci kaynak susarsa robot durur. Profilde
`ikinci_gerekli=True` yazılırsa ikinci kaynak gelmeden robot kalkmaz. Verilmezse çekirdek tek kaynakla çalışır, bunu açılışta uyarır ve
kayda yazar (`konum_kaynagi`). ROS 2 bağlantısı 0.7.0'dan beri ikinci kaynağı bir
konudan okuyabiliyor (kapalı gelir, `--ikinci`); Unitree'de dışarıdan bir işlev vermek gerekir. Kurarken iki kaynağın **gerçekten bağımsız** olduğuna
bak: [belgeler/baglantilar.md](belgeler/baglantilar.md). Gerçek robotta ve gerçek odometriyle denenmedi.

## Robot kilitlenirse
Robot, verilen komutun götüreceği yerde görünmüyorsa (takıldı, konum dondu, yön yanlış) ya da iki konum kaynağı ayrışıyorsa durur ve onay bekler.
Robotun gerçek yerine bak, haritadakiyle aynıysa `gecit.konumu_onayla()`. Sağlam robot sık sık kilitleniyorsa profildeki
`gecikme` ve `hizlanma` robotunkinden iyi yazılmış demektir: ölçüp düzelt.

## Koddan kullanma
```python
from robot_siniri import Gecit, Kayit, Motor, RobotProfili

motor = Motor.dosyadan("kurallar.json", RobotProfili(yaricap=0.40, erisim=0.85, fren=0.8, gecikme=0.15))
gecit = Gecit(motor, robot_baglantisi, Kayit("olaylar.jsonl"))   # kayıt, erişimi profilden alır
gecit.baslat()
gecit.komut_ver(vx=0.5)      # sürekli çağır; 0,3 s yeni komut gelmezse robot durur
gecit.durdur()               # durdur düğmesi
gecit.bitir()
```
Yeni robot eklemek: `robot_siniri/baglanti/temel.py` içindeki üç işlevi doldur. Hazır olanlar:
ROS 2, Unitree G1 ve Go2 ([belgeler/baglantilar.md](belgeler/baglantilar.md)).

## Dosyalar
- `robot_siniri/motor.py` karar, `kurallar.py` dosya denetimi, `konum.py` konum bekçisi, `geometri.py` uzaklıklar, `kayit.py` olay kaydı,
  `gecit.py` sürekli çalışan döngü ve bekçi
- `demo/` benzetim: `canli.py` (sen sürersin), `video.py` (yan yana video). `demo/robot/` Unitree G1 modeli,
  kendi lisansıyla (BSD-3, `demo/robot/LICENSE`)
- `testler/` testler, `ortak_vakalar.json` başka dilde yazılan motorla karşılaştırma vakaları
- `inceleme/` motoru kırmaya çalışan program ve bulduğu açıklar
- [SONUCLAR.md](SONUCLAR.md) sayılar, [belgeler/hesap.md](belgeler/hesap.md) durma hesabı

Testler: `python -m pip install pytest mujoco pillow` ve `python -m pytest testler`
