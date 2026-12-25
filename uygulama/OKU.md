# Robot Sınırı: telefon uygulaması (prototip)

Gerçek robota bağlı değildir, sertifikalı güvenlik ürünü değildir.

- `robot-siniri.html`: tek dosya, internetsiz de açılır. Çift tıkla, tarayıcıda çalışır.
- `kaynak/karar.js`: karar motoru (çekirdeğin tarayıcı karşılığı, bkz. KARAR.md)
- `kaynak/benzetim.js`: sanal robot, sürücü, yürüyen insanlar
- `kaynak/uygulama.js`, `sayfa.html`, `stil.css`: ekran
- `kaynak/robotlar.js`: Robotum bölümü. Durumlar `../cevirici/robot_cevirici/markalar.json` dosyasından gelir, `derle.mjs` kopyalar. Yeni marka eklenince `EK` listesine grubu yazılır.
- `kaynak/yazi/`: Barlow yazı tipi (SIL Açık Yazı Tipi Lisansı, LISANS.txt)

Değişiklikten sonra: `node derle.mjs`

Denemeler:
- `node --test test/karar.test.mjs test/robotlar.test.mjs`
- `python3 test/vaka_uret.py /tmp/v.json && node test/karsilastir.mjs /tmp/v.json` (çekirdekle karşılaştırma)
- `node test/ekran.mjs` (tarayıcıda dokunarak; Chromium yolu KROM ile verilir)

Bilinen sınırlar: gerçek telefonda ve ekran okuyucuyla denenmedi. Robotun yarıçapı, freni ve gecikmesi varsayım. Kayıt zinciri sondan silinen satırı tek başına yakalayamaz. Eklem (kol) kuralı dosyada saklanır ama haritada denenemez.

> Çekirdek 0.3.0 (SPEC v0.3) ile durma hesabı değişti. Buradaki `karar.js` hâlâ v0.2 hesabını kullanıyor ve
> yeni kural türünü tanımıyor; `../cekirdek/ortak_vakalar.json` ile henüz aynı sonucu vermez.
