# Robot Sınırı: ortak sözleşme (v0.4.1)

v0.4.1 (26 Aralık), yalnız konum bekçisi ve sıralama: (1) f ve fw'nin silinmesi blok sonunda değil, ilerleme görüldüğü anda;
(2) iki ölçüm arası 0.5 s'yi geçerse P/Q penceresi baştan; (3) eşit kurallarda sabit sıra;
(4) karar arası uzadığında örnek robotun "dur"u aradan sonraki İLK ölçümde de sayılır. Hepsi aşağıda tanımlı.
v0.4 (26 Aralık). Kural dosyası ve kayıt biçimi DEĞİŞMEDİ ("surum" hâlâ "0.1"), kararlar değişti:
konum bekçisi (donmuş veya yanlış yönlü konum yakalanır, kilit + insan onayı); kör yol sınır payına eklenir;
0.05 altındaki hız "dur" sayılır; insan nedeninde hep EN YAKIN kişi yazılır; kayda "konum_onayi" olayı.
Başka dildeki motor ortak_vakalar.json'un yeni halini geçmeli.

v0.3 (26 Aralık). Eski kural dosyaları ve kayıtlar geçerli kalır ("surum" hâlâ "0.1"). Değişenler:
yeni kural türü sorumlu_baglantisi; durma zarfı yolda olan komutları da sayar; kol/bacak erişimi;
hızı bilinmeyen robot durur; konum/yön/hız tutarlılığı; kişi başına konum payı; kayda ek alanlar.
Bir okuyucu tanımadığı türü görürse dosyayı reddeder (robot durur), sessizce atlamaz.

v0.2 (25 Aralık): kural dosyası biçimi DEĞİŞMEDİ ("surum" hâlâ "0.1"). Aşağıya
"Karar hesabı" bölümü eklendi: iki motorun aynı sonucu vermesi için kesin tanımlar.

Çalışma adı "Robot Sınırı". Kullanan kişinin koyduğu kuralları, robot markasından
bağımsız olarak uygulayan yazılım katmanı. Şu an prototip: sertifikalı güvenlik
ürünü DEĞİLDİR ve her ekranda, belgede böyle anlatılır.

## Klasörler ve sahipleri (başkasının klasörüne yazma)
- cekirdek/  Python çekirdeği, simülasyon demoları, testler, robot bağlantıları
- uygulama/  telefondan kural koyma ekranı
- musteri/   firma listesi, mesajlar, görüşme soruları, tanıtım
- ogren/     Python dersleri ve beceri (skill) taslakları
- SPEC.md    yalnızca çekirdek işi değiştirir; değişiklik sürüm numarasını artırır

## Kural dosyası: kurallar.json (UTF-8, metre, m/s, saniye, derece)
{
  "surum": "0.1",
  "mekan": {"ad": "Fuar standı", "genislik": 10.0, "derinlik": 8.0},
  "kurallar": [
    {"id": "k1", "tur": "yasak_alan", "ad": "Mutfak", "etkin": true,
     "cokgen": [[0,0],[3,0],[3,2],[0,2]]},
    {"id": "k2", "tur": "izinli_alan", "ad": "Stand", "etkin": true,
     "cokgen": [[0,0],[10,0],[10,8],[0,8]]},
    {"id": "k3", "tur": "hiz_siniri", "ad": "Yavaş", "etkin": true, "azami_hiz": 0.5},
    {"id": "k4", "tur": "insan_mesafesi", "ad": "Uzak dur", "etkin": true,
     "yavasla": 2.0, "dur": 1.0},
    {"id": "k5", "tur": "saat", "ad": "Gece durma", "etkin": true,
     "baslangic": "22:00", "bitis": "08:00"},
    {"id": "k6", "tur": "eklem_siniri", "ad": "Kol yukarı kalkmasın", "etkin": true,
     "eklem": "right_shoulder_pitch_joint", "en_az": -45, "en_cok": 90},
    {"id": "k7", "tur": "sorumlu_baglantisi", "ad": "Sorumlu yanında", "etkin": true,
     "en_cok_sessizlik": 2.0}
  ]
}
Koordinat: sol alt köşe (0,0), x sağa, y yukarı. saat kuralı bu aralıkta hareketi yasaklar.
Kurallar yalnızca kısıtlar, asla yeni hareket üretmez. Çakışmada en kısıtlayıcı kazanır.
Bilinmeyen tür, bozuk dosya, eski veya eksik sensör verisi: izin verme, güvenli duruşa geç.

## Karar
Girdi: durum (konum, hız, insanların konumu ve zaman damgası, saat) ve istenen komut.
Çıktı: "gecir" | "yavaslat" | "dur", uygulanan komut, tetikleyen kural id'leri, Türkçe neden.
"dur" = kontrollü yavaşlayıp dengede kalma. Gücü kesmek değildir.

## Kayıt: olaylar.jsonl, satır başına bir karar
{"t": 12.34, "karar": "yavaslat", "kural": ["k4"], "neden": "İnsan 1,6 m yakında",
 "istenen": {"vx": 0.8, "vy": 0, "wz": 0}, "uygulanan": {"vx": 0.3, "vy": 0, "wz": 0},
 "konum": [4.1, 2.2], "onceki_ozet": "...", "ozet": "sha256..."}
Özetler zincirlenir; ortadan silinen veya değiştirilen satır anlaşılır. Kişi görüntüsü, ad, yüz kaydedilmez.

## Karar hesabı (v0.4)
Eksen: durumdaki x, y mekan ekseninde metre; yon radyan, 0 = +x, sola artı.
Komut gövde ekseninde: vx ileri, vy sola, wz sola dönüş (rad/s).
Dosyayı reddet: bilinmeyen alan veya tür, yinelenen id ya da anahtar, NaN, kendini kesen veya 3'ten az
köşeli çokgen, alanlarda toplam 1000'den çok köşe, dur <= 0, yavasla <= dur, baslangic == bitis,
en_az >= en_cok, en_cok_sessizlik 0.5 ile 10 s dışında (bu iki uç VARSAYIM).
"_" ile başlayan id kullanıcıya kapalı: "_mekan", "_robot", "_sistem", "_kullanici" motorundur.

Robot profili (kural dosyasında değil; değerler VARSAYIM, gerçek robotta ölçülmeli):
yaricap 0.40, erisim 0 (kol/bacağın merkezden en uzak noktası), azami_hiz 1.0, azami_donus 1.0,
fren 0.8 m/s2, hizlanma 2.0 m/s2 (robotun gerçeğinden KÜÇÜK yazılmamalı), donus_freni 2.0 rad/s2, gecikme 0.15 s, dongu 0.05 s, en_uzun_dongu 0.10 s (geçidin bekçisi
bu sürede yeni karar çıkmazsa durdurur), pay 0.10 m, en_kucuk_hiz 0.05 m/s, kor_yol 0.60 m. İnsan yarıçapı 0.25 m.
govde = max(yaricap, erisim). G1 simülasyon modelinde ölçülen erişim: kol 0.68, bel dönünce kol 0.78, bacak 0.85 m.

Çıkan komut her zaman istenen x s, 0 <= s <= 1 (yön ve viraj aynı kalır). Her kural kendi en
büyük s değerini verir, en küçüğü uygulanır. s < 1 veren kurallar s'ye göre (9 haneye yuvarlanmış) sıralanır; ilk sıradakinin
nedeni yazılır. Eşitlikte sıra: insan_mesafesi (kişi, sonra kural), robotun üst hızı, üst dönüşü, hiz_siniri, yasak_alan, mekan,
izinli_alan; aynı türde dosyadaki sıra. s x hız < en_kucuk_hiz (ve s x |wz| < 0.05 rad/s) ise "dur".

Durma zarfı E(s): T = gecikme + en_uzun_dongu + konum verisinin yaşı.
Kaynak hızlar K = {ölçülen hız (0.03 altı 0 sayılır), s x istenen, ve d.t anında ya da sonra etkili olabilecek
bütün verilmiş izinler: bir sonraki izin + gecikme > d.t olanlar}. V = K içindeki en büyük sürat. L = T + V/(2 fren).
Noktalar: her kaynak x L, ayrıca s x istenen x (L + gecikme + en_uzun_dongu + dongu) (yumuşak yavaşlama için).
Dönüş aralığı: [w0 T - w0^2/(2 donus_freni), w1 T + w1^2/(2 donus_freni)], w0 = min(0, kaynak wz), w1 = max(0, kaynak wz).
E(s) = robotun yeri ile bu noktaların o aralıkta döndürülmüş hallerinin dışbükey örtüsü (aralık en çok
0.3 rad'lık parçalara bölünür, noktalar 1/cos(parça/2) ile dışa itilir). V = 0 ise E = robotun yeri.
Dönüş aralığının iki ucu konum bekçisinin dönüş farkı (|fw|) kadar genişletilir. kor = bekçinin kör yolu |f|.
- yasak_alan: E(s) ile çokgen arası >= min(govde+pay+kor, şimdiki uzaklık). Şimdiki uzaklık < govde ise dur.
- izinli_alan: E(s) TEK bir izinli alanın içinde ve kenara aynı uzaklıkta. Birden çok izinli alanda biri yeter;
  geçiş için alanlar en az 2 x (govde+pay) üst üste binmeli. Mekanın dikdörtgeni her zaman ayrıca izinli alandır.
- hiz_siniri: |s v| <= azami_hiz.
- insan_mesafesi: aralik = merkezler arası - govde - 0.25 - kişinin payı - kor. Nedende yazılan sayı en yakın kişininki, kor düşülmeden. aralik < dur: tam dur (dönüş, kol dahil).
  aralik < yavasla: hız <= Vref x (aralik-dur)/(yavasla-dur), Vref = en küçük hız sınırı veya azami_hiz.
  Ayrıca E(s)'e göre aralik >= dur + h x (T' + V/fren) VEYA E(s) insana hiç yaklaşmıyor. T' içinde konumun değil
  insan verisinin yaşı vardır. h = insanın ölçülen hızı + 0.2 (en az 0.3); hızı bilinmiyorsa 1.6 m/s.
- saat: baslangic dahil, bitis hariç; durma süresi (gecikme + en_uzun_dongu + V/fren) kadar önce durur.
  Mekanın yerel saati, dilimsiz. Saat 5 s'den çok atlarsa dur, onay bekle.
- eklem_siniri: hedef [en_az+3, en_cok-3] derece içine kırpılır; yalnız şimdiki açı ile istenen hedef
  arasında bir değer olabilir. Şimdiki açı bilinmiyorsa eklem son hedefinde kalır.
- sorumlu_baglantisi: sorumlunun telefonu düzenli "buradayım" sinyali (sira) yollar, zamanı geçit basar. sira
  artmalı; bozuk, yinelenen, geri giden sinyal yok sayılır. Hiç sinyal yok: dur. Sessizlik >= en_cok_sessizlik:
  dur ve KİLİTLEN. Kilidi yalnız insan onayı açar, o da telefon o an bağlıysa. Birden çok kuralda en kısa süre
  geçerli. Kural durmayı BAŞLATIR; tam duruş T + V/fren sonra olur. Sinyal imzasızdır: kimin yolladığı doğrulanmaz.
- Şunlarda dur: konum veya insan verisi 0.5 s'den, komut 0.3 s'den eski; veri gelecekten; sıra geri gidiyor; sayı
  değil; ölçülen hız bilinmiyor; konum (2 azami_hiz dt + 0.3 m) veya yön (2 azami_donus dt + 0.5 rad) sıçradı
  (1 s tutarlı veri beklenir); konum bekçisi kilitli.

Konum bekçisi (her YENİ konum ölçümünde, t0 -> t1, dt = t1 - t0; yön = iki yönün ortası):
- Örnek robot verilen kararları (dur dahil) gecikme kadar sonra uygular: hız vektörü r hedefe, |hedef| > |r| ise hizlanma,
  değilse fren ile; dönüşü donus_freni ile yaklaşır. İki karar arası en_uzun_dongu'yu geçtiyse o anda "dur" almış sayılır
  (aradan sonraki ilk ölçümde de: son karar + en_uzun_dongu anında bir "dur" varmış gibi).
  Adım: n = max(1, ceil(min(dt, 2) / 0.025)) eşit parça, komut parçanın ortasında okunur, önce r güncellenir sonra yol eklenir.
- f += (örnek robotun yolu, yön ile döndürülmüş) - (bildirilen yer değişimi). fw += örnek dönüş - bildirilen dönüş.
- Silme (her ölçümde): B = blok başından beri net yer değişimi, W = blok başından beri |net dönüş|. Blokta sayılan ilerleme m ve mw
  0'dan başlar. e = max(0, |B| - 0.05 - m); m += e; f'nin B boyunca bileşeni 1.0 x e, B'ye dik bileşeni 0.15 x e kadar sıfıra
  yaklaşır. ew = max(0, W - 0.05 - mw); mw += ew; |fw| 1.0 x ew kadar azalır. SONRA: blok başından beri 0.5 s geçtiyse bu ölçüm
  yeni bloğun başıdır, m = mw = 0. (Blok ilk ölçüm çiftinde, eski ölçümden başlar.)
- |fw| her ölçümde 0.05 x dt azalır. |f| > kor_yol veya |fw| > 1.0 rad: kilit.
- 1.5 s'lik pencerede P = bildirilen yer değişimi, Q = ölçülen gövde hızının (iki ucun ortalaması, yön ile döndürülmüş) toplamı.
  |P - Q| > 0.15 + 0.3 x max(|P|, |Q|): kilit. dt > 0.5 s ise bu ölçümde P/Q bakılmaz, pencere bu ölçümden baştan başlar
  (robot durdurulmuşken ölçüm gelmez, aradaki hız bilinmez); f ve fw denetimi arada da sürer.
- Kilitliyken dur. Yalnız insan onayı açar (robotun yerine bakan kişi) ve bekçi sıfırdan başlar. Konum sıçrarsa f, fw ve pencere sıfırlanır.
- Göremediği: baştan beri sabit kaymış konum, 15 dereceden küçük yön hatası, tutarlı biçimde uydurulmuş veri.
"dur" iki türlüdür: tam_dur (eklemler de son hedefinde kalır) ve yalnız taban (hız kuralları durdurdu, kol oynayabilir).
Ortak deneme vakaları: cekirdek/ortak_vakalar.json (girdi, beklenen karar, uygulanan komut).

Robotun kendi zaman aşımı ŞARTTIR: program ölürse bu katman robotu durduramaz. Bağlantı ölçülen süreyi `zaman_asimi`
olarak bildirir; bilinmiyorsa geçit açılırken uyarır.

## Kayıt eki (v0.3, olay listesi v0.4)
ozet = sha256(satırın "ozet" dışındaki hali; anahtarlar sıralı, boşluksuz, UTF-8, tam sayıya eşit ondalık tam sayı
yazılır). İlk satırda onceki_ozet = 64 sıfır. Aynı anahtarı iki kez taşıyan satır geçersizdir.
İsteğe bağlı alanlar (eski kayıtta yoktur): "tekrar" (yazılmayan aynı kararlı adım sayısı), "alarm" (robot komuta
uymuyor), "eklem", "saat" (yerel, ISO), "oturum" (her açılışın ilk satırı: no, robot takma adı, model, yazilim,
kural_ozet, onaylayan görevi; kişi adı değil), "olculen" {hiz, yon}, "sensor" {konum_yas, insan "var"/"yok",
insan_yas, insan_sayisi, en_yakin}, "olay" (isaret, acil_dur, devam, kural_degisti + kural_ozet, konum_onayi, kapanis).
Yazılmaz: ad, yüz, görüntü, insanların konumu.
