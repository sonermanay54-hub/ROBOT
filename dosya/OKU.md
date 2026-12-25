# Fuar için robot güvenlik dosyası taslağı
Robot Sınırı uygulamasında çizilen planı (kurallar.json) ve kısa soruları alır, yazdırılabilir Türkçe bir TASLAK çıkarır. Tamamlanmış risk değerlendirmesi değildir; yetkili ekip tamamlar ve imzalar.

- `guvenlik-dosyasi.html`: çift tıkla, tarayıcıda açılır. İnternetsiz çalışır, bilgiler cihazda kalır. "Örnekle dene" hayali bir stantla doldurur.
- `ornek/ornek-taslak.pdf`: örnek çıktı. Firma ve fuar hayalidir.
- `KAYNAKLAR.md`: fuarlar ve kanun ne istiyor.

## Ne yapar, ne yapmaz?
- Planı ölçekli çizer; bariyer uzaklığı, koridora taşma, devrilme erişimi, çıkış yolu ve çelişkileri ölçüden denetler.
- Boş bırakılan her bilgi belgede sarı "Yazılmadı" olur ve ilk sayfada sayılır. Tahmin etmez.
- Olasılık, şiddet, risk, alınacak önlem, karar ve imza yerleri her zaman boştur.
- "Sorun bulunmadı" güvenli demek değildir. Liste robotla ilgili başlangıç tehlikeleridir, tam değildir.
- Hesap varsayımı: gövde yarıçapı 0,40 m, kenar payı 0,10 m (çekirdeğin profili). Uzanma ve devrilme değerleri alt sınırdır.
- Acil durum adımları genel bilgidir; fuar, itfaiye veya robot üreticisi onaylamadı.

## Geliştiren için
- `node derle.mjs` sayfayı yeniden kurar. Kural denetimini `../uygulama/kaynak/karar.js` dosyasından alır; orada yeni kural türü çıkarsa `kaynak/belge.js` içindeki `kuralYazi` ve `GEREK` tablosuna eklenir.
- `node uret.mjs ornek/kurallar.json ornek/cevaplar.json taslak.html`, sonra `python pdf.py taslak.html taslak.pdf` (WeasyPrint).
- `node --test test/denetim.test.mjs`; `JSDOM=/yol/node_modules/ node test/form.test.mjs`
- Denenmedi: gerçek tarayıcıda görünüm ve yazdırma, gerçek telefon, gerçek yazıcı. Belgenin düzenine PDF'ten bakıldı.
