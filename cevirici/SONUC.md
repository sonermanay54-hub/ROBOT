# Tek kural dosyası birkaç markada bugün çalışıyor mu?

**Kısmen.** Alan ve hız kuralları açık sistemlere taşınıyor. Saat, kol ve sorumlu bağlantısı kuralları hiçbirine taşınmıyor.
Baktığımız insansı robotların hiçbirine çeviri dosyası üretemiyoruz; orada bizim geçit gerekiyor.

Tarih: 25 Aralık 2026. Prototip, sertifikalı güvenlik ürünü değil. **Hiçbir şey gerçek robotta denenmedi.**

## Çeviricisi olan altı hedef

| Hedef | Yasak/izinli alan | Hız | İnsan mesafesi | Saat | Kol | Nasıl sınandı |
|---|---|---|---|---|---|---|
| Nav2 (ROS 2 robotları) | zayıflıyor: yalnız kendi planında, kumandayı durdurmaz | taşınıyor | zayıflıyor: insanı gören ayrı kamera ister | kayıp | kayıp | Gerçek Nav2 1.3.13 düğümleri, benzetim |
| Open-RMF (filo yazılımı) | zayıflıyor: yol çizgisi kapatır | zayıflıyor | kayıp | kayıp | kayıp | Gerçek RMF 2.7.2 okuyucusu ve mesajları |
| VDA 5050 3.0.1 (depo araçları) | robot destekliyorsa taşınıyor | robot destekliyorsa taşınıyor | kayıp | kayıp | kayıp | Resmi şema |
| Valetudo (robot süpürge) | zayıflıyor: en çok 10 dikdörtgen | kayıp | kayıp | kayıp | yok | Kaynak koda göre biçim |
| Spot | zayıflıyor: süreli kutular | zayıflıyor | kayıp | kayıp | kayıp | Resmi mesaj tanımı |
| temi | zayıflıyor: duvar çizgisi | zayıflıyor: 5 kademe | kayıp | kayıp | yok | Yalnız kaynak kod okundu |

## Fikir için anlamı

- Çeviri, geçidin **yerine geçmiyor**. En çok işe yaradığı yer, haritası olan tekerlekli robotlar.
- Unitree G1 ve Go2'nin açık SDK'sında bölge ayarı yok. Bu ikisinde bütün kurallar geçit ister.
- Saat ve kol kuralını, belgesini okuyabildiğimiz sistemlerin hiçbirinde ayar olarak bulamadık. İnsan mesafesi bazılarında var:
  Nav2'de ayrı kamerayla, Pepper'da kısmen, MiR'da üreticinin uygulamasında. Yani "insan kuralı isteyen herkes geçide muhtaç" doğru olmaz.
- **Sorumlu bağlantısı** kuralı (telefon susunca dur) sonradan eklendi. Altı çeviricinin hiçbirinde karşılığı yok, çevirici bunu "taşınmadı"
  diye yazar. Aşağıdaki geniş tablodaki markalarda bu kural aranmadı.

## Gerçek denemenin yakaladığı hata

İlk sürümde maske dosyası doğruydu, denemeler geçiyordu, ama konu adının başında eğik çizgi eksikti. Gerçek Nav2 maskeyi
hiç almadı ve yalnız bir uyarı yazıp yasak alanı serbest saydı. Düzeldi. Ders: sınır yüklendi mi diye ayrıca bakılmalı.

## Bilinmeyenler

- Unitree'nin harita servisi sayfası bizde boş açıldı; orada bölge ayarı olabilir.
- MiR'ın yeni sürümünün ve Keenon'un açık belgesini bulamadık.
- Nav2'nin sürüş denetleyicisi ve yerel haritası denenmedi, yalnız plan, hız tavanı ve insan mesafesi denendi.
- Spot kutusunun merkezden ölçüldüğü ve temi'nin metre kullandığı çıkarım, belgede açıkça yazmıyor.

## Bütün markalar

"evet" = dışarıdan ayarlanıyor, "kısmen" = daha zayıf bir ayar var, "elle" = yalnız üreticinin uygulamasında,
"yok" = okuduğumuz belgede yok (robotta olmadığını kanıtlamaz), "?" = bakamadık ya da belge bulamadık.

| Robot | yasak alan | izinli alan | hız | insan mesafesi | saat | eklem | Kaynak |
|---|---|---|---|---|---|---|---|
| Nav2 kullanan ROS 2 robotları | evet | evet | evet | kısmen | yok | yok | [kaynak](https://github.com/ros-navigation/navigation2/tree/jazzy) |
| VDA 5050 3.0.1 (depo araçları) | evet | evet | evet | yok | yok | yok | [kaynak](https://github.com/VDA5050/VDA5050/tree/3.0.1) |
| Open-RMF (filo yazılımı) | kısmen | kısmen | kısmen | yok | yok | yok | [kaynak](https://github.com/open-rmf/rmf_ros2) |
| Valetudo'lu robot süpürgeler | evet | kısmen | yok | yok | yok | - | [kaynak](https://github.com/Hypfer/Valetudo) |
| temi | evet | kısmen | kısmen | yok | yok | - | [kaynak](https://github.com/robotemi/sdk) |
| Boston Dynamics Spot | evet | kısmen | kısmen | yok | yok | yok | [kaynak](https://github.com/boston-dynamics/spot-sdk) |
| Unitree G1 | yok | yok | yok | yok | yok | yok | [kaynak](https://github.com/unitreerobotics/unitree_sdk2) |
| Unitree Go2 | yok | yok | yok | yok | yok | yok | [kaynak](https://github.com/unitreerobotics/unitree_sdk2) |
| Pudu (BellaBot, KettyBot) | elle | yok | elle | yok | yok | - | [kaynak](https://github.com/pudu-robotics/skills) |
| Keenon | ? | ? | ? | ? | ? | - | [kaynak](https://bsai.com.mx/cdn/shop/files/usermanualT8.pdf) |
| Bear Robotics Servi | elle | yok | evet | yok | yok | - | [kaynak](https://base.api.bearrobotics.ai/v0.1/settings/) |
| MiR | elle | elle | elle | elle | yok | - | [kaynak](https://github.com/osrf/mir100-client) |
| OTTO Motors | elle | yok | elle | yok | yok | - | [kaynak](https://ottomotors.com/fleet-manager) |
| SoftBank Pepper | yok | yok | kısmen | kısmen | yok | yok | [kaynak](https://doc.nao6.maxtronics.com/naoqi/motion/reflexes-external-collision-api.html) |
| Booster T1/K1 | yok | yok | yok | yok | yok | yok | [kaynak](https://github.com/BoosterRobotics/booster_robotics_sdk) |
| Fourier GR-2 | yok | yok | yok | yok | yok | yok | [kaynak](https://support.fftai.com/en/docs/GR-X-Humanoid-Robot/GR2/SDK/Aurora-SDK/reference/API_document/) |
| AgiBot X2 | yok | yok | kısmen | yok | yok | ? | [kaynak](https://x2-aimdk.agibot.com/en/latest/Interface/control_mod/MC_control.html) |
| 1X NEO | yok | yok | yok | yok | yok | yok | [kaynak](https://www.1x.tech/neo) |
| Figure | ? | ? | ? | ? | ? | ? | bulunamadı |
| iRobot Roomba | elle | yok | yok | yok | yok | - | [kaynak](https://github.com/koalazak/dorita980) |
| Ecovacs | elle | yok | yok | yok | yok | - | [kaynak](https://open.ecovacs.com) |
| Matter destekli süpürgeler | yok | kısmen | yok | yok | yok | - | [kaynak](https://github.com/project-chip/connectedhomeip) |
