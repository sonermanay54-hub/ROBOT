---
name: robot-siniri-ekle
description: "Robot Sınırı projesine yeni bir sınır (kural türü) eklemek, var olanı değiştirmek veya sınamak için kullan. \"Yeni sınır ekle\", \"robot şunu yapmasın\", \"şu kuralı test et\" gibi isteklerde açılır."
---
# Yeni robot sınırı ekle

Kullanıcı kod dersi istemiyor: işi sen yap, sonucu düz Türkçe anlat. Bir seferde TEK sınır.

## 0. Nerede
Önce `ogren/analiz/SINIRLAR.md` içindeki "sıradaki beş kural"a bak; biçim orada hazır olabilir.
Kural iki motorda yaşar: `cekirdek/robot_siniri/` (kurallar.py, motor.py, yeni girdi varsa gecit.py) ve telefon
uygulamasının karar kodu. Yalnız birini değiştirdiysen ötekini eksik iş olarak bildir.
Sınama: `cd cekirdek && python3 -m pytest -q testler`. Başlamadan eski sonucu yaz.

## 1. Önce beş soru
1. Hangi gerçek zarar? Kaynağı `ogren/analiz/kaynaklar.json` içinde ara; yoksa "varsayım" diye yaz.
2. Hangi ölçüm gerekiyor? Robot veya sensör bunu gerçekten veriyor mu?
3. Komut geçidinde uygulanabilir mi? Kapalı robotun kendi iç kararını dış katman göremez; bunu gizleme.
4. Ölçüm eskiyse, eksikse, NaN ise ne olur? Cevap hep: izin verme, kontrollü dur.
5. Var olan bir kural bunu zaten yapıyor mu?

Ölçümün kaynağı henüz yoksa geçit girişini yaz ve "gönderen taraf yok" diye bildir. Kullanıcıya yalnız sayı veya
davranış belirsizse sor. Cevaplarda bir sayı uyduruyorsan (eşik, mesafe) onu "ölçülecek" diye işaretle.

## 2. Sözleşme
SPEC.md'yi oku. Yeni türün JSON biçimini, birimini, geçersiz değerlerini ve karar hesabını yaz.
SPEC başlığındaki sürümü artır; dosyadaki `surum` yalnız eski dosyalar okunamaz olursa değişir. SPEC.md'nin sahibi başka bir işse dosyayı değiştirme, öneriyi ayrı dosyaya yaz.

## 3. Önce sınamalar, sonra kod
En az şu vakalar; önce kırmızı olduklarını gör (kural kapalı/yok kontrolü baştan yeşildir). Fonksiyon yok diye
kırmızı olmak yetmez, asıl kanıt 5. adımdaki bozmadır:
- sınırın hemen içi, tam üstü, hemen dışı
- veri yok / eski / gelecekten / NaN / sonsuz
- bozuk kural dosyası, bilinmeyen alan
- başka kuralla çakışma: en kısıtlayıcı kazanıyor mu
- hızlı yaklaşma: durma mesafesi hesaba katılıyor mu
- zamana bağlı kuralda: dur kararından tam duruşa geçen süre ölçülüyor
- kilitlenen kurallarda: yeni komut kilidi açamıyor, neden sürerken onay geçmiyor, komut yokken oluşan ihlal de kilitliyor
- kural kapalıyken davranış değişmiyor

## 4. Değişmez ilkeler
- Çıkan komut hiçbir zaman istenenden büyük veya farklı yönde olamaz.
- "Dur" güç kesmek değildir; insansı robot düşer.
- Kararı AI modeli vermez.
- Eski sınamalar yumuşatılmaz, silinmez.

## 5. Doğrula ve bildir
Bütün sınamaları çalıştır. Sonra bir kopyada her yeni koşulu AYRI AYRI boz (>= yerine >, işareti ters çevir, satırı sil):
her seferinde en az bir sınama kırmızı olmalı, olmuyorsa sınamayı güçlendir.
Kullanıcıya: sınır ne yapıyor, kaç vaka geçti/kaldı, neyi YAPAMIYOR, hangi sayı varsayım.
"Güvenli" deme; "simülasyonda şu vakalarda tuttu" de. Gerçek robotta deneme yalnız kullanıcının açık isteğiyle.
