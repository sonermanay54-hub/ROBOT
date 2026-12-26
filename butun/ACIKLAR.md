# Açıklar (çekirdek 0.3.0, 26 Aralık 2026)

> **Güncelleme:** Bu deneme çekirdek 0.3.0 ile yapıldı. Çekirdek ve rapor maddeleri çekirdek 0.4.0'da ele alındı; yeni sonuçlar
> [cekirdek/SONUCLAR.md](../cekirdek/SONUCLAR.md) içinde.

Hepsi burada yeniden üretildi; 5, 6 ve 7 ile belge maddeleri dosya okunarak doğrulandı. Komutlar `butun/tekrar/` içinde çalışır. Başka klasörlerde hiçbir şey değiştirilmedi.

## cekirdek
1. **Konum donarsa robot durmuyor (ağır).** Konum algısı aynı yeri taze zaman damgasıyla vermeye devam ederse motor bunu fark etmiyor. Robot yasak alanın 2,61 m içine girdi, başka denemede insanın üstünden geçti (merkezler arası 0,01 m). Bildirilen hız doğru da olsa, sıfır da olsa sonuç aynı. Yönün 60 derece ve üstü yanlış gelmesi de yasak alana sokuyor.
   `python konum_donuk.py`, `python konum_donuk_insan.py`. Yer: `motor.py`, `_konum_hiz_uyumu`: yalnız fazla kaymaya bakıyor, eksik kaymaya bakmıyor. Öneri: yer değiştirme vektörünü hem bildirilen hızla hem verilmiş izinlerle iki yönlü karşılaştır; izin verildiği halde konum yerinde sayıyorsa dur.
2. **`uygula` takılırsa durdur düğmesi de bekliyor (ağır).** Robot bağlantısı komutu gönderirken 2 s takılınca `dur` robota 2 s geç gitti, `durdur()` 1,49 s dönmedi. `python uygula_takilir.py`. Yer: `gecit.py`, `_gonderim` kilidi. Öneri: dur için ayrı yol (ayrı bağlantı veya kilit beklemeyen `dur`), robot tarafında kısa zaman aşımı.
3. **Geçit programı öldürülürse robotu durduracak bir şey yok.** Son komutu sürdüren bir robot 0,5 m/s ile 8 s boyunca 4,00 m gitti (deneme orada kesildi). Robotta 0,5 s zaman aşımı varsa 0,34 m'de durdu. `python ../olum.py`. Öneri: OKU.md'ye "robotta zaman aşımı şart" yaz, bağlantı açılırken sor.
4. **`belgeler/hesap.md`: "insan dur mesafesine girdiğinde durmuş olur" her zaman doğru değil.** İnsan arkadan gelince robot dur mesafesinin içinde 0,20 s (1,4 m/s'de) ve 0,35 s (1,6 m/s'de) hareketli kaldı. `python arkadan_gelen.py`.
5. **OKU.md örneğinde kayıt yanlış mesafe yazıyor.** `erisim=0.85` verilmiş ama `Kayit` varsayılan `govde=0.65` ile açılmış; doğrusu 0.85 + 0.25. Kayıttaki en yakın mesafe 0,45 m fazla çıkar.
6. **`demo/canli.py` olay kaydı tutmuyor**, rapor aracına verecek dosya çıkmıyor.
7. **`baslat.bat`** yalnız `python` komutunu arıyor, sürümü denetlemiyor. `py` ile kurulu Python bulunmaz.

8. **Kayıttaki en yakın insan, kararın kullandığından farklı.** `kayit.py` `en_yakin` hesabı `Insan.pay` değerini düşmüyor; motor da neden olarak en yakın insanı değil, sınırı aşan ilk insanı yazıyor. Kamerayla alınan 52 kaydın 43'ünde rapor aracı bu yüzden "Yazılan neden ile sensör çelişiyor" dedi. Üretmek için: `python kos.py --kip kamera --surus gezin --tohum 50 --kayit a.jsonl`, sonra `rapor.py a.jsonl`.

## uygulama
1. **"Kayıt sağlam: hiçbir satır değiştirilmemiş" sözü fazla güçlü.** Son iki satır silinince de sağlam diyor. `node uygulama_kaydi.cjs cikti.jsonl`. SPEC.md 55. satır doğru yazıyor ("ortadan silinen").
2. **Kayıt saniyede en az bir satır yazmıyor**, aynı kararları `tekrar` ile topluyor. Rapor aracı bunları boşluk sayıyor (aşağıda).

## rapor
1. **Sağlam uygulama kaydına "3 boşluk var, robotun ne yaptığı bilinmiyor" diyor.** `tekrar` alanını okumuyor. `node uygulama_kaydi.cjs a.jsonl`, sonra `python ../../rapor/rapor.py a.jsonl -o r.html`.
2. OKU.md "çekirdek gerçek saati ve sensör durumunu yazmıyor" diyor; 0.3.0 ikisini de yazıyor.

## cevirici
1. `SONUC.md`: "Bir saat, kol ya da insan kuralı isteyen herkes geçide muhtaç" fazla genel, yeni `sorumlu_baglantisi` kuralı da hiç geçmiyor.

## algilama (düzeltildi)
Robot kendi görüntüsünü insan sanıp duruyordu; robotun önündeki veya arkasındaki insan robotla birlikte silinebiliyordu; yeniden bağlanan kamera eski kareyi taze sanıyordu; oda, mesafe ve hız ayarı motordakinden ayrı tutuluyordu; açık kenarın dışından gelen insan hesaba katılmıyordu; robotun kendi insan listesi atılıyordu; Python 3.15'te kurulum yanıltıcı hata veriyordu. Hepsi denendi, 70 test geçiyor.

**Kalan:** boş oda denetimi açıkken robotun kendisi yeni cisim sayılıyor ve robot çoğunlukla duruyor. robotla aynı yerde ve boyda görünen insan silinebilir. Kamera 2,2 m'den alçaksa robot kendini insan sanır ve durur. Algılayıcı hiç bulmuyorsa bunu haber veren bir şey yok (`SONUC.md`).

## Doğrulanmadı
Kamera saatinin geçit saatinden ileride olması verinin yaşını gizleyebilir. İnceleyen söyledi, burada denenmedi.
