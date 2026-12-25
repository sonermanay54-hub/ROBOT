---
name: robot-filtre-incele
description: "Robot komutlarını sınırlayan bir filtrenin, geçidin veya güvenlik katmanının kodunu açık aramak için incele. \"Bu filtre güvenli mi\", \"kodu kırmaya çalış\", \"robot güvenlik kodunu incele\" gibi isteklerde açılır."
---
# Robot filtresini incele

Amaç övmek değil, sınırı aştıran girdiyi bulmak. Kodu değiştirme; istenirse düzeltmeyi ayrı adımda yap.
Yalnız kodu ve simülasyonu dene; gerçek robota, başkasının cihazına bağlanma.

## Sıra
1. Filtrenin verdiği sözleri çıkar (belge + kod). Her söz için "bunu bozan girdi ne?" diye sor.
2. Aşağıdaki listeyi tek tek dene. Şüpheyi ÇALIŞAN örnekle kanıtla; kanıtlayamadığını "şüphe" diye ayır.
   Denemeyi ayrı dosyaya yaz. Simülatör şart değil: `konum += hız x dt` döngüsü yeter; kullandığın gecikme ve freni yaz.
3. Tek çağrılık deneme açık gizler: filtreyi önce hareket ettir, SONRA bozuk girdi ver ve komutu dur yap. Çıktı 0 değilse açık var.
4. Sonra ikili dene: bozuk kural + insan, hata + yasak saat, kuralların sırası ters.
5. Zarara göre sırala: dur'a rağmen hareket > insana yaklaşma > hız aşımı > sessizce kapanan kural > kullanım sorunu.

## Denenecekler
- **Sayılar:** NaN, sonsuz, çok büyük, metin, bool, eksi hız, eksi mesafe. NaN karşılaştırması hep yanlış döner: `if hiz > sinir` NaN'ı geçirir.
- **Eksenler:** yalnız ileri hız mı sınırlı? Yan, geri, dönüş ve çapraz toplam hız?
- **Durma mesafesi:** yalnız şimdiki konuma mı bakıyor? Fren + gecikme + veri yaşı var mı?
- **Beden:** robot nokta mı sayılmış? Açık kol, tekme, taşınan yük?
- **Zaman:** eski veri, tekrar gönderilen komut, geri giden saat, gece yarısını aşan aralık, sensörün susması.
- **Algılama yokluğu:** "insan yok" ile "insan verisi yok" ayrılıyor mu?
- **Köşeler:** alanın köşesinden kesme, iki döngü arasında ince alanı atlama, alanın içinde başlama.
- **Kural dosyası:** bilinmeyen tür sessizce atlanıyor mu? Boş liste? Eksik alan, NaN, eksi veya aşırı büyük değer, "9:00" gibi sıfırsız saat?
  Yinelenen id? Bozuk dosyada ne oluyor?
- **Çakışma:** iki kural çelişince hangisi kazanıyor? Filtre hiç yeni hareket üretiyor mu?
- **Aşırı kısıt:** sınırın içinde kalan robot uzaklaşabiliyor mu, yoksa kilitleniyor mu?
- **Kaçak yol:** robota geçidin dışından komut gidebiliyor mu (Bluetooth, kumanda, üretici uygulaması)?
- **Hata anı:** istisna olunca son komut akmaya devam ediyor mu? Süreç ölürse?
- **Durdurma:** gücü mü kesiyor? İnsansıda düşme riski. Durduktan sonra kendiliğinden başlıyor mu?

## Çıktı
İlk satır hüküm: "güvenli değil" ya da "açık bulamadım". En ağır 5 bulguyu tam yaz, kalanı tek satır; aynı kök nedeni birleştir.
Her bulgu: ne oluyor (bir cümle), tekrar üreten girdi, sonuç, dosya:satır, önerilen düzeltme.
Ardından: denenip SAĞLAM çıkanlar ve denenemeyenler (koddan görülemeyen beden, kaçak yol, süreç ölümü gibi; bunları açık diye sayma). Bulgu yoksa öyle yaz, uydurma.
Son satır: "Bu inceleme belgelendirme değildir."
