# Durma hesabı neden böyle?

Kesin tanım [SPEC.md](../../SPEC.md) içinde. Burada nedeni ve hangi varsayımla doğru olduğu var.

## Fikir
Komut ancak "bunu uygulayıp sonra fren yapsam yine sınırın dışında kalırım" doğruysa geçer. Bunun için robotun
duruncaya kadar bulunabileceği **bütün** yerleri içeren bir bölge (zarf) hesaplanır ve bölge sınırla karşılaştırılır.

## Kanıt taslağı
Varsayımlar: robotun hızı her an şunların bir karışımıdır (dışbükey birleşimi): ölçülen hız, daha önce verilmiş
ama henüz işlememiş komutlar, yeni komut, sıfır. Komut en geç `gecikme` sonra işler. Yeni karar çıkmazsa bekçi
`en_uzun_dongu` içinde durdurur. Fren en az `fren` kadardır.

1. Ölçüm anından fren başlayana kadar geçen süre en çok T = gecikme + en_uzun_dongu + veri yaşı.
2. Sürat hiçbir an V'yi (kaynakların en büyüğünü) geçmez; fren mesafesi en çok V²/(2 fren).
3. Hız = f(t) x (kaynakların karışımı), 0 <= f <= 1. f'nin zaman üzerinden toplamı en çok L = T + V/(2 fren).
4. Karışımların toplamı yine karışımdır. Yani dönmeyen robotun yer değiştirmesi, "kaynak x L" noktaları ile
   sıfırın dışbükey örtüsünden çıkamaz.
5. Dönen robotta her küçük adım, olası yön aralığındaki bir açıyla döndürülür. Aralığın tümü örtüye katılır;
   yay kirişin dışında kalmasın diye noktalar 1/cos(parça/2) kadar dışa itilir.
6. s küçüldükçe bölge küçülür ve küçük bölge büyüğün içindedir. O yüzden en büyük uygun s ikiye bölerek bulunur.

Bu bir taslaktır, bağımsız biri tarafından doğrulanmadı.

## Hangi durumda söz geçersiz?
- Robotun gerçek freni profildekinden zayıf veya gecikmesi uzunsa (kaygan zemin, yük, yokuş).
- Robot komutla açıklanamayan bir hareket yaparsa (itilme, kendi kararı).
- Konum yanlışsa ve konum bekçisi bunu göremiyorsa (aşağıda). `pay` yalnız 10 cm'lik hatayı karşılar.
- İnsan robota gelirse. Söz yalnızca şudur: robot, insana **kendi hareketiyle** `dur` mesafesinden fazla yaklaşmaz.
  İnsan mesafenin içine kendisi girebilir ve robot o an hâlâ hareketli olabilir. Arkadan yetişen insan denemesinde robot,
  mesafenin içinde 1,4 m/s'lik insanda 0,20 s, 1,6 m/s'likte 0,35 s daha (en çok 0,30 m/s ile, ondan uzaklaşarak) yürüdü;
  1,0 m/s ve altında durmuştu. İnsanın robota çarpmasını hiçbir ayar engellemez.
- Kol veya bacak `erisim` değerinden uzağa giderse. `erisim` 0 ise uzuvlar sayılmaz.

## Konum bekçisi neyi varsayar?
Konumun zaman damgası taze olsa da kendisi donmuş veya dönmüş olabilir (kesin tanım SPEC.md).

**Donma adayı.** Motor hiçbir an konumun donmadığından emin olamaz. O yüzden iki olasılığı birden korur: robot göründüğü yerde,
ya da örnek robotun, bildirilen yerin görülen ilerlemesiyle açıklanamayan yolu kadar ileride (aday). İlerleme yalnız kendi
doğrultusunda sayılır: x donmuş, y ilerliyorsa x'teki belirsizliğin çoğu kalır
(tek eksen donması yine de seyrek olarak geçiyor, sayılar SONUCLAR.md'de). Son 0,25 s'nin ortalaması 10 cm yer değiştirmeden ilerleme sayılmaz (titreme). Komut ancak ikisine göre de sınırın dışında kalıyorsa geçer.
Eşik her kenar için ayrıdır: bir duvarın dibindeki robot o duvara daha fazla yaklaşamaz ama uzaklaşabilir, öbür duvarlar tam payla korunur.
Sağlam robot ilerledikçe aday onunla aynı yere gelir, yani ek bir bedeli yoktur. Görülmeden gidilen yolun uzunluğu 1,20 m'yi geçerse
(ileri geri giderken bile) robot kilitlenir; örnek robot gerçeğin aynısı olmadığından her görülmeyen metre için paya 10 cm eklenir.

Ayrıca bekçi iki şeyi karşılaştırır:

1. **Komut ile konum.** Aynı komutları alan örnek bir robotun yolu ile bildirilen yol arasındaki fark "kör yol"dur. Robot
   göründüğünden bu kadar uzakta olabilir; fark her sınırın payına eklenir ve 0,60 m'yi geçince robot kilitlenir.
2. **Ölçülen hız ile konum.** 1,5 saniyede ikisi açıkça farklı yol gösteriyorsa kilitlenir.

Sağlam bir robot da komuttan geri kalır (ağır kalkış, tekerlek kayması). O yüzden robot gerçekten ilerledikçe gidiş yönündeki
fark silinir; yana doğru fark çok daha yavaş silinir, çünkü yanlış yön tam da yana doğru fark biriktirir.

Bedeli ve sınırları:
- Konum donduğu an robot bir miktar daha gider: kör yol dolana kadar ve sonra durana kadar. Sayılar SONUCLAR.md'de.
- `hizlanma` robotun gerçeğinden küçük yazılırsa kör yol eksik hesaplanır. `gecikme` ve `hizlanma` fazla iyi yazılırsa
  sağlam robot boş yere kilitlenir.
- Görünmez bir engele dayanan robot da kilitlenir. İkisi dışarıdan ayırt edilemez.
- Aday yalnız **donan** konumu anlatır. Yavaşça başka yöne kayan ya da geç gelen konum ilerliyor görünür; tek kaynakla bunlar bazen geçer.
- **Görülemeyen:** baştan beri sabit kaymış konum (harita 30 cm yana kaymış), küçük yön hatası, tutarlı biçimde uydurulmuş veri.
  Bunun için ikinci bir konum kaynağı gerekir.

## İkinci konum kaynağı
Odometri gibi bir kaynak kısa yolda doğru, uzun yolda kayar. O yüzden ikinci kaynağın yalnız **değişimleri** toplanır ve kestirim, gidilen her metrede
en çok 3 cm (`ikinci_kayma`) birinciye doğru çekilir. İkisi 0,30 m'den (`ikinci_fark`) ya da 0,35 rad'dan çok ayrışırsa hangisinin yanlış olduğu
bilinemez: robot durur, insan bakar. Arada kalan farkta motor üçüncü bir olasılığı da korur: robot ikinci kaynağın gösterdiği yerde.

Bedeli: birinci baştan 20 cm kaymışsa çekme yüzünden bu fark 7 metre sonra unutulur. Yani eşiğin altındaki sabit kayma yalnız başta korunur.
İki kaynak aynı hatayı paylaşıyorsa hiçbir şey görülmez.
