# Robot olay raporu
`olaylar.jsonl` dosyasını denetler ve yazdırılabilir tek sayfalık HTML rapora çevirir. Python 3.11+ yeter, ek paket gerekmez.

    python rapor.py olaylar.jsonl --kurallar kurallar.json --muhur muhurler.jsonl -o rapor.html
    python rapor.py olaylar.jsonl --kurallar kurallar.json --an 14:02:31 --pencere 60

PDF için raporu tarayıcıda açıp Yazdır > PDF olarak kaydet. Çıkış kodu: 0 sorun yok, 1 kayıt bozuk veya boş, 2 girdi hatası, 3 araç hatası.
Örnekler `ornek/` içinde ve HEPSİ BENZETİM.

## Ne yakalar?
Değiştirilen, silinen, eklenen, yeri değişen satır; aynı alanı iki kez yazma; eksik süre; bilgisayarın uyuması veya saat değişikliği;
yanlış kural dosyası; "dur" denirken yürüyen veya izinden hızlı giden robot; kendi içinde çelişen satır.

## Zincir neyi kanıtlamaz?
Zincir tek başına yalnız acemice oynamayı yakalar. **Dosyanın tamamını elinde tutan kişi** satırı değiştirip bütün özetleri yeniden hesaplayabilir ya da
sondan satır silebilir; testlerde ikisi de zincirden geçiyor. Kaydı tutan firma da olayın tarafı olduğu için bu önemli bir eksik.

### Ucuz çözüm: mührü başkasına ver
    python muhur.py olaylar.jsonl --yer E:\muhurler --her 60

Mühür = satır sayısı + son satırın özeti + saat. Program kısa bir kod da basar: `89 a85f-0fdc-549c-94a6-50d8-8271`.
1. **Bedava, bugün çalışır:** kodu gün içinde birkaç kez organizatöre veya müşteriye mesajla gönder. Rapor üretirken `--kod "89 a85f-…"` ile ver.
   Araç mesajı kendisi göndermez.
2. **USB bellek veya paylaşılan klasör:** aynı kişinin elindeyse az şey kanıtlar; o da yeniden yazabilir.
3. **Bedava, dış hizmet:** [OpenTimestamps](https://opentimestamps.org/) mühür dosyasının özetini Bitcoin'e bağlar. Burada DENENMEDİ.
4. **Ücretli, Türkiye'de:** 5070 sayılı Kanun'daki zaman damgası (ör. Kamu SM). Fiyatını doğrulayamadık. Aynı standarttaki (RFC 3161) damgayı kendi
   deneme sunucumuzla denedik: doğru dosya geçti, değişen dosya reddedildi.
       openssl ts -query -data muhurler.jsonl -sha256 -cert -out istek.tsq

Mühür yalnız alındığı andan sonrasını korur. İlk mühürden önceki oynamayı ve baştan yanlış yazılan bilgiyi göstermez.

## Sınırlar
- Rapor kaydın yazdığını anlatır, olanı değil. Temas, yaralanma ve kusur hakkında hüküm vermez.
- Çekirdek 0.3.0'dan beri gerçek saati, oturum bilgisini ve sensör durumunu yazıyor. Robotun adı ve modeli ancak kuran kişi `Kayit(oturum=...)` ile verirse yazılır. Eski kayıtlarda bunlar yoktur; rapor "eksik" der.
- Aynı kararlar `tekrar` sayısıyla tek satırda toplanmış olabilir (telefon uygulaması böyle yazar). Adım başına ortalama 0,1 sn'yi geçmiyorsa boşluk sayılmaz. Ortalama olduğu için toplanan aralığın içindeki kısa bir duraklama görünmez.
- Boşluk eşiği 2,5 sn. Daha kısa kesinti görünmez. Kısa olaylar arasında en çok 1 saniyelik ayrıntı kaybolabilir.
- Gerçek robottan alınmış kayıtla denenmedi.

## Dosyalar
`rapor.py` denetim ve rapor · `muhur.py` mühür · `zengin_kayit.py` önerilen alanlar · `ornek_uret.py` örnekler · `test_rapor.py` testler (pytest) · `goruntule.mjs` PDF/ekran görüntüsü
