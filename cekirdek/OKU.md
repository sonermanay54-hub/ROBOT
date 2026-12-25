# Çekirdek: karar motoru, kayıt ve robot bağlantıları

**Prototip. Sertifikalı güvenlik ürünü değildir, gerçek robotta denenmedi.**

## Windows'ta dene (kod yazmadan)
1. [python.org](https://www.python.org/downloads/) adresinden Python 3.11 veya üstünü kur. Kurarken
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

Telefon uygulamasından aldığın `kurallar.json` dosyasını baslat.bat dosyasının üstüne sürükleyip bırakırsan
robot senin çizdiğin sınırlarla açılır.

Pencere Linux'ta denendi, **Windows'ta denenmedi**.

## Benzetimde ne basitleştirildi?
- Robot yürümüyor, tekerlekli platformda duruyor. Denge ve adım denenmiyor.
- Robotun ve insanların yeri kusursuz biliniyor. Gerçekte kamera ve konum ölçümü yanılır.
- Fren ve gecikme bizim yazdığımız sayılar. Gerçek robotta ölçülmeden hiçbir mesafeye güvenilmez.

## Koddan kullanma
```python
from robot_siniri import Gecit, Kayit, Motor, RobotProfili

motor = Motor.dosyadan("kurallar.json", RobotProfili(yaricap=0.40, erisim=0.85, fren=0.8, gecikme=0.15))
gecit = Gecit(motor, robot_baglantisi, Kayit("olaylar.jsonl"))
gecit.baslat()
gecit.komut_ver(vx=0.5)      # sürekli çağır; 0,3 s yeni komut gelmezse robot durur
gecit.durdur()               # durdur düğmesi
gecit.bitir()
```
Yeni robot eklemek: `robot_siniri/baglanti/temel.py` içindeki üç işlevi doldur. Hazır olanlar:
ROS 2, Unitree G1 ve Go2 ([belgeler/baglantilar.md](belgeler/baglantilar.md)).

## Dosyalar
- `robot_siniri/motor.py` karar, `kurallar.py` dosya denetimi, `geometri.py` uzaklıklar, `kayit.py` olay kaydı,
  `gecit.py` sürekli çalışan döngü ve bekçi
- `demo/` benzetim: `canli.py` (sen sürersin), `video.py` (yan yana video). `demo/robot/` Unitree G1 modeli,
  kendi lisansıyla (BSD-3, `demo/robot/LICENSE`)
- `testler/` testler, `ortak_vakalar.json` başka dilde yazılan motorla karşılaştırma vakaları
- `inceleme/` motoru kırmaya çalışan program ve bulduğu açıklar
- [SONUCLAR.md](SONUCLAR.md) sayılar, [belgeler/hesap.md](belgeler/hesap.md) durma hesabı

Testler: `python -m pip install pytest mujoco pillow` ve `python -m pytest testler`
