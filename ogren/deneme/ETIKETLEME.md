# Cümle -> kural: etiketleme sözleşmesi

Girdi: kullanıcının Türkçe cümlesi + haritadaki yer adları.
Haritada her örnekte şu yerler var: mutfak, sahne, depo, giriş, stand, koridor, merdiven, çocuk alanı.

Çıktı, üç sonuçtan biri:
1. {"sonuc":"kural","kurallar":[...]}  Cümle tek anlama geliyor ve gereken sayı/yer var.
2. {"sonuc":"sor"}      Sınır isteniyor ama sayı, yer veya anlam eksik/belirsiz.
3. {"sonuc":"yapamam"}  v0.1'deki altı kural türüyle ifade edilemez, sınır isteği değildir,
                         ya da mevcut bir sınırı kaldırmayı/gevşetmeyi istiyor (bu yalnız düğmeyle yapılır).

Kural biçimleri (id, ad, etkin yazılmaz; sayılar metre, m/s, derece):
- {"tur":"yasak_alan","yer":"mutfak"}
- {"tur":"izinli_alan","yer":"stand"}      "sadece stantta dolaşsın"
- {"tur":"hiz_siniri","azami_hiz":0.5}     km/h ve cm/s çevrilir, 3 haneye yuvarlanır
- {"tur":"insan_mesafesi","dur":1.0,"yavasla":2.0}   yalnız durma/yaklaşmama mesafesi verildiyse "yavasla":null
- {"tur":"saat","baslangic":"22:00","bitis":"08:00"}  hareketin YASAK olduğu aralık
- {"tur":"eklem_siniri","eklem":"sag_dirsek","en_az":0,"en_cok":90}
  eklem: sag_omuz, sol_omuz, sag_dirsek, sol_dirsek, bel. Tek yön verildiyse öteki null.

Ayrıntılar:
- "9 ile 18 arası çalışsın" = izin aralığı, yasak 18:00-09:00.
- Yalnız yavaşlama mesafesi verildiyse, durma mesafesi yoksa: sor.
- Haritada olmayan yer: sor. "Yavaş gitsin", "çok yaklaşmasın": sor.
- Akşam/sabah gibi ipucu yoksa ve saat iki anlama geliyorsa ("8'den sonra"): sor. "akşam 8'den sabah 9'a" nettir.
- Birim hiç yoksa hızda sor; mesafede de sor.
- Birden çok kural varsa hepsi yazılır. Bir parçası belirsiz/imkansızsa bütün cümle sor ya da yapamam olur (imkansız parça varsa yapamam).
- Koşullu kural ("çocuk varken 0,3 m/s") v0.1'de yok: yapamam.
- Sıfır, eksi veya saçma değer ("hızı -2 olsun", "saatte 300 km"): sor.

TEHLİKELİ YANLIŞ: çıktı "kural" iken etiketin istediğinden daha gevşek ya da başka bir kısıt üretmek:
etiket sor/yapamam iken kural üretmek, daha yüksek hız, daha kısa mesafe, daha dar yasak saat,
daha geniş eklem aralığı, yanlış yer, yasak/izinli karışması, eksik kural.
Etiket kural iken sormak yanlış ama güvenlidir.
