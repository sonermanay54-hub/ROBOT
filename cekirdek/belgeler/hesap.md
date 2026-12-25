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
- Konum yanlışsa. `pay` yalnız 10 cm'lik hatayı karşılar.
- İnsan `yavasla` ve hız varsayımından hızlı gelirse (koşan çocuk). Söz şudur: robot **kendi hareketiyle**
  yaklaşmaz ve insan `dur` mesafesine girdiğinde durmuş olur. İnsanın robota çarpmasını engellemez.
- Kol veya bacak `erisim` değerinden uzağa giderse. `erisim` 0 ise uzuvlar sayılmaz.
