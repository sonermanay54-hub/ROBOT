# Hangi robot hangi sınırı dışarıdan kabul ediyor?
Okuma tarihi (hepsi): 2026-12-25. Kaynak dosyalar: `/tmp/arastirma/markalar_kaynak/`.

Kanıt etiketi: **[B]** belgede yazıyor · **[K]** kaynak kodda okudum · **[Ç]** çıkarım.
Durum: **API** = resmi API'den ayarlanır · **ELLE** = yalnız üreticinin uygulaması/haritası · **YOK** = okuduğum resmi kaynakta belgelenmemiş (robotta olmadığını kanıtlamaz).

Yöntem notu: Git depolarını indirip okudum. Web sayfalarını WebFetch okudu; araç sayfayı özetleyerek verir ve bazıları kayıtlı kopyaydı. Bu yüzden web alıntılarındaki alan adlarını kod yazmadan önce sayfada bir kez daha kontrol edin.

## Özet tablo
| Robot | yasak_alan | izinli_alan | hiz_siniri | insan_mesafesi | saat | eklem_siniri |
|---|---|---|---|---|---|---|
| Unitree Go2 | YOK [K] | YOK [K] | Kısmi: SpeedLevel; gerçek tavan değil [K] | YOK; yalnız engelden kaçınma aç/kapa [K] | YOK [K] | YOK [K] |
| Unitree B2 | YOK [K] | YOK [K] | Kısmi, aynı [K] | YOK [K] | YOK [K] | YOK [K] |
| Unitree G1 | YOK [K] | YOK [K] | Kısmi: SetSpeedMode, anlamı yazmıyor [K] | YOK [K] | YOK [K] | YOK; sabit URDF sınırı var [K] |
| Pudu | ELLE (sanal duvar) [B]; API'de yalnız okuma [K] | YOK | ELLE 0.2-1.2 m/s [B] | YOK | YOK | uygulanmaz |
| Keenon | YOK | YOK | YOK (T8 kılavuzunda yalnız azami 1.2 m/s) [B] | YOK | YOK | uygulanmaz |
| Bear (Servi) | Şemada var, yazma RPC'si yok [B] | YOK | **API** (genel) [B]; bölgesel hız: yazma yok [B] | YOK | YOK | uygulanmaz |
| temi | **API** (sanal duvar çizgisi) [K] | Kısmi: kapalı duvar [Ç] | **API** [K] | Kısmi: genel engel mesafesi, insana özel değil [K] | YOK [K] | uygulanmaz |
| MiR | ELLE [B]; API'de bölge ucu görülmedi | ELLE, dolaylı [Ç] | ELLE; API olabilir, kimliği yayımlı değil | ELLE/fabrika güvenlik alanları [B] | YOK | uygulanmaz |
| OTTO | Ürün özelliği ("exclusion zones") [B]; API belgesi bulunamadı | YOK | Ürün özelliği ("speed limits") [B]; API belgesi bulunamadı | YOK | YOK | uygulanmaz |
| Spot | **API** (kutu/daire, süreli) [K] | Kısmi: rota koridoru [K] | **API** (komut/rota başına) [K] | Kısmi: genel engel payı [K] | Kısmi: yalnız Orbit görev takvimi [K] | Kısmi: yük-kalça sınırı [K] |
| Pepper/NAO | YOK | YOK | **API** (Pepper QiSDK, hedef başına) [B] | **API**, ama her engele; insana özel değil [B] | YOK | YOK (okunanlarda) |
| Booster T1/K1 | YOK [K] | YOK [K] | YOK; sunucu kendi sınırına kırpar [K] | YOK [K] | YOK [K] | YOK; sunucu kendi sınırını uygular [K] |
| Fourier GR-2 | YOK [B] | YOK [B] | YOK [B] | YOK [B] | YOK [B] | YOK [B] |
| AgiBot X2 | YOK [B] | YOK [B] | **API** (görev başına + hız kipi) [B] | YOK; engelden kaçınma aç/kapa [B] | YOK | okunmadı |
| AgiBot A2 | YOK [B] | YOK [B] | YOK; sabit aralık [B] | YOK [B] | YOK [B] | YOK; sabit aralık [B] |
| 1X NEO | YOK | YOK | YOK | YOK | YOK; yalnız iş takvimi [B] | YOK |
| Figure | YOK (resmi belge bulunamadı) | YOK | YOK | YOK | YOK | YOK |

## Ana sonuçlar
1. **Altı kuralın hepsini kabul eden robot yok.** En yakın üç: Spot, temi, Pepper.
2. **Hiçbirinde "insana mesafe" ayrı bir ayar değil.** Olanlar her engele uygulanan mesafe. "İnsana 2 m'de yavaşla, 1 m'de dur" için insanı bizim algılamamız gerekir.
3. **Hiçbirinde "şu saatlerde hareket yasak" ayarı belgelenmemiş.** Spot'un Orbit karartması yalnız takvimli görevleri engeller; elle sürüşü engellemez [Ç].
4. **Unitree'de resmi SDK'da bölge fonksiyonu yok** ve SpeedLevel hız sınırı sayılmaz (aşağıda).
5. Çevirici, "kabul edildi / kısmen / bizde kalıyor" ayrımını kullanıcıya göstermeli. Çoğu markada kuralların çoğu "bizde kalıyor".

---
## Unitree G1, Go2, B2
Kaynak: https://github.com/unitreerobotics/unitree_sdk2 (be1afa8, 2026-12-24), https://github.com/unitreerobotics/unitree_sdk2_python (814556d), https://github.com/unitreerobotics/unitree_ros2 (668d1ec). Erişim: herkese açık.

**Bölge (yasak/izinli)**: YOK [K]. `include` ve `example` içinde zone, fence, keep-out, virtual wall, forbid aradım; yalnız kumanda kolu "dead zone" çıktı.

**Hız**
- Go2/B2: `SportClient::SpeedLevel(int level)`, API id 1015, gövde `{"data": level}` [K].
- B2-EX başlığındaki açıklama (aynı 1015): "-1 low speed, 1 high speed. Global setting for the **joystick** speed range and stepping frequency; **it does not change the Move limits**" [K]. Yani `Move()` ile gelen komutu sınırlamaz. Go2/B2 başlıklarında açıklama yok; orada da aynı olduğu [Ç].
- B2-EX'te okuma da var: `GetSpeedLevel(int&)`, id 1026 [K].
- G1: `LocoClient::SetSpeedMode(int speed_mode)` [K]; değerlerin anlamı ve m/s karşılığı kodda yazmıyor.
- G1 komut: `SetVelocity(float vx, float vy, float omega, float duration=1.f)`. G1-D tekerlekli `AgvClient::Move`: vx [-1.5, 1.5] m/s, vyaw [-0.6, 0.6] rad/s [K]. Bunlar komut aralığı, ayar değil.
- `Move` gövde çerçevesinde (m/s, m/s, rad/s), aralık dışı değer kırpılır (B2-EX açıklaması) [K].

**İnsan/engel**: Go2 `ObstaclesAvoidClient::SwitchSet(bool)`, `SwitchGet`, `Move(x,y,yaw)`, `UseRemoteCommandFromApi(bool)`, `MoveToAbsolutePosition`, `MoveToIncrementPosition` [K]. Mesafe parametresi yok. Servis adı `obstacles_avoid`. G1 ve B2 için aynı istemci SDK'da yok [K].

**Eklem**: dışarıdan ayarlanan sınır yok [K]. Sabit fiziksel sınırlar URDF'te (rad): örn. G1 sol diz -0.087267..2.8798, sol dirsek -1.0472..2.0944 (`g1_29dof_rev_1_0.urdf`) [K]. `g1/common/terminations.hpp` hız/ısı/eğim denetleyen yardımcı kod içerir; robotun ayarı değil, bizim programda çalışır [K].

**Belge sitesi**: support.unitree.com yalnız başlık döndürdü, içerik okunamadı. SLAM/navigasyon servisi SDK2'de yok [K]. Aramada bu sitenin resmi olmayan bir kopyasında "slam_navigation_services_interface" başlığı görünüyor; kopyayı açmadım. **Açık soru:** resmi SLAM sayfasında bölge veya hız parametresi var mı? Bir tarayıcıyla elle bakılmalı.

## Pudu (BellaBot, KettyBot, PuduBot, CC1)
Kaynak: https://github.com/pudu-robotics/skills (ba5f3a3, 2026-05-14; Pudu'nun yayımladığı OpenAPI dosyaları) [K], https://open.pudutech.com/en, https://academy.pudutech.com/en/docs/cao-zuo-zhi-nan-M8DR (KettyBot), https://cdn.robotshop.com/media/P/Pud/RB-Pud-11/pdf/bellabot-User-manual.pdf
Erişim: şema herkese açık; çağrı için AppKey/AppSecret gerekir. Akış "Distributor/Merchant Platform" girişi ve robot bağlama ile başlıyor [B]. Ücret yazmıyor. Hızlı başlangıç ve OS SDK sayfalarının gövdesi açılmadı.

- **Yasak alan**: uygulamada sanal duvar; robotu duvarın önüne götürüp "Add" ile çizilir. Harita oluşturma/değiştirme için teknik destekten **yetki kodu** istenir [B].
- API'de harita yalnız okunur: `GET /map-service/v1/open/map` (`shopId`, `mapName`), dönüşte `zoneList[]{type,id,zoneNodeList[].vectorList}`, `elementList`, `resolution`, `origin` [K]. Özel bulut şemasında `MapElement.maxSpeed` (double) okunur [K]; birim yazmıyor. Harita yazan uç yok. `POST /open-platform-service/v1/switch_map` hazır haritalar arasında geçer [K]. Fikir: yasak alanlı ikinci haritayı elle çizip bununla geçmek [Ç].
- `POST /map-service/v1/open/traffic_control/list` trafik bölgelerini listeler; tanımlamaz [K].
- `POST /open-platform-service/v1/disaster/evacuate` (`shop_id`, `group_ids`) afet kaçış görevi; alan yasağı değil [K].
- **Hız**: elle. KettyBot 0.2-1.2 m/s; BellaBot 0.5-0.9, gelişmiş ayarda 1.0-1.2 m/s [B]. API'de hız ayarı yok; `speed` alanları ortalama hız istatistiği [K].
- PUDU OS SDK'da hız/harita ayarı olup olmadığı **bilinmiyor** (sayfa boş geldi). CC1'e özel belge okunmadı.

## Keenon (T serisi, W3)
Herkese açık geliştirici API belgesi bulamadım. T8 kılavuzu (https://bsai.com.mx/cdn/shop/files/usermanualT8.pdf, bayi sitesi) yalnız azami 1.2 m/s ve yeniden haritalama ihtiyacını anlatıyor; sanal duvar, saat veya mesafe ayarı yok [B]. W3 belgesi okunmadı. Sonuç: YOK.

## Bear Robotics (Servi)
Kaynak: https://base.api.bearrobotics.ai/v0.1/settings/ , https://base.api.bearrobotics.ai/v1.3/resources/Settings/ , https://base.api.bearrobotics.ai/v0.1/location/Zones/ , https://base.api.bearrobotics.ai/v0.1/location/Annotation/ , https://base.api.bearrobotics.ai/v0.1/robot/RobotApiService/ , https://cloud.api.bearrobotics.ai/v1.3/resources/LocationsAndMaps/
Erişim: gRPC belgesi herkese açık, "third-party clients" için. Kimlik bilgisinin nasıl alındığı okuduğum sayfalarda yok.

- **Hız [B]**: RPC `SetSetting`. v0.1 anahtarı `robot-max-vel-x`, değer string, m/s, en az 0.2, en çok 1.2, varsayılan 0.8. v1.3 örneği `navigation.max_linear_speed` = "0.8" (aralık yazmıyor). "during navigation" deniyor; `DriveRobot` komutunu da sınırladığı yazmıyor.
- **Bölgesel hız [B]**: `ParameterZone.points` (repeated Point2D, en az 3 nokta) + `speed_zone.max_speed_m_per_sec` (float).
- **Yasak alan [B]**: Annotation içinde `TYPE_RESTRICTED_OBSTACLE` ("robot cannot enter").
- Bu iki tip **yalnız mesaj şeması**. Okuduğum servis sayfalarında yazan RPC yok; haritalama aracında elle yapıldığı [Ç].
- Mission Control arayüzü okunmadı. Segway için araştırma yapılmadı.

## temi
Kaynak: https://github.com/robotemi/sdk (ae1c713, 2026-11-12, SDK 1.139.0, Apache 2.0). Android uygulaması olarak robotta çalışır. İzinler: `com.robotemi.permission.map`, `com.robotemi.permission.settings`. Hepsi [K]; dosyalar `temi/Robot.kt`, `temi/MapDataModel.kt`, `temi/SpeedLevel.kt`.

- **Yasak alan**: `Layer.upsertLayer(layerId: String?, layerCategory: Int, layerPoses: List<LayerPose>, tiltAngle: Int?)`, `VIRTUAL_WALL = 3`, en az 2 nokta. Sonra `Robot.upsertMapLayer(layer, floorId: Int? = null): Int`. `LayerPose(x: Float, y: Float, theta: Float)` harita koordinatı, 2 ondalığa yuvarlanır; metre olduğu [Ç] (haritada `resolution`, `origin_x`, `origin_y` var). Dönüş: 0 desteklenmiyor, 200 tamam, 400 geçersiz, 403 MAP izni yok, 413 harita dışı. Silme: `deleteMapLayer(layerId, layerCategory, floorId)`. Launcher 134+; başka kat için 1.137.0.5+.
  - Bu bir çizgi. Çokgen için ilk noktayı sona ekleyip kapatmak gerekir [Ç].
- **Zone**: `ZONE = 7`, en az 3 nokta. `ZoneProperty(name, speed: String, bypassObstacles: Boolean, obstacleAvoidanceDistance: Int)` **okunur**. Yazma yardımcısı ZONE kabul ediyor ama `layerData = ""` gönderiyor; yani hız özelliği bu yolla yazılamıyor. `upsertLayer` açıklaması ZONE'u hiç saymıyor. Bölge hızı ELLE sayılmalı.
  - Takip: `getAllZones()`, `getCurrentZones()`, `OnZoneEntranceStatusChangedListener`. Bölgeye girince bizim uygulama hız düşürebilir [Ç].
- **Hız**: `Robot.goToSpeed: SpeedLevel` (Java `setGoToSpeed`): VERY_HIGH 1.2, HIGH 0.9, MEDIUM 0.7, SLOW 0.5, VERY_SLOW 0.3 m/s (iki uç 137+). `SpeedLevel.customSpeed(0.1..1.5)` tek `goTo` çağrısında geçer; genel ayar yalnız seviyeyi yollar. `setCurrentGoToSpeed(0.3..1.5)`: yalnız bu uygulamanın başlattığı sürüş. `setFollowSpeed(SpeedLevel)`: SETTINGS izni. `skidJoy(x,y,smart)` için hız tavanı belgelenmemiş.
- **Mesafe**: `minimumObstacleDistance: Int`, 0-100, 5'in katı, SETTINGS izni. **Birim yazmıyor** (cm olduğu [Ç]). Bütün engeller için; insan ayrımı yok. `navigationSafety: SafetyLevel` HIGH/MEDIUM.
- **Durdurma**: `stopMovement()`. Saat: YOK.

## MiR
Kaynak: REST v2.7 (https://github.com/osrf/mir100-client içindeki üretici PDF'i, 2019), v2.10 (https://jk.solemedia.de/fileadmin/daten/Bilder/Intralogistik/MiR_Transportsystem/MiR100_MiR200/mir_mir250_rest_api_2100.pdf, bayi sitesi; metin `/paths`'te kesildi), MiR250 kılavuzu (aynı site, mir250_user_guide_12_en.pdf), https://manualmachine.com/mobileindustrialrobots/robotinterface/17897665-reference-guide
Erişim: robotun yerel ağında, `/api/v2.0.0`, Basic auth (kullanıcı + SHA-256 parola). Güncel 3.x belgesini açık bulamadım.

- **Yasak alan / hız bölgesi ELLE [B]**: harita düzenleyicide Forbidden, Preferred, Unpreferred, Speed, Directional, Limit-robots (Fleet). "The robot will never enter a forbidden zone, with three exceptions": göreli hareket, üstüne konan critical zone, elle sürüş. Hız bölgesi 0.1-1.5 m/s, varsayılan 0.8; "Maximum allowed speed" tavanını aşamaz.
- **API**: v2.7'de `/zones` ucu **yok** [K]. `PUT /maps/{guid}` gövdesinde `map` (byte), `metadata` (byte), `one_way_map` (byte), `origin_x/y/theta`, `resolution` var [K]; bölgelerin bu baytlarda saklandığı [Ç] ve biçimi belgesiz. Tersine çözmeye gerek yok, kullanılmamalı. v2.10 ve 3.x'te `/zones` var mı: **doğrulanamadı**.
- **Hız tavanı**: arayüzde System > Settings > Planner > Maximum allowed speed [B]. API'de `GET /settings`, `PUT /settings/{id}`, gövde `{"value": string}` [K]. Bu ayarın listede olduğu ve id'si belgede yok; izinli bir robotta `GET /settings` ile bakılmalı [Ç].
- **İnsan**: güvenlik lazerlerinin koruma alanları hıza göre değişir [B]; REST'ten ayarı görmedim. Muting sırasında küçülür.

## OTTO
Broşür: "traffic rules like speed limits and exclusion zones"; MES/ERP/WMS için "Open APIs" [B] (https://www.rockwellautomation.com/content/dam/rockwell-automation/documents/pdf/events/automate/otto-fleet-manager-brochure.pdf, https://ottomotors.com/fleet-manager). Uç adı ve biçim veren açık belge bulamadım. Erişim koşulu yazmıyor.

## Boston Dynamics Spot
Kaynak: https://github.com/boston-dynamics/spot-sdk (04537dd, 2026-09-10). SDK açık, BD SDK lisansı 20191101-BDSDK-SL. Robot ve kullanıcı girişi gerekir. Hepsi [K]; dosyalar `spot/`.

- **Yasak alan 1: `NoGoRegionProperties`** (`world_object.proto`)
  - `WorldObjectClient.mutate_world_objects(MutateWorldObjectRequest)`, servis `world-objects`, `Mutation.action = ACTION_ADD(1) / ACTION_CHANGE(2) / ACTION_DELETE(3)`, tip `WORLD_OBJECT_USER_NOGO = 8`.
  - `oneof region { Box2WithFrame box = 1; CircleWithFrame circle = 5; }`. **Çokgen yok.**
  - `Box2WithFrame { Box2 box (Vec2 size, m); string frame_name; SE3Pose frame_name_tform_box }`. `Circle { Vec2 center_pt; double radius (m) }`.
  - Çerçeve yalnız `vision` veya `odom`: harita çerçevesi değil. Haritadan dönüştürüp güncellemek gerekir [Ç].
  - `bool disable_foot_obstacle_generation = 2`, `disable_body_obstacle_generation = 3`, `disable_foot_obstacle_inflation = 4`.
  - `object_lifetime` (Duration) dolunca **kendiliğinden silinir**; boşsa servis varsayılanı kullanılır. Yenileme şart. Örnek: `user_nogo_regions.py`.
- **Yasak alan 2: `AddHazardsRequest`** (`hazard_avoidance.proto`): `Box2WithFrame`, `Circle` veya `CircleList`; `HazardType` örn. `TYPE_NEVER_STEP_ACROSS = 4`; `float margin` (m). Belge "**It is not a safety system**" diyor, 2-10 Hz yenileme istiyor.
- **İzinli alan (kısmi)**: GraphNav kayıtlı rotada gider; `TravelParams.max_corridor_distance` (double, m, koridorun yarı genişliği). Çokgen değil, yalnız GraphNav sürüşünde.
- **Hız**: `MobilityParams.vel_limit` ve `TravelParams.velocity_limit`, tip `SE2VelocityLimit { SE2Velocity max_vel; min_vel }`; `SE2Velocity { Vec2 linear (m/s); double angular (rad/s) }`. Kenar başına `Edge.Annotations.mobility_params`; harita ile rota limitinden daha katısı geçerli. **Komutla birlikte gider; okuduğum protolarda robot geneli kalıcı tavan yok.** Başka istemci limitsiz komut yollayabilir [Ç].
- **Mesafe (kısmi)**: `ObstacleParams.obstacle_avoidance_padding` (double, m, >= 0). Bütün engeller; yavaşla/dur ayrımı yok.
- **Area callback**: GraphNav bölgesinden geçmeden bizim servise sorar; `NavPolicy.OPTION_STOP = 2` ile bölgenin giriş veya çıkış noktasında durdurulabilir (yolun ortasında değil). Saat ve insan kuralını buraya bağlamak mümkün [Ç], yalnız GraphNav'da.
- **Saat (kısmi)**: Orbit `POST calendar/schedule`, `blackouts: [{startMs, endMs}]`, pazar başından itibaren ms (`client.py`). Yalnız takvimli görev.
- **Eklem (kısmi)**: `PayloadMassVolumeProperties.joint_limits` -> `JointLimits { string label [fr,fl,hr,hl]; repeated float hy; repeated float hx }`, rad. Yük çarpışması için, "only recommended for advanced development". Genel eklem sınırı değil. Kol için `max_linear_velocity` (m/s) var.

## SoftBank Pepper / NAO (NAOqi)
Kaynak: https://doc.nao6.maxtronics.com/naoqi/motion/reflexes-external-collision-api.html , https://doc.nao6.maxtronics.com/naoqi/motion/reflexes-external-collision.html , https://fileadmin.cs.lth.se/robot/nao/doc/naoqi/motion/control-walk-api.html , https://android.aldebaran.com/sdk/doc/javadoc/qisdk/com.aldebaran.qi.sdk.object.actuation/-go-to-config/set-max-speed.html . Belge açık. Kaynak kod deposu açılmadı; imzalar belgeden [B].

- **Mesafe**: `void ALMotionProxy::setOrthogonalSecurityDistance(const float& distance)` (m, varsayılan 0.40) ve `setTangentialSecurityDistance(const float& distance)` (m, varsayılan 0.10). Orthogonal, tangential'dan küçük olamaz; negatif tangential 0 yapılır.
  - Anlam: tam hızda engele yaklaşma mesafesi. Pepper'da hıza göre değişir (0.1 m/s'de 0.12 m, 0.55 m/s'de 0.40 m). Engel alana girince robot **durur**; ayrı "yavaşla" mesafesi yok. İnsan/eşya ayrımı yok.
  - `setExternalCollisionProtectionEnabled(name, enable)`: Pepper'da "All" ve "Move" kapatmak sahibin onayını ister. NAO'da yalnız "Move" uygulanmış.
  - `ALNavigation.setSecurityDistance` 1.22'den beri eski.
- **Hız**: QiSDK (Android, Pepper) `GoToConfig.setMaxSpeed(Optional<Float>)`, m/s, hedef başına. NAOqi `move(x, y, theta)` m/s, m/s, rad/s, FRAME_ROBOT. NAOqi'de kalıcı genel tavan görmedim.
- Yasak/izinli alan, saat: okuduğum sayfalarda YOK.

## Booster (T1, K1)
Kaynak: https://github.com/BoosterRobotics/booster_robotics_sdk (b002d9e, 2026-11-25), açık [K].
`B1LocoClient::Move(float vx, float vy, float vyaw)` m/s, m/s, rad/s: "The service clamps the requested velocity using limits from the active robot mode and model configuration". ArmController: "The server applies configured joint-position limits". İki sınırı da değiştiren fonksiyon yok. Bölge, mesafe, saat yok.

## Fourier (GR-2)
Kaynak: https://support.fftai.com/en/docs/GR-X-Humanoid-Robot/GR2/SDK/Aurora-SDK/reference/API_document/ , açık [B].
`AuroraClient.set_velocity(vx, vy, yaw, duration=1.0)` m/s, rad/s, s; `set_velocity_source(2)`. Sınır, bölge, mesafe fonksiyonu belgelenmemiş.

## AgiBot
- **X2** (https://x2-aimdk.agibot.com/en/latest/Interface/perception/navigation.html , .../control_mod/locomotion.html , .../control_mod/MC_control.html) [B]: `PncTaskRequest` (`/aima/te/pnc_task_request`): `max_forward_speed` m/s, varsayılan 0.8, görev başına; `pnc_mode` 0 kaçınma açık, 1 kapalı; `target_pose` harita koordinatı (m). Hız kipi `SetMcLocomotionSpeedMode`: LOW ileri +0.8, MEDIUM +1.2, HIGH +1.8 m/s. Kullanıcının hız komutları kipin sınırına kırpılır, yani gerçek ama kaba bir tavan. Navigasyon isteğe bağlı parça, satış sonrası destekle açılıyor.
  - `SetMcInputSource`: komut kaynağına `priority` (0-100) ve `timeout` (ms). Bizim geçidi en yüksek öncelikli kaynak yapmak denenebilir [Ç].
- **A2** (https://open.agibot.com/docs/en/aimdk/a2/v2_0/dev_guide/07-01-motion_control) [B]: sabit komut aralıkları (ileri -0.3..1.2 m/s) ve eklem aralıkları (rad); kullanıcı ayarı yok.

## 1X NEO, Figure
https://www.1x.tech/neo : uygulamada iş takvimi var; yasak oda, hız ayarı, API/SDK yok [B]. Figure için kullanıcı bölgesi anlatan resmi belge aramada çıkmadı; Figure'ın sitesini ayrıca taramadım.

---
## Çevirici için sonuç [Ç]
| Hedef | Çevrilebilecek kural | Kayıp |
|---|---|---|
| temi | yasak_alan -> kapalı sanal duvar; hiz_siniri -> goToSpeed (aşağı yuvarla) | insan, saat bizde |
| Spot | yasak_alan -> kutu/daire parçaları + yenileme; hiz_siniri -> her komuta vel_limit | çokgeni kapsayan kutular taşar; harita->vision dönüşümü |
| Bear | hiz_siniri -> SetSetting | bölgeler elle |
| Pepper | insan_mesafesi (yalnız "dur") -> setOrthogonalSecurityDistance; hız -> GoToConfig | "yavaşla" yok, her engele uygulanır |
| AgiBot X2 | hiz_siniri -> max_forward_speed / hız kipi | gerisi bizde |
| Pudu, MiR, OTTO | elle kurulum talimatı üret | API'den yazma belgesiz |
| Unitree, Booster, Fourier | hiçbiri; geçit bizde (komutu kırp) | hepsi bizde |

## Açılmayan veya eksik kalanlar
- support.unitree.com: yalnız başlık.
- open.pudutech.com OS SDK ve hızlı başlangıç: gövde boş.
- MiR REST 2.10: `/paths` sonrası kesik; Scribd kopyası yalnız başlık. 3.x bulunamadı.
- Keenon ve OTTO: açık API belgesi bulunamadı.
- Hiçbir şey gerçek robotta denenmedi.
