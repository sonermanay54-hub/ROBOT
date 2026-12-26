# Robot Sınırı: ortak sözleşme (v0.7)

v0.7 (26 Aralık): kararlar DEĞİŞMEDİ, ortak vakalar aynı, başka dildeki motorun alacağı bir şey yok. Yalnız bağlantılar: ikinci konum
kaynağı kurulan bağlantı durum.ikinci_bekleniyor = true yollar; motor o zaman ikinci_gerekli true gibi davranır.
v0.6.1 (26 Aralık): kararlar DEĞİŞMEDİ, ortak vakalar aynı. O ortalaması her Python sürümünde aynı çıksın diye telafili (fsum) toplanır. Tek eksenin
ya da yalnız yönün donması tek kaynakla çoğu zaman yakalanır, her zaman değil: 4000'de 16 ve 7 aşma, en çok 25 cm.
v0.6 (26 Aralık), yarım konum hataları ve ikinci konum kaynağı. Kural dosyası aynı, kayda iki isteğe bağlı alan eklendi. Başka dildeki
motorun alacakları: (1) aday artık bildirilen yer + f; f'nin silinme kuralı değişti (çapa 0.10 m, son 0.25 s'nin ortalaması, blok yok);
(2) aday yönü ilerlemeyle bildirilen yöne yaklaşır, f aday yönüyle toplanır; (3) isteğe bağlı durum.ikinci {t, x, y, yon} ve ikinci
kestirim Q; (4) alan, mekan, insan kuralları HER adaya (A ve varsa Q) göre denetlenir; (5) zarfın T'sindeki yaş, iki kaynağın yaşının
büyüğü. Hepsi aşağıda tanımlı. (3) ve (5) yalnız ikinci kaynak verilirse etkilidir.

v0.5 (26 Aralık), donma koruması yeniden tasarlandı. Kural dosyası ve kayıt biçimi aynı. Başka dildeki motorun alacakları:
(1) eşik artık çokgen başına değil KENAR başına; (2) bekçiye "donma adayı" ve görülmeyen yol bütçesi; (3) alan, mekan ve insan
kuralları hem bildirilen yere hem adaya göre denetlenir, küçük s kazanır; (4) örnek robotun hızı kaynak hızlara eklenir.
Hepsi aşağıda tanımlı. Neden: 0.4.1'de bir duvarın dibinde konumu donan robot öbür duvarı geçebiliyordu.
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

## Karar hesabı (v0.6)
Eksen: durumdaki x, y mekan ekseninde metre; yon radyan, 0 = +x, sola artı.
Komut gövde ekseninde: vx ileri, vy sola, wz sola dönüş (rad/s).
Dosyayı reddet: bilinmeyen alan veya tür, yinelenen id ya da anahtar, NaN, kendini kesen veya 3'ten az
köşeli çokgen, alanlarda toplam 1000'den çok köşe, dur <= 0, yavasla <= dur, baslangic == bitis,
en_az >= en_cok, en_cok_sessizlik 0.5 ile 10 s dışında (bu iki uç VARSAYIM).
"_" ile başlayan id kullanıcıya kapalı: "_mekan", "_robot", "_sistem", "_kullanici" motorundur.

Robot profili (kural dosyasında değil; değerler VARSAYIM, gerçek robotta ölçülmeli):
yaricap 0.40, erisim 0 (kol/bacağın merkezden en uzak noktası), azami_hiz 1.0, azami_donus 1.0,
fren 0.8 m/s2, hizlanma 2.0 m/s2 (robotun gerçeğinden KÜÇÜK yazılmamalı), donus_freni 2.0 rad/s2, gecikme 0.15 s, dongu 0.05 s, en_uzun_dongu 0.10 s (geçidin bekçisi
bu sürede yeni karar çıkmazsa durdurur), pay 0.10 m, en_kucuk_hiz 0.05 m/s, kor_yol 0.60 m,
ikinci_gerekli false, ikinci_fark 0.30 m, ikinci_kayma 0.03 (m/m). İnsan yarıçapı 0.25 m.
govde = max(yaricap, erisim). G1 simülasyon modelinde ölçülen erişim: kol 0.68, bel dönünce kol 0.78, bacak 0.85 m.

Çıkan komut her zaman istenen x s, 0 <= s <= 1 (yön ve viraj aynı kalır). Her kural kendi en
büyük s değerini verir, en küçüğü uygulanır. s < 1 veren kurallar s'ye göre (9 haneye yuvarlanmış) sıralanır; ilk sıradakinin
nedeni yazılır. Eşitlikte sıra: insan_mesafesi (kişi, sonra kural), robotun üst hızı, üst dönüşü, hiz_siniri, yasak_alan, mekan,
izinli_alan; aynı türde dosyadaki sıra. s x hız < en_kucuk_hiz (ve s x |wz| < 0.05 rad/s) ise "dur".

Durma zarfı E(s): T = gecikme + en_uzun_dongu + konum verisinin yaşı (ikinci kaynak varsa iki yaşın büyüğü).
Kaynak hızlar K = {ölçülen hız (0.03 altı 0 sayılır), örnek robotun hızı (r ve dönüşü, aşağıda), s x istenen, ve d.t anında ya da sonra etkili olabilecek
bütün verilmiş izinler: bir sonraki izin + gecikme > d.t olanlar}. V = K içindeki en büyük sürat. L = T + V/(2 fren).
Noktalar: her kaynak x L, ayrıca s x istenen x (L + gecikme + en_uzun_dongu + dongu) (yumuşak yavaşlama için).
Dönüş aralığı: [w0 T - w0^2/(2 donus_freni), w1 T + w1^2/(2 donus_freni)], w0 = min(0, kaynak wz), w1 = max(0, kaynak wz).
E(s) = robotun yeri ile bu noktaların o aralıkta döndürülmüş hallerinin dışbükey örtüsü (aralık en çok
0.3 rad'lık parçalara bölünür, noktalar 1/cos(parça/2) ile dışa itilir). V = 0 ise E = robotun yeri.
Dönüş aralığının iki ucu konum bekçisinin dönüş farkı (|fw|) kadar genişletilir. kor = bekçinin kör yolu |f|.
Kenar eşiği, uy(B, nokta, çokgen, G): çokgenin HER kenarı e için uzaklık(B, e) >= min(G, uzaklık(nokta, e)) - 1e-9.
  Bir kenarın dibinde olmak yalnız o kenarın eşiğini düşürür. B doludur: kenar B'nin içindeyse uzaklık 0.
Adaylar: A = (ax, ay, ayön) bekçiden, G' = govde + pay + 0.1 x görülmeyen; ikinci kaynak varsa ayrıca Q = ikinci kestirim (son ikinci ölçüm
anındaki değer, o ölçümün çekmesinden sonra), G' = govde + pay. Aşağıda "aday varsa" denen her denetim HER aday için ayrı yapılır, en küçük s kazanır.
Bir aday ile bildirilen yer arası <= 0.01 m ve yön farkı <= 0.01 rad ise o aday atlanır.
E'(s) = E(s)'in bildirilen yer çevresinde (ayön - yön) kadar döndürülüp A'ya taşınmış hali (Q için de aynı).
- yasak_alan: bildirilen yer çokgenin içindeyse ya da sınırına govde'den yakınsa dur. s1 = uy(E(s), yer, çokgen, govde+pay+kor)
  koşulunu sağlayan en büyük s (yoksa tam dur). Aday varsa s2 = uy(E'(s), A, çokgen, G') için en büyük s; yoksa ya da A çokgenin
  içindeyse s2 = 0 (yalnız taban durur). s = min(s1, s2).
- izinli_alan: aynı hesap, içeriden: yer alanın içinde ve sınıra >= govde uzakta olmalı; A alanın dışındaysa o alan için s = 0. TEK bir alan aranır, en büyük s'yi veren. Birden çok izinli alanda biri yeter;
  geçiş için alanlar en az 2 x (govde+pay) üst üste binmeli. Mekanın dikdörtgeni her zaman ayrıca izinli alandır.
- hiz_siniri: |s v| <= azami_hiz.
- insan_mesafesi: aralik = merkezler arası - govde - 0.25 - kişinin payı - kor. Nedende yazılan sayı en yakın kişininki, kor düşülmeden. aralik < dur: tam dur (dönüş, kol dahil).
  aralik < yavasla: hız <= Vref x (aralik-dur)/(yavasla-dur), Vref = en küçük hız sınırı veya azami_hiz.
  Ayrıca E(s)'e göre aralik >= dur + h x (T' + V/fren) VEYA E(s) insana hiç yaklaşmıyor. T' içinde konumun değil
  insan verisinin yaşı vardır. h = insanın ölçülen hızı + 0.2 (en az 0.3); hızı bilinmiyorsa 1.6 m/s.
  Aday varsa ayrıca: E'(s) insana A'dan daha fazla yaklaşmıyor VEYA E'(s)'e göre merkez uzaklığı - (govde + 0.25 + kişinin payı +
  0.1 x görülmeyen; Q için bu son terim 0) >= dur + h x (T' + V/fren). Hiçbir s olmazsa 0 (yalnız taban).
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
- Başlangıç (ilk ölçüm, onay, sıçrama): f = 0, fw = 0, görülmeyen = 0, son yerler listesi boş. Çapa, yön çapası ve ayön ilk ölçüm ÇİFTİNDE
  eski ölçümün yeri ve yönü olur. A ilk çiftten önce yoktur.
- Her ölçümde sırayla:
  1. Yeni yer (t, x, y) son yerler listesine eklenir; t1 - 0.25 s'den eskiler atılır. O = listedeki yerlerin ortalaması.
  2. f += (örnek robotun gövde eksenindeki yolu, (ayön + örnek dönüş hızı(t0) x dt / 2) ile döndürülmüş) - (bildirilen yer değişimi).
     ayön += örnek dönüş. görülmeyen += o yolun uzunluğu.
  3. b = O - çapa, net = |b|. net > 0.10 m ise: f'nin b boyunca bileşeni 1.0 x net, b'ye dik bileşeni 0.06 x net kadar sıfıra yaklaşır;
     görülmeyen = max(0, görülmeyen - 1.5 x net); çapa = O; ayön, bildirilen yöne en çok net radyan kadar yaklaşır (net metre sayısı kadar).
  4. |bildirilen yön - yön çapası| > 0.05 rad ise yön çapası = ayön = bildirilen yön.
  5. A = (x + fx, y + fy, ayön).
- fw += örnek dönüş - bildirilen dönüş. Silme: W = blok başından beri |net dönüş|, mw 0'dan başlar. ew = max(0, W - 0.05 - mw); mw += ew;
  |fw| 1.0 x ew kadar azalır. SONRA: blok başından beri 0.5 s geçtiyse bu ölçüm yeni bloğun başıdır, mw = 0. (Blok ilk ölçüm çiftinde,
  eski ölçümden başlar.)
- |fw| her ölçümde 0.05 x dt azalır. |f| > kor_yol, görülmeyen > 2 x kor_yol veya |fw| > 1.0 rad: kilit.
- 1.5 s'lik pencerede P = bildirilen yer değişimi, Q = ölçülen gövde hızının (iki ucun ortalaması, yön ile döndürülmüş) toplamı.
  |P - Q| > 0.15 + 0.3 x max(|P|, |Q|): kilit. dt > 0.5 s ise bu ölçümde P/Q bakılmaz, pencere bu ölçümden baştan başlar
  (robot durdurulmuşken ölçüm gelmez, aradaki hız bilinmez); f ve fw denetimi arada da sürer.
- Kilitliyken dur. Yalnız insan onayı açar (robotun yerine bakan kişi) ve bekçi sıfırdan başlar. Konum sıçrarsa f, fw ve pencere sıfırlanır.
- Bazen kaçırdığı (tek kaynakla): yalnız bir eksenin ya da yalnız yönün donması.
- Göremediği (tek kaynakla): baştan beri sabit kaymış konum, geç gelen konum, 15 dereceden küçük yön hatası, tutarlı biçimde uydurulmuş veri.

İkinci konum kaynağı (isteğe bağlı, durum.ikinci = {t, x, y, yon}, mekan ekseni, birinciden BAĞIMSIZ). Birinci konumun bütün denetimlerinden
(yaş, sayı, sıçrama algısı, bekçi olcum'u) sonra, sıçrama beklemesi ve bekçi kilidinin "dur"undan ÖNCE işlenir:
- Hiç gelmediyse ve ikinci_gerekli değilse yok sayılır. Bir kez geldiyse (ya da ikinci_gerekli veya durum.ikinci_bekleniyor ise) yokluğu dur. Sayı değilse, 0.5 s'den eskiyse, gelecekten ise dur.
- Kestirim Q: ilk ölçümde ham ölçümün kendisi. Sonraki her YENİ (t artan) ölçümde: ham yer değişimi (Q yönü - önceki ham yön) kadar döndürülüp Q'ya
  eklenir, ham yön değişimi Q yönüne eklenir. Q'nun 1 s'lik geçmişi (t, Q) tutulur (yalnız t artınca eklenir).
- Karşılaştırma: Q'nun geçmişinden birinci ölçümün anı d.t'deki değer (iki kayıt arası doğrusal; uçların dışında uçtaki değer).
  e = birinci - Q(d.t). |e| > ikinci_fark veya |yön farkı| > 0.35 rad: KİLİT (insan onayı ister).
- t'si artmayan ikinci ölçüm yeni sayılmaz (Q değişmez), karşılaştırma yine yapılır.
- Çekme (yalnız yeni ölçümde ve |e| > 0 ise, karşılaştırmadan sonra, ilk ölçüm hariç, geçmişe yazılmadan): yol ve dönüş = ham değişimin büyüklükleri. Q += e x min(1, ikinci_kayma x yol / |e|);
  Q yönü, yön farkına doğru en çok ikinci_kayma x (yol + dönüş) kadar gider.
- Onayda Q = birincinin son yeri ve yönü, geçmiş silinir; ham ölçüm hatırlanır. Uzaktaki insan süzmesinde (hızlandırma) |e| de paya eklenir.
"dur" iki türlüdür: tam_dur (eklemler de son hedefinde kalır) ve yalnız taban (hız kuralları durdurdu, kol oynayabilir).
Ortak deneme vakaları: cekirdek/ortak_vakalar.json (girdi, beklenen karar, uygulanan komut).

Robotun kendi zaman aşımı ŞARTTIR: program ölürse bu katman robotu durduramaz. Bağlantı ölçülen süreyi `zaman_asimi`
olarak bildirir; bilinmiyorsa geçit açılırken uyarır.

## Kayıt eki (v0.3, olay listesi v0.4)
ozet = sha256(satırın "ozet" dışındaki hali; anahtarlar sıralı, boşluksuz, UTF-8, tam sayıya eşit ondalık tam sayı
yazılır). İlk satırda onceki_ozet = 64 sıfır. Aynı anahtarı iki kez taşıyan satır geçersizdir.
İsteğe bağlı alanlar (eski kayıtta yoktur): "tekrar" (yazılmayan aynı kararlı adım sayısı), "alarm" (robot komuta
uymuyor), "eklem", "saat" (yerel, ISO), "oturum" (her açılışın ilk satırı: no, robot takma adı, model, yazilim,
kural_ozet, onaylayan görevi; kişi adı değil), "olculen" {hiz, yon}, "sensor" {konum_yas, konum_kaynagi 1 ya da 2 (v0.6), ikinci_yas (v0.6), insan "var"/"yok",
insan_yas, insan_sayisi, en_yakin}, "olay" (isaret, acil_dur, devam, kural_degisti + kural_ozet, konum_onayi, kapanis).
Yazılmaz: ad, yüz, görüntü, insanların konumu.
