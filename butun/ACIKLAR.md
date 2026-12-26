# Açıklar (26 Aralık 2026, çekirdek 0.6.1)
İlk liste çekirdek 0.3.0 ile çıkarılmıştı. "Kapandı" yazanlar 0.6.0 ile burada yeniden denendi. Komutlar `butun/tekrar/` içinde çalışır.

## Hâlâ açık
1. **Kameranın algılayıcısı sessizce körleşirse robot durmuyor.** 8 denemenin 2'sinde insana çarptı, 8'inde dur mesafesini aştı. Aynı programı kullanan ikinci kamera, ikisi birden körleşince korumadı (yine 8'de 2). Robota takılan uzaklık sensörüyle 8'de 0. Kod `algilama/robot_algilama/uzaklik.py` içinde, yalnız benzetimde denendi.
   `python toplu.py sonuc/kor 0/1 kor`, `python toplu.py sonuc/kor2 0/1 kor2`
2. **Sınır programı öldürülürse robotu durduran bir şey yok.** Son komutu sürdüren robot 8 s'de 4,00 m gitti; robotta 0,5 s zaman aşımı varsa 0,34 m. Çekirdek zaman aşımı ölçülmediyse uyarıyor ve OKU.md şart diye yazıyor, ama bunu robotta ölçmek gerekiyor. `python ../olum.py`
3. **Konum hataları (cekirdek):** tam donma yakalanıyor. Tek eksenin donması **çoğu zaman** yakalanıyor, her zaman değil: 4000 bölümde 16 aşma, en çok 25 cm. Yalnız yönün donması: 4000'de 7, en çok 20 cm. Geç gelen, akan, kaymış veya eksik gösteren konum ve yanlış yön için bağımsız ikinci bir konum kaynağı gerekiyor; hazır robot bağlantılarının hiçbiri bunu henüz vermiyor. Sayılar çekirdek işinin ölçümü: `../cekirdek/SONUCLAR.md`.
4. **Kalabalıkta robot neredeyse yürümüyor.** 24 denemede tek kamera 1,2 m, iki kamera 1,0 m, kamera ve uzaklık sensörü 2,7 m. `SONUC.md`
5. **Kamera (algilama):** robotla aynı yerde ve boyda görünen insan silinebilir. Kamera 2,2 m'den alçaksa ve boş oda denetimi açıksa robot kendini insan ya da yeni cisim sanıp çoğunlukla durur. Küçük kamera kaymaları kaçabiliyor.
6. **Uzaklık sensörü (algilama):** duvarı olmayan yöne bakan yanı örtülürse fark edilmez. Dönmeyen ışın 3 m içinde "cisim yok" sayılır; ışını hiç döndürmeyen kumaş ve cam böyle kaçar. Sandalyeyi de insan sayar.

## Kapandı
| Kimde | Neydi | Şimdi |
|---|---|---|
| cekirdek | Konum taze damgayla donunca robot yasak alana 2,61 m giriyor, insanın üstünden geçiyordu | Aynı denemelerde sınırın 2,48 m, insanın 2,82 m uzağında durdu. `python konum_donuk.py`, `konum_donuk_insan.py` |
| cekirdek | Bağlantı takılınca durdur düğmesi 1,49 s bekliyordu | 0,0 s'de döndü, "dur" takılma sürerken gitti. `python uygula_takilir.py` |
| cekirdek | "İnsan mesafeye girince durmuş olur" sözü, arkadan gelen insanda yanlıştı | Söz belgeden kalktı. Davranış aynı: robot 0,20 ile 0,35 s daha hareketli kalabiliyor. `python arkadan_gelen.py` |
| cekirdek | Kayıttaki en yakın mesafe ve neden, karardakinden farklıydı; örnek kod yanlış gövde yazıyordu | 204 kamera ve sensör kaydında rapor aracı hiç çelişki bulmadı |
| cekirdek | `demo/canli.py` kayıt tutmuyordu, `baslat.bat` Python sürümüne bakmıyordu | İkisi de eklenmiş (dosyadan okundu, Windows'ta denenmedi) |
| rapor | Uygulamanın sağlam kaydında olmayan boşluklar gösteriyordu | 0 boşluk. `node uygulama_kaydi.cjs a.jsonl` |
| uygulama | "Hiçbir satır değiştirilmemiş" sözü fazla güçlüydü | O cümle artık kodda yok (dosyadan okundu) |
| cevirici | "Herkes geçide muhtaç" fazla geneldi | Belge düzeltilmiş |
| algilama | Robotun kendini insan sanması, eski kare, ayrı ayarlar, açık kenar, Python 3.15 | Düzeltildi, 78 test geçiyor |
| algilama | Robotun ölçülmüş zaman aşımı kamera sarmalayıcısında kayboluyordu, geçit boşuna uyarıyordu | Düzeltildi |

## Doğrulanmadı
Kamera saatinin geçit saatinden ileride olması verinin yaşını gizleyebilir. İnceleyen söyledi, burada denenmedi.
