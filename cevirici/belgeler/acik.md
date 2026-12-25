# Açık format araştırması (erişim tarihi: 2026-12-25)

Etiketler: **[D]** = resmi belgede yazıyor, **[K]** = kaynak kodda/şemada okundu, **[Ç]** = çıkarım, sınanmadı.
Hiçbir çeviri gerçek robotta, ROS 2'de veya filo yazılımında çalıştırılmadı. Sadece VDA örnekleri JSON şemasına karşı doğrulandı.

## 0. Kural -> hedef özeti

| Kural | VDA 5050 3.0.1 | VDA 2.x | Open-RMF | Nav2 Jazzy |
|---|---|---|---|---|
| yasak_alan | BLOCKED zone | yok (sipariş üretirken kaçın) | kesen lane'leri kapat (yaklaşık) | KeepoutFilter maskesi (planlama düzeyi) |
| izinli_alan | tümleyeni BLOCKED parçalara böl | yok | alan dışına çıkan lane'leri kapat | maske: dışarısı 100, içerisi 0 |
| hiz_siniri | haritayı kaplayan SPEED_LIMIT veya edge.maximumSpeed | edge.maxSpeed | limits.linear[0] veya lane speed_limit | velocity_smoother + denetleyici azami hızı |
| insan_mesafesi | YOK | YOK | YOK | Collision Monitor circle (insan değil nokta sayar) |
| saat | alan yok; dışarıdan zamanlayıcı | aynı | alan yok; dışarıdan zamanlayıcı | alan yok; dışarıdan zamanlayıcı |
| eklem_siniri | YOK | YOK | YOK | YOK |

"YOK" satırlarında çevirici sessizce atlamamalı, "çevrilemedi" raporu vermeli. [Ç]
Boş hücrelerin hiçbiri sertifikalı güvenlik işlevi değildir. VDA 5050 "shall not be regarded or applied as a safety standard" der. [D]

## 1. VDA 5050

Kaynak: https://github.com/VDA5050/VDA5050 , etiket 3.0.1 (commit 903a7ef7962d2b61165e3d966ab36b12a0bf99e3)
- Belge: https://raw.githubusercontent.com/VDA5050/VDA5050/3.0.1/VDA5050_EN.md
- Şema: https://raw.githubusercontent.com/VDA5050/VDA5050/3.0.1/json_schemas/zoneSet.schema
- VDA sayfası 3.0.1'i 1 Aralık 2026 tarihiyle gösteriyor: https://www.vda.de/en/news/publications/publication/vda-5050 [D]

### Sürümler
- Git etiketleri: 2.0.0, 2.1.0, 3.0.0, 3.0.1. Güncel: **3.0.1**. [K]
- dev/3.1.0 yalnız dal, yayımlanmadı; başlığı hâlâ 3.0.0. Kullanma. 4.0.0 "Not planned". [K]/[D]
- VDA'nın 3.0 basın duyurusu 20 Nisan 2026: https://www.vda.de/en/press/press-releases/2026/260421_PM_VDA_5050_EN [D]
- GitHub ile VDA PDF'i ayrışırsa PDF geçerli; belge ile şema ayrışırsa belge geçerli (README). [D]
- Şema hataları sürüm beklemeden main'de düzeltiliyor. Etikete sabitle. [D]
- 3.0.0 zoneSet şemasında hata var: `"priorityFactor "`, `"penaltyFactor "` (sonda boşluk) ve `limitation` alan adı. 3.0.1'de düzeldi (`directedLimitation`, `bidirectedLimitation`). [K]

### zoneSet mesajı
Konu: önerilen yerel broker yolu `vda5050/v3/<manufacturer>/<serialNumber>/zoneSet`, QoS 0, filo -> robot. Konu "optional". [D]

Zorunlu kök alanlar [K]: headerId (integer >=0), timestamp (string, UTC `YYYY-MM-DDTHH:mm:ss.fffZ`), version ("3.0.1"), manufacturer, serialNumber, zoneSet.
- zoneSet: zorunlu mapId, zoneSetId (küresel tekil), zones[]; isteğe bağlı zoneSetDescriptor.
- zone: zorunlu zoneId (set içinde tekil), zoneType, vertices (>=3); isteğe bağlı zoneDescriptor.
- vertex: x, y number, **metre**.
- zoneType: BLOCKED, LINE_GUIDED, RELEASE, COORDINATED_REPLANNING, SPEED_LIMIT, ACTION, PRIORITY, PENALTY, DIRECTED, BIDIRECTED.
- SPEED_LIMIT: `maximumSpeed` zorunlu, m/s.
- RELEASE: `releaseLossBehavior` STOP | CONTINUE | EVACUATE; belgeye göre yoksa STOP; şema zorunlu tutmuyor.
- ACTION: entryActions, duringActions, exitActions üçü de zorunlu (boş dizi olabilir). zoneAction: actionType, blockingType (NONE|SOFT|SINGLE|HARD) zorunlu; actionId robot tarafından üretilir.
- PRIORITY priorityFactor / PENALTY penaltyFactor 0..1; DIRECTED direction(rad)+directedLimitation SOFT|RESTRICTED|STRICT; BIDIRECTED direction+bidirectedLimitation SOFT|RESTRICTED.

Geometri [D]: köşeler **saat yönünün tersine**, çokgen kapalı varsayılır (ilk noktayı tekrarlama), yalnız basit çokgen (kendini kesmez), delik alanı yok. Projeye özgü sağ el koordinat sistemi, z yukarı, metre, radyan [-pi, pi]. Zone harita sınırını aşmamalı.

Şema tuzağı [K, denendi]: bilinmeyen alanlar kabul ediliyor, `maximumSpeed: -1` de geçiyor. Çeviricide ayrı denetim gerekir: hız > 0, CCW, basit çokgen, sonlu sayı.

Örnek (şemadan geçti): vda5050/ornek_zoneSet.json

### Anlam
- Uygulayan **robot**tur; zone set'i değiştirip dağıtan yalnız filo kontrolüdür (6.4). [D]
- BLOCKED: "Mobile robots shall not enter this zone." İçine girerse veya kendini içinde bulursa durur, `BLOCKED_ZONE_VIOLATION` / CRITICAL bildirir. [D]
- BLOCKED, SPEED_LIMIT, RELEASE, LINE_GUIDED, COORDINATED_REPLANNING, ACTION **kontur tabanlı**: gövde + yükün herhangi bir parçası girince giriş sayılır. Yani çokgeni robot yarıçapı kadar şişirme gerekmez. PRIORITY, PENALTY, DIRECTED, BIDIRECTED kinematik merkeze göre. [D] (şişirme yorumu [Ç])
- SPEED_LIMIT zone başınadır, girişte hız zaten düşmüş olmalı; örtüşen zone ve edge hızlarında en düşük geçerli. [D]
- BLOCKED her örtüşmede üstündür, edge özelliklerinin de. [D]
- Destek isteğe bağlı: factsheet `typeSpecification.supportedZones` (dizi, isteğe bağlı alan). "Some mobile robots cannot process zones at all". Zone türü listede yoksa çeviri işe yaramaz; gönderim öncesi kontrol et. [D]
- Factsheet ayrıca set başına azami zone sayısını bildirebilir: `protocolLimits.maximumArrayLengths["zoneSet.zones"]`. [K]
- İçerik değişince **yeni zoneSetId** şart; aynı id -> `DUPLICATE_ZONE_SET` / WARNING, yeni içerik alınmaz. [D]
- Yeni set hep DISABLED gelir. `instantActions` ile `enableZoneSet` (parametre zoneSetId) göndermeden etkin değildir. Harita başına tek etkin set. state.zoneSets[].zoneSetStatus = ENABLED görülmeden "uygulandı" deme. Örnek: vda5050/ornek_enableZoneSet.json (şemadan geçti). [D]/[K]

### Kural çevirisi
- izinli_alan: "allowed" türü yok. Harita dikdörtgeni eksi izinli çokgen; delikli çokgen verilemediği için deliksiz basit parçalara (üçgen/yamuk) böl. [Ç] Harita sınırı şart.
- saat: zone'da zaman alanı yok. [K] Seçenekler [Ç]: (a) dış zamanlayıcı startPause/stopPause instantAction (her robot desteklemek zorunda [D]); (b) iki zoneSet arasında enableZoneSet. RELEASE + responses.leaseExpiry mutlak UTC süre sonudur [D], tekrarlayan günlük pencere değildir. Dikkat: stopPause donanım düğmesiyle başlatılan duraklatmayı da kaldırabilir [D]; otomatik gönderme riskli.
- insan_mesafesi, eklem_siniri: karşılığı yok. [K]

### 2.x
- 2.0.0 ve 2.1.0'da zone tanımı ve zoneSet konusu yok. Order ve state'te yalnız isteğe bağlı `zoneSetId` (string) var; içeriği protokol dışı. [K]
- `edges[].maxSpeed` (number, m/s, isteğe bağlı). 3.x'te adı **`maximumSpeed`**. [K]
- 2.1.0 edge `corridor` ekler (sapma sınırı, yasak alan değil). [D]
- hiz_siniri: her edge'e min(mevcut, sınır). Alan kuralları ancak siparişi üreten tarafta uygulanabilir. [Ç]

## 2. Open-RMF
Kaynaklar (main, 2026-12-25'te klonlandı):
- https://github.com/open-rmf/rmf_internal_msgs (5465c60) rmf_fleet_msgs/msg
- https://github.com/open-rmf/rmf_ros2 (5444664) rmf_fleet_adapter/src/rmf_fleet_adapter/agv/parse_graph.cpp, FleetUpdateHandle.cpp
- https://github.com/open-rmf/rmf_traffic_editor (f689916) building_map/level.py, vertex.py
- https://osrf.github.io/ros2multirobotbook/integration_nav-maps-strategies.html

### Mesajlar [K]
```
LaneRequest:        string fleet_name; uint64[] open_lanes; uint64[] close_lanes
SpeedLimitRequest:  string fleet_name; SpeedLimitedLane[] speed_limits; uint64[] remove_limits
SpeedLimitedLane:   uint64 lane_index; float64 speed_limit   # m/s
LaneStates:         string fleet_name; uint64[] closed_lanes; SpeedLimitedLane[] speed_limits
ClosedLanes:        string fleet_name; uint64[] closed_lanes
```
Konular: `lane_closure_requests`, `speed_limit_requests` (istek); `lane_states`, `closed_lanes` (durum). İstek aboneliği volatile QoS: adaptör yeniden başlarsa istek yeniden gönderilmeli. [K]/[Ç]

### Nav graph YAML (adaptörün okuduğu, metre) [K]
```yaml
building_name: building
doors: {}      # isteğe bağlı
lifts: {}      # isteğe bağlı
zones: {}      # isteğe bağlı, aşağı bak
levels:
  L1:
    vertices:
    - [x_m, y_m, {name: '', is_parking_spot: true, is_charger: true, is_holding_point: true}]
    lanes:
    - [başlangıç_idx, bitiş_idx, {speed_limit: 0.5, orientation_constraint: forward, door_name: k1, dock_name: d1, mutex: g1}]
```
- Her lane tek yönlü; iki yön = iki kayıt. Üretici iki yönlü lane'i ikiye açar.
- lane speed_limit yalnız > 0 ise okunur; 0 = sınırsız. vertex/lane indeksleri 0'dan, seviye içinde.
- orientation_constraint: forward | backward; başka değer hata atar.
- Gerçek örnek: rmf/office_nav.yaml (24 vertex, 54 lane). Eski ama okunan biçim.

### building.yaml (traffic-editor girdisi) [K]
- `coordinate_system: reference_image` ise birim **piksel**, y aşağı; dönüştürücü y'yi -1 ile çarpar, ölçümlerden ölçek alır. `cartesian_meters` ise metre.
- lane: `[v1, v2, {bidirectional: [4, true], graph_idx: [2, 0], orientation: [1, ""], speed_limit: [3, 0], ...}]`; ilk sayı tür (1 string, 2 int, 3 double, 4 bool).
- Öneri: building.yaml'ı değil üretilmiş nav graph'ı oku; ölçek/ters y derdi yok. [Ç]

### Yasak alan var mı?
- Keep-out çokgeni **yok**: depolarda arandı, bulunmadı. [K]
- Yeni `zones` (rmf_zone_msgs 4.3.0) var ama bu park yeri rezervasyonudur, yasak bölge değil: name, level, type, position[x,y], orientation, dims[x,y] (dönük dikdörtgen). İsim benzerliğine aldanma. [K]
- rmf_obstacle_msgs/Obstacle sadece mesaj tanımı (`human` sınıf örneği içerir). Bu klonlardaki rmf_ros2 ve rmf_demos içinde kullanan kod bulunmadı. [K]

### Çokgen çevirisi [Ç]
1. Çokgeni robotun `profile.footprint` yarıçapı (+ takip payı) kadar şişir. RMF lane'i çizgi olarak bilir.
2. Lane doğru parçası şişmiş çokgeni kesiyor/değiyor/içindeyse kapat. Uçlardan biri içindeyse de kapat.
3. İki yönü de kapat. izinli_alan: lane, içeri doğru küçültülmüş çokgenin tamamen içinde değilse kapat. İçbükey çokgende uçlara bakmak yetmez.
4. Çalışırken: LaneRequest. Kalıcı: nav graph'tan lane'i silmek. Lane silmek indeksleri kaydırır.

**İndeks tuzağı [K]:** LaneRequest indeksi parse_graph sonrası global indekstir, YAML sırası olmayabilir. Şunlar araya fazladan lane ekler: dock_name olan ve kapı/asansör giriş olayı taşıyan lane, zone geçişi + kapı, önceki seviyeler. Asansör hareket lane'leri sona eklenir. İndeksi ya `nav_graphs` konusundan al ya da parse_graph'ı birebir taklit et. Emin olunamıyorsa çeviri reddedilmeli.

### Etki ve sınır
- Kapalı lane planlayıcı tarafından geçilmez; plan kapanan lane'i içeriyorsa yeniden plan istenir. [K] Belge: "No robots will be commanded to travel on a closed lane until it is marked as open again." [D]
- Robotu durdurmaz: robot kendi yolunu kendi yazılımıyla sürer, engelden kaçarken lane'den çıkabilir. [Ç]
- SpeedLimitRequest <= 0 yok sayılır ve uyarı basılır; "sıfır hız" için lane kapat. [K]
- `remove_limits` sınırı tamamen siler, dosyadaki eski değere dönmez. [K]
- Hız sınırı değişimi `notify_graph_change` çağırmıyor (kapatma çağırıyor); yürüyen plan hemen güncellenmeyebilir. [K]/[Ç]
- Sınır adaptöre `destination.speed_limit` olarak gider; uygulamak adaptör + robotun işi. Demo adaptöründe `ignore_speed_limit` seçeneği var. [K]
- Özel adaptör bu iki konuya abone olmayabilir. full_control ve rmf_demos_fleet_adapter abonedir. [K]

### Filo ayarı [K]
`rmf_fleet.limits.linear: [hız m/s, ivme m/s2]`, `angular: [rad/s, rad/s2]`, `profile.footprint` ve `vicinity` yarıçap m. hiz_siniri: linear[0] = min(mevcut, sınır). Bu planlama varsayımıdır; robotun kendi azami hızını kısmaz. [Ç] Örnek: rmf/tinyRobot_config.yaml. İçinde demo parolası var, çeviriciye alma.

saat: alan yok. [K] Dış zamanlayıcı tüm lane'leri kapatabilir, ama bu lane üstündeki robotu durdurmaz. [Ç]
PauseRequest mesajı var (TYPE_PAUSE_IMMEDIATELY=0, AT_CHECKPOINT=1, RESUME=2; konu robot_pause_requests); rmf_ros2 içinde yalnız mock_traffic_light'ta geçtiği görüldü; genel durdurma yolu sayma. [K]

## 3. MassRobotics AMR Interop
Kaynak: https://github.com/MassRobotics-AMR/AMR_Interop_Standard (f9357a4, son commit 2021-10-08), PDF "Version 1.0"
- Yalnız iki mesaj: identityReport ve statusReport. Zone, yasak alan veya komut yok. [K]
- Tek hız alanı `identityReport.maxSpeed` (number, m/s): robotun bildirdiği özellik, sınır değil. `velocity.linear` ölçüm. [K]
- "not to be relied upon for any purposes related to safety". [D]
- Sonuç: çeviri hedefi değil; en fazla durum okuma kaynağı.
- 2.0 sürümünü anlatan 2022 tarihli bir yazı var (logisticsviewpoints.com) ama sayfa yönlendirme döngüsüyle **açılmadı**. Resmi depoda 2.0 yok. 2.0'ın içeriği bilinmiyor.
- ISO 21423:2026 (IMR iletişim ve birlikte çalışabilirlik) 2026-10-14'te yayımlandı; güvenlik standardı değil. https://committee.iso.org/standard/86749.html [D] Metin ücretli, okunmadı; zone içerip içermediği bilinmiyor.

## 4. Nav2
Kaynak: https://github.com/ros-navigation/navigation2 , dal jazzy (1.3.14, commit 7d8a187fe539ee978d87b5462b31fd50cca1b879). Karşılaştırma: kilted 1.4.2, lyrical 1.5.4 (f59cf36), main.

### CostmapFilterInfo [K]
```
std_msgs/Header header
uint8 type                # 0 keepout, 1 hız %, 2 hız m/s, 3 binary (3 yalnız filter_values.hpp'de, msg yorumunda yok)
string filter_mask_topic
float32 base              # değer = maske * multiplier + base
float32 multiplier
```
Sunucu düğümü `costmap_filter_info_server`: filter_info_topic, type, mask_topic, base (0.0), multiplier (1.0). Bilgi ve maske aboneliği transient_local + reliable, derinlik 1. [K]

### Maske YAML (map_server) [K]
```yaml
image: maske.pgm          # göreli yol YAML klasörüne göre
mode: scale               # trinary (varsayılan) | scale | raw
resolution: 0.05          # m/piksel
origin: [x, y, 0.0]       # SOL ALT köşe, m, m, rad; yaw 0 olmalı
negate: 0
occupied_thresh: 1.0
free_thresh: 0.0
```
mode dışındaki hepsi zorunlu. Görüntünün ilk satırı en büyük y'dir (dikey çevrilir). Çerçeve kodda sabit `map`. LoadMap servisi: `map_url`.

Piksel p (0..255, gri) -> doluluk:
- n = p/255 (float32); negate 0 ise n = 1 - p/255 (siyah = dolu)
- trinary: n >= occupied_thresh -> 100; n <= free_thresh -> 0; arası -1
- scale: aynı uçlar; arası round(100*(n-free)/(occ-free)), yarım sıfırdan uzağa yuvarlanır
- trinary ve scale: alfa < 255 -> -1
- raw: değer = p, 0..100 aynen; 101..255 -> -1. negate ve eşikler etkisiz (yine de YAML'da zorunlu).
- scale, eşik 0/1, negate 0 için ters: p = floor(255*(1-k/100)+0.5). k = 0..100 hepsi kayıpsız döner (sayısal denendi).
Öneri: alfasız 8 bit PGM. raw en basit: p = k. [Ç]

Maliyet: round(k*254/100). Yalnız k=100 -> 254 LETHAL. k=99 -> 251, yani ölümcül değil, planlayıcı geçebilir. -1 -> dokunma. Keepout için tam 100 kullan. [K]

### Origin yaw: SAYGI GÖRMÜYOR [K]
`CostmapFilter::worldToMask` yalnız origin.position.x/y, resolution, width, height kullanır; orientation hiç okunmaz. map_server yaw'ı mesaja yazar ama filtre yok sayar. Kilted aynı; lyrical/main'de kod `nav2_util::worldToMap`'e taşındı, yine yaw yok. Belge de "yaw ... should be equal to zero" diyor (keepout eğitimi). Çevirici: çokgeni harita çerçevesinde eksenlere paralel rasterle, yaw hep 0. Dönük harita YAML'ı girerse reddet veya yeniden örnekle.

### KeepoutFilter
- Parametreler: `<ad>.enabled` (true), `filter_info_topic` (zorunlu), `transform_tolerance` (0.1), `override_lethal_cost` (false), `lethal_override_cost` (252). `<ad>/toggle_filter` SetBool servisi filtreyi **kapatabilir**. base/multiplier 0/1 olmalı. [K]
- override_lethal_cost=true iken robot yasak alandaysa maske düşük maliyete iner (çıkabilsin diye). [K]
- Maske dışı hücreler değişmez: maske dışı = **serbest**. izinli_alan için maske tüm haritayı kaplamalı. [K]
- Maske gelmediyse yalnız uyarı basar, filtre etkisizdir (açık başarısız). [K]
- `filters:` listesindeki filtreler inflation dahil tüm katmanlardan **sonra** çalışır, bu yüzden yasak alan şişirilmez. [K] Merkez noktasıyla planlayan planlayıcıda gövde alana taşabilir; çokgeni robot yarıçapı kadar büyüt. [Ç] Hücre doldurmada "merkez içeride" değil "hücreye değen" kuralı kullan.
- Global costmap: plan etrafından dolaşır. Local costmap: denetleyici girmemeye çalışır. Belge ikisini ayrı anlatır; ikisine de ekle. [D]/[Ç]
- Teleop'u durdurmaz: filtre yalnız costmap yazar, cmd_vel'e dokunmaz. [K] assisted_teleop davranışı costmap çarpışma denetimi yapar; düz teleop yapmaz. [K]/[Ç]

### SpeedFilter
- Robot **merkezinin** bulunduğu hücreye bakar, `speed_limit` konusuna SpeedLimit {header, bool percentage, float64 speed_limit; 0.0 = sınırsız} yollar. [K]
- Maske 0 = sınırsız. 1..100: limit = k*multiplier + base. type 2 m/s için: base 0, multiplier 0.01, k = floor(v*100) -> 0.01..1.00 m/s. Daha hızlı için multiplier = vmaks/100. [Ç, formül K] **k = 0 çıkarsa (v < 0.01 m/s) sınırsız olur**; en az 1 yap veya reddet.
- Tuzak: sonuç tam 0 ise "sınırsız" anlamına gelir; negatif veya %100 üstü de sınırsıza çevrilir. Hız 0 isteniyorsa keepout kullan. [K]
- Tuzak: robot maske dışına çıkınca veya hücre -1 ise hiçbir şey yayımlanmaz, **son sınır kalır**. Sınırsızdan maske dışına çıkarsa sınırsız kalır. Maske tüm haritayı kaplasın. [K]
- Yalnız değişince yayımlar ve QoS volatile: controller_server yeniden başlarsa sınırı kaçırabilir. [K]/[Ç]
- Yalnız controller_server uygular (`speed_limit_topic`, varsayılan "speed_limit"). Teleop, davranışlar (spin/backup), docking etkilenmez. [K]/[Ç]
- **Mutlak sınır hızı ARTIRABİLİR** [K]: jazzy RPP `desired_linear_vel = speed_limit`; MPPI oranı 1'i aşabilir; Graceful da üst sınıra bakmaz ve v_linear_min'in altına inmez. DWB yalnız sınır < taban ise uygular. Çevirici: limit = min(istenen, taban hız).
- Speed filter global ve local costmap'te aynı anda açılmamalı. [D] https://docs.nav2.org/tutorials/docs/navigation2_with_speed_filter.html
- Lyrical isteğe bağlı yol önden bakışı ekler; jazzy'de yok, yani yavaşlama alana girince başlar. [K]

### BinaryFilter (type 3) [K]
base + k*multiplier > flip_threshold ise std_msgs/Bool değişir. Maske dışında varsayılan duruma döner (SpeedFilter'dan farklı). Kendi başına robotu durdurmaz.

### hiz_siniri (küresel)
velocity_smoother: `max_velocity: [x, y, theta]` varsayılan [0.5, 0.0, 2.5], `min_velocity` [-0.5, 0.0, -2.5]. Eksen eksen kırpar: holonom robotta bileşke hız sqrt(vx2+vy2) sınırı aşabilir. Güvenli seçim vx, vy <= v/sqrt(2). [K]/[Ç] İvme sınırı yüzünden düşüş anlık değildir. Denetleyicinin kendi azami hızını da düşür.
Jazzy zinciri: denetleyici -> cmd_vel_nav -> velocity_smoother -> cmd_vel_smoothed -> collision_monitor -> cmd_vel. [K] Doğrudan cmd_vel'e yazan düğüm ikisini de atlar. [Ç]

### Collision Monitor [K]
Belge/örnek: nav2/jazzy/collision_monitor_params.yaml
- Şekil `type`: polygon | circle | velocity_polygon. `action_type`: stop | slowdown | limit | approach | none.
- polygon `points` **string**: "[[0.3, 0.3], ...]", robot taban çerçevesi, m. circle: `radius` (double) veya `polygon_sub_topic` (Float32).
- min_points 4; slowdown_ratio 0.5; linear_limit 0.5 m/s; angular_limit 0.5 rad/s; time_before_collision 2.0 s; simulation_time_step 0.1 s (varsayılanlar).
- Kaynak `type`: scan | pointcloud | range | polygon. pointcloud: min_height 0.05, max_height 0.5, min_range 0. Çokgen başına `sources_names`.
- Sınırlar **yalnız şeklin içinde nokta varken** geçerli; küresel hız sınırı değildir. limit tüm bileşenleri aynı oranla küçültür.
- Kaynak verisi yok/eski ise (source_timeout, varsayılan 2.0 s) STOP. source_timeout 0 bu korumayı kapatır. `~/toggle` servisi tüm izlemeyi kapatabilir.
- cmd_vel geldiğinde çalışır; zincirdeki teleop'u da sınırlar, zincir dışını sınırlamaz.

insan_mesafesi çevirisi [Ç]: şekil **insan tanımaz**, nokta sayar.
```yaml
polygons: ["InsanDur", "InsanYavas"]
InsanDur:   {type: circle, radius: <dur_m + robot yarıçapı>, action_type: stop, min_points: 1, enabled: true, sources_names: ["insan"]}
InsanYavas: {type: circle, radius: <yavas_m + robot yarıçapı>, action_type: limit, linear_limit: 0.3, angular_limit: 0.5, min_points: 1, enabled: true, sources_names: ["insan"]}
observation_sources: ["insan"]
insan: {type: pointcloud, topic: /insan_noktalari, min_height: 0.0, max_height: 2.0, enabled: true}
```
Algılayıcı /insan_noktalari'na insan başına nokta basar. İnsan yokken de düzenli **boş PointCloud2** basmalı, yoksa kaynak eskir ve robot durur (doğru yönde başarısızlık). `polygon` kaynağı bunun için uygun değil: boş veri = geçersiz = STOP. Yarıçap taban merkezinden ölçülür, kural gövdeden ise robot yarıçapını ekle. "scan" kaynağıyla her engelde durur: daha tutucu.

### Vector Object Server
- Jazzy ve kilted dallarında **yok**; lyrical ve main'de var. [K] Belge: https://docs.nav2.org/configuration/packages/map_server/configuring-vector-object-server.html
- Düğüm `vector_object_server`: map_topic "vo_map", global_frame_id "map", resolution 0.05, default_value -1, overlay_type 0 (0 sıra, 1 en büyük, 2 en küçük), update_frequency 1.0, transform_tolerance 0.1, shapes [ad...]; kodda ayrıca enforce_global_frame_id false.
- Polygon: type "polygon", points düz liste [x1,y1,x2,y2,...] (>=3 nokta), closed true, value 100, frame_id, uuid. Circle: center [x,y], radius, fill true, value.
- Servisler: ~/add_shapes, ~/get_shapes, ~/remove_shapes. PolygonObject.msg: header, uuid, Point32[] points, bool closed, int8 value. Aynı uuid = güncelleme.
- Harita yalnız şekillerin sınır kutusunu kaplar. [K] Bu yüzden speed filter'da kutudan çıkan robotta son sınır kalabilir; keepout'ta sorun yok; izinli_alan tersini ifade edemez. Çözüm: haritayı kaplayan değer 0 dikdörtgenini ilk şekil yap, overlay 0. [Ç]
- Speed filter ile default_value 0 olmalı; -1 hata basıp eski sınırı bırakır. [K]
- Doldurma "hücre merkezi içeride" kuralıyla: kenarda yarım hücre eksik kalabilir. [K]

### saat
Nav2'de zaman alanı yok (incelenen filtre, izleyici ve yumuşatıcı parametrelerinde bulunmadı). [K] Gece yarısını aşan pencereyi ve saat dilimini dış zamanlayıcı çözmeli. [Ç]

## 5. Açılmayan / doğrulanmayan
- logisticsviewpoints.com MassRobotics 2.0 yazısı: açılmadı (yönlendirme döngüsü).
- ISO 21423 tam metni: ücretli, okunmadı.
- VDA PDF 3.0.1 ile GitHub belgesi karşılaştırılmadı.
- docs.nav2.org, vda.de ve iso.org sayfaları saklı kopyadan özetle okundu; kod iddiaları doğrudan kaynaktan.
- Hiçbir ROS 2 düğümü çalıştırılmadı.

## 6. Kaydedilen dosyalar
- vda5050/*.schema (3.0.1), v3.0.0/zoneSet.schema, v2.1.0/*.schema, VDA5050_EN_3.0.1.md, ornek_*.json
- rmf/: office_nav.yaml, office.building.yaml, tinyRobot_config.yaml, *.msg, parse_graph.cpp, level.py, Supergraph.cpp
- nav2/jazzy/, nav2/lyrical/: ilgili kaynaklar
- mass/AMR_Interop_Standard.json
- Tam klonlar: */src/
