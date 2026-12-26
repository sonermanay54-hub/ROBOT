# Robot bağlantıları

> **Hiçbir bağlantı gerçek robotta denenmedi.** Bu bir prototiptir, sertifikalı güvenlik
> ürünü değildir. Robotun kendi acil durdurması her zaman elinizin altında olmalı.

| Bağlantı | Gerçek kütüphaneyle sınandı mı? | Gerçek robotta? |
|---|---|---|
| ROS 2 (`baglanti/ros2.py`) | Evet: ROS 2 Jazzy, aynı bilgisayarda | **Gerçek robotta denenmedi** |
| Unitree G1 (`baglanti/unitree.py`) | Evet: unitree_sdk2py 1.0.2 ve gerçek DDS; karşıdaki robot sahte | **Gerçek robotta denenmedi** |
| Unitree Go2 (`baglanti/unitree.py`) | Evet: aynı şekilde | **Gerçek robotta denenmedi** |

## Bu katmanın göremediği yollar

Yalnızca kendisinden geçen komutu sınırlar. Şunlar ayrı yollardır, buradan görülmez ve durdurulmaz:

- robotun kendi telefon uygulaması,
- Bluetooth ya da radyo kumandası,
- robotun kendi üstünde çalışan özerklik (engelden kaçma, takip, hazır hareketler),
- aynı ağdaki başka bir program (Unitree SDK'sına da, ROS konusuna da herkes yazabilir),
- kapalı yazılımlı robotun SDK'ya açılmamış her davranışı.

Robot verilen komutla açıklanamayan bir hızda ya da dönüşte ise motor "alarm" yazar. Bu haber vermektir, engellemek değildir.

## Robotun kendi zaman aşımı

Program ölürse, bilgisayar kapanırsa ya da ağ koparsa bu katman robotu **durduramaz**. Robotun komut kesilince kendisi durması
şarttır. Havada ölçün (`kill -9`), sonra bağlantıya yazın: `UnitreeG1(..., olculen_zaman_asimi=0.6)` ya da ROS 2'de
`--zaman-asimi 0.6`. Yazılmazsa geçit açılırken uyarır; `gecit.uyarilar` içinde de durur. Uyarı yalnız haber verir, engellemez.

`dur` ayrı bir istemciden gider: hız komutu yanıt beklerken takılırsa durdur düğmesi onu beklemez. Aynı ağ koptuysa ikisi de gitmez.

## Konum: odometriden mekana geçiş

`MekanKaymasi(x, y, yon_derece)` zorunludur: odometrinin sıfır noktası mekanda nerede ve +x yönü
mekanda kaç derece. Robotu bilinen bir noktaya, bilinen yöne koyup başlatarak ölçün.

**Sınır:** kayma sabittir. Odometri yürüdükçe hata biriktirir; yasak alanlar da o kadar kayar ve
yazılım yavaş biriken kaymayı anlayamaz (donmuş ya da açıkça yanlış yönlü konumu anlar, robotu kilitler). Haritaya göre konum (AMCL, `map -> odom` tf dönüşümü) doğrudan **desteklenmiyor**; konumu ve hızı
`nav_msgs/Odometry` olarak yayınlayan bir düğüm `--odom` ve `--odom-cercevesi` ile verilebilir.
Uzun çalışmada düzenli olarak bilinen noktaya dönüp yeniden başlatmak ya da dışarıdan konum
ölçmek gerekir. Odometri sıfırlanırsa (robot yeniden başlarsa) kayma da yeniden ölçülmelidir.

## İkinci konum kaynağı (0.7.0, isteğe bağlı, kapalı gelir)

Tek kaynak baştan kaymış, geç gelen ya da yavaşça akan konumu belli etmeyebilir. İkinci, **bağımsız** bir kaynak verilirse çekirdek ikisini
karşılaştırır, 30 cm ya da 20 derece ayrışınca robotu durdurup onay ister. ROS 2'de:

    python -m robot_siniri.baglanti.ros2 --kurallar kurallar.json \
      --odom /tavan_konumu --odom-cercevesi harita --kayma 0 0 0 \
      --ikinci /odom --ikinci-cercevesi odom --ikinci-kayma 1.0 2.0 90

- **Hangisi birinci olmalı?** Uzun yolda kaymayan (tavandaki kamera, haritaya göre konum). İkinci, zamanla birinciye uydurulur; o yüzden teker ya da
  bacak odometrisi ikinci olmalı. Ters konursa odometrinin yavaş kayması (metrede 3 cm'ye kadar) görülmez. Birinci kaynak hız da taşımalı
  (`nav_msgs/Odometry`); ikincisi `--ikinci-tur poz` ile hızsız `geometry_msgs/PoseStamped` olabilir.
- İkinci kaynak istenmişse **zorunludur**: hiç gelmezse, susarsa, 0,5 s'den eskirse, başka çerçeveyle gelirse robot durur. Sessizce tek kaynağa düşmez.
  Saniyede en az birkaç mesaj, robot dururken de gelmeli. Yalnız robot kımıldayınca yayınlanan konum burada işe yaramaz.
- Yeniden sıfırlanan odometri iki konumu ayrıştırır: robot kilitlenir, yerine bakıp onaylamak gerekir.

**İki kaynak gerçekten bağımsız mı?** Değilse ikisi birlikte yanılır ve **hiçbir şey görülmez**. Şunlar bağımsız DEĞİLDİR:
- **Ortak başlangıç yeri.** İki kayma aynı ölçüden yazıldıysa ya da ikinci kaynak ilk yerini birinciden aldıysa, o ölçünün yanlışı ikisine de geçer.
  `--kayma` ile `--ikinci-kayma` ayrı ayrı ölçülmeli.
- **Biri öbürünü besliyor.** AMCL gibi haritaya göre konum bulan düğümler hareketi odometriden okur (ayarlarında odometri çerçevesi ve odometri
  gürültüsü var); odometriyi içine katan bir süzgecin (EKF) çıktısı da öyledir. Aynı tekerin konumunu iki adla vermek denetim değildir.
- **Aynı sensör.** İkisi de aynı kameraya, aynı lidara ya da aynı IMU'ya dayanıyorsa o sensörün hatası ortaktır.

Düğüm kolay olanları söyler ve çalışırken uyarı yazar: iki konuyu aynı düğüm yayınlıyorsa, birinin yayıncısı doğrudan öbürünü dinliyorsa, iki
kayma aynı sayıysa. Yalnız doğrudan bağları görür (tf ya da ara düğüm üzerinden olanı görmez); **uyarı çıkmaması bağımsız oldukları anlamına gelmez.**

Denemesi: robotun yolunu ve hızını %40 gösteren konumla duvara sürülen robot, gerçek ROS 2 üstünde tek kaynakla 3,5 m, iki kaynakla 1,1 m gidip durdu
(birer deneme).

Unitree'de: `UnitreeG1(..., ikinci_kaynagi=islev)`; işlev `IkinciKonum` ya da `None` döndürür (mekan ekseni, aynı tek yönlü saat). Unitree'nin okuduğumuz
belgelerinde birbirinden bağımsız iki konum görmedik, o yüzden hazır kaynak **yok**; tavandaki kamera gibi dışarıdan bir ölçüm gerekir.

---

## ROS 2

`/cmd_vel_ham` (ham komut) → Geçit → `/cmd_vel`. Durum `/odom`, insanlar `geometry_msgs/PoseArray`.

    python -m robot_siniri.baglanti.ros2 --kurallar kurallar.json --kayma 1.0 2.0 90 --insan /insanlar

- `/odom` (`nav_msgs/Odometry`): `header.frame_id` = `odom` olmalı, hız `child_frame_id` yani gövde
  ekseninde. Bu ayrım mesajın kendi tanımında yazıyor (kurulu `nav_msgs/msg/Odometry.msg` okundu).
- İnsanlar: her poz bir insan, `frame_id` = `mekan` ya da `odom`. Boş liste "bakıldı, kimse yok"
  demektir; mesaj gelmemesi "bilinmiyor" demektir ve insan kuralı varsa robot durur. Mesajda hız
  olmadığından motor hızlı yürüyüş (1,6 m/s) varsayar.
- Twist'in yalnız x, y ve dönüş bileşeni geçer. Eklem komutu yoktur; dosyada eklem kuralı varsa ve
  profilde o eklem yoksa düğüm açılmaz.
- Saat kuralı bilgisayarın yerel saatini kullanır. Docker'da saat dilimi çoğu zaman UTC'dir, ayarlayın.

### Zaman

- Ölçüm anı = `simdi - (ROS şimdi - damga)`. Geç gelen mesaj varış anıyla değil yaşıyla görünür.
  Damgasız, gelecekten ya da öncekinden eski damgalı mesaj atılır (`atilan` sayacı).
- Gönderen başka bilgisayarsa saatler chrony/NTP ile eşit olmalı. Değilse robot durur (güvenli taraf);
  ama gönderenin saati 0,3 s ileriyse 0,3 s'lik gecikme görünmez.
- ROS saati atlarsa, durursa ya da gerçek zamandan %2'den fazla farklı akarsa veri silinir ve robot
  en az 0,5 s durur.
- `use_sim_time` açıkken düğüm açılmaz; benzetimde `--benzetim` verin. Benzetim gerçek zamandan
  belirgin yavaşsa sürekli durur.

### Sıra numarası

`Twist` mesajında ne zaman ne sıra var. Uydurmuyoruz:

- Zaman olarak ara katmanın **gönderim zamanı** kullanılır (rclpy `MessageInfo.source_timestamp`;
  Fast DDS ve Cyclone DDS ile dolu geldiği görüldü). Yolda geciken komut yakalanır.
- Sıra, düğümün kendi sayacıdır. Yalnızca aynı komutun iki kez işlenmemesini sağlar; kaybolan komutu
  göstermez.
- **Yakalanamayan:** eski bir kaydı şimdi yeniden *yayınlayan* program (rosbag gibi). Mesaj yeni
  gönderilmiş görünür. Bunu isteyen `TwistStamped` ve `--ham-damgali` kullansın. O da sahte damgaya
  karşı koruma değildir.
- `/cmd_vel_ham` konusuna birden çok düğüm yazarsa komutlar karışır. Önüne twist_mux koyun.

### QoS

Girişler BEST_EFFORT, kuyruk 1: en taze veri, eski mesaj yeniden istenmez. Çıkış RELIABLE, kuyruk 1:
RELIABLE isteyen sürücü BEST_EFFORT yayını alamaz. Mesaj ömrü (lifespan) bilerek konmadı; saatler
kaymışsa "dur" mesajını da düşürebilirdi.

### /cmd_vel'e TEK yazan bu düğüm olmalı

**Aksi halde sınırlar atlanır.** Üç adım:

1. *Yeniden adlandırma.* Eskiden `/cmd_vel`'e yazan her düğümü ham konuya yönlendirin:
   `ros2 run <paket> <düğüm> --ros-args -r /cmd_vel:=/cmd_vel_ham`. Sonra
   `ros2 topic info /cmd_vel -v` çıktısında tek yayıncı kalmalı.
2. *twist_mux* birden çok kaynak varsa geçitten **önce** gelir, sonra değil:
   `-r cmd_vel_out:=/cmd_vel_ham` ve ayarda `use_stamped: false` (twist_mux 4.5.0 ile yalnızca açılışı ve
   konu adları denendi). Geçitten sonraya konursa yüksek öncelikli kaynak sınırları atlar.
3. *SROS2.* İlk ikisi düzendir, kilit değildir. Ağdaki herkes yine yazabilir. Kilit için erişim izni:
   `/cmd_vel` yayın iznini yalnız bu düğüme verin ve `ROS_SECURITY_ENABLE=true`,
   `ROS_SECURITY_STRATEGY=Enforce` kullanın. Robot sürücüsü de güvenlik açık çalışmalı.

İzin dosyasının asıl kısmı:

    <enclave path="/robot_siniri"><profiles><profile ns="/" node="robot_siniri">
      <topics publish="ALLOW"><topic>cmd_vel</topic><topic>rosout</topic><topic>parameter_events</topic></topics>
      <topics subscribe="ALLOW"><topic>cmd_vel_ham</topic><topic>odom</topic><topic>insanlar</topic>
        <topic>parameter_events</topic><topic>clock</topic></topics>
      <services request="ALLOW" reply="ALLOW"><service>~/get_parameters</service> ... </services>
    </profile></profiles></enclave>

Denendi (Cyclone DDS, Enforce): `/cmd_vel` izni olmayan düğüm yayıncı kuramadı, bu düğüm kurabildi.
Uçtan uca hareket testi güvenlik açıkken yapılmadı.

Düğüm ikinci bir yayıncı görürse sıfır hız yayınlar ve hata yazar. Ama ötekini susturamaz; iki yayın
yarışır. Testte kaçak yayıncının mesajının robota ulaştığı da gösterildi.

### Program ölürse

Normal kapanışta (Ctrl+C, SIGTERM) sıfır hız yayınlanır. Ani ölümde (SIGKILL, elektrik) **hiçbir şey
gitmez**; robot son komutla kalır, durması sürücünün kendi zaman aşımına bağlıdır. Örneğin
ros2_control diff_drive_controller'da `cmd_vel_timeout` varsayılanı 0,5 s, 0 ise kapalı. Kendi
robotunuzunkini bulun ve havada deneyin; zaman aşımı yoksa bu katmanı kullanmayın.

### Ne sınandı

25 ve 26 Aralık 2026. RoboStack (conda-forge + robostack-jazzy) ile gerçek ROS 2 Jazzy: rclpy 7.1.12,
Python 3.12.16, Linux x86_64, yalnız localhost. Hem `rmw_fastrtps_cpp` hem `rmw_cyclonedds_cpp` ile
`testler/ros2_gercek_test.py`: **23 passed** (yaklaşık 40 s).

Kapsam: sınırlı komut, damgalı giriş/çıkış, geciken komut ve odometri, yanlış çerçeve, insan mesafesi,
ikinci yayıncı, ikinci konum kaynağı (susma, gecikme, başka çerçeve, sıfırlanma, bağımlı kaynak uyarısı), benzetim saatinin başa sarması ve durması, ayrı süreçte SIGTERM ve SIGKILL.
Sınanmadı: iki ayrı bilgisayar, kablosuz ağ, gerçek sürücü, Nav2, Windows.

    micromamba create -n ros -c robostack-jazzy -c conda-forge python=3.12 ros-jazzy-rclpy \
      ros-jazzy-geometry-msgs ros-jazzy-nav-msgs ros-jazzy-rmw-fastrtps-cpp pytest
    ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_DOMAIN_ID=77 python -m pytest testler/ros2_gercek_test.py

---

## Unitree G1 (EDU) ve Go2

    from robot_siniri.baglanti.ros2 import MekanKaymasi
    from robot_siniri.baglanti.unitree import UnitreeG1, g1_kol_eklemleri
    b = UnitreeG1("eth0", MekanKaymasi(5.0, 4.0, 90.0), kol_serbestlik=29, insan_kaynagi=algilama)
    profil = RobotProfili(eklemler=g1_kol_eklemleri(29), ...)   # fren, gecikme: ÖLÇÜN

Robotu ayağa kaldırmak ve yürüme kipine almak insanın işidir, kod bunu yapmaz. `Damp` ve `ZeroTorque`
hiçbir yerde çağrılmaz (robot düşebilir).

| | G1 | Go2 |
|---|---|---|
| Hız komutu | `LocoClient.SetVelocity(vx, vy, wz, süre)` | `SportClient.Move(vx, vy, wz)` |
| Durma | `SetVelocity(0, 0, 0)`; `StopMove`'un gövdesi tam olarak budur | `StopMove()` |
| Hata kodu | robotun yanıtı | Move: yalnızca "gönderildi"; StopMove: robotun yanıtı |
| Konum, hız | `rt/odommodestate` (500 Hz; `rt/lf/...` 20 Hz) | `rt/sportmodestate` |
| Kollar | `rt/arm_sdk`, isteğe bağlı | yok |

- **G1'de neden `Move`/`StopMove` değil?** SDK 1.0.2'de ikisi de `SetVelocity`'yi çağırıp dönen hata
  kodunu atıyor. Robot komutu reddetse bile haberimiz olmazdı.
- **Hız ekseni.** G1 belgesine göre hız dünya ekseninde; koda öyle girildi ama robotta doğrulayın. Go2
  için kaynak bulunamadı, o yüzden `hiz_ekseni` vermek zorunlu. Ölçmek için: robotu başlangıç yönünden
  90° çevirip ileri yürütün. `velocity[0]` büyükse "govde", `velocity[1]` büyükse "dunya".
- **Zaman.** Robotun saatiyle bilgisayarınki eşit değil. En hızlı mesaj temel alınır, geç gelen o kadar
  eski sayılır. Her mesajda ortak olan gecikme ölçülemez; `RobotProfili.gecikme` içine ekleyin. Robotun
  damgayı gerçekten doldurup doldurmadığı bilinmiyor; boşsa robot durur. `varis_zamanini_kabul_et=True`
  bunu aşar ama geciken veri taze görünür. Robotun saati değişirse `saati_yeniden_esle()` çağrılmalı.
- **İnsanlar.** SDK insan konumu vermez. `insan_kaynagi` verilmezse insan kuralı robotu hep durdurur.

### Program ölürse

- G1: Unitree belgesine göre `Move` varsayılan 1 s etkilidir, `continous_move=true` ise "uzun süre".
  Uzun olanı kullanmıyoruz; komutu 0,5 s süreyle gönderiyoruz (`komut_suresi`). Robotun 0,5 s'ye gerçekten
  uyduğu **denenmedi**.
- Go2: **Resmi bir kaynak bulunamadı, bilinmiyor.** Bir
  CSDN yazısı "1 s sürer" diyor; bu resmi değil. Robot havadayken programı `kill -9` ile öldürüp ölçün.
  Ölçmeden yerde kullanmayın.
- Kollar: `rt/arm_sdk` yayını kesilince ne olduğu belgede yok, **bilinmiyor**.

### G1 kolları

- `arm_sdk` ağırlığı (29 numara) bütün kolları ve beli birden devralır. Komut verilmeyen eklemler o anki
  açısında tutulur. Kazançlar resmi örnekteki gibi kp 60, kd 1,5. Örnek 50 Hz yayınlıyor, geçit 20 Hz;
  20 Hz'in yettiği denenmedi. Yürürken beli sabit tutmanın dengeye etkisi de bilinmiyor.
- Yalnız kol eklemleri sürülür. Bacak ve bel isteği hata verir. 23 serbestliklide bilek pitch/yaw yoktur.
- `dur()` kolu bırakmaz, son hedefinde tutar. `kol_birak()` 2 s'de robota geri verir; ondan sonra eklem
  sınırı uygulanmaz.
- `LowState`'te zaman damgası yok, yalnızca birimi yazılmamış `tick` var. Eklem ölçümünde varış anı
  kullanılır; tick ilerlemiyorsa yeni sayılmaz. Yani geciken eklem verisi fark edilmez.
- Eklem numaraları: `right_shoulder_pitch_joint` = 22 gibi, 29'unun tamamı `G1_EKLEMLER` içinde.

### Ne sınandı

26 Aralık 2026, `testler/test_baglanti.py`: **31 passed** (Python 3.13 ve 3.11; unitree_sdk2py 1.0.2, cyclonedds 11.1.1,
hepsi PyPI'den). SDK kurulu değilse gerçek SDK isteyen 4 test atlanır, kalan 27 test çalışır.

- Taklit SDK'nın imzaları `inspect` ile gerçeğiyle karşılaştırılıyor; kodun dayandığı SDK satırları da
  denetleniyor.
- Gerçek DDS, iki süreç, yalnız `lo`: SDK'nın kendi sunucu sınıfıyla yazılmış **sahte** robot. Hız
  0,8 → 0,2 m/s sınırlandı, kol komutu doğru CRC ile vardı, robot süreci öldürülünce çağrı 0,5 s'den kısa
  sürede hata verdi ve geçit durdu. Geçit adımı en çok yaklaşık 5 ms sürdü; gerçek robotun yanıt süresi
  bilinmiyor.
- İki konu birden saniyede 390'ar mesajla: işlemci (tek çekirdek) %30, veri yaşı en çok 6 ms.
- Sınanmadı: gerçek robotun yanıtları, izin verdiği hızlar, yürüme kipi koşulları, frenleme, saat damgası,
  yazılım sürümü farkları. Go2-W için bir forum yazısı `sportmodestate`'in hiç yayınlanmadığını söylüyor.

## Kaynaklar

- Unitree Python SDK (imzalar, hata kodları, konu adları): https://pypi.org/project/unitree_sdk2py/ ,
  https://github.com/unitreerobotics/unitree_sdk2_python
- G1 eklem sırası, kazançlar, `rt/arm_sdk`:
  https://raw.githubusercontent.com/unitreerobotics/unitree_sdk2_python/master/example/g1/high_level/g1_arm7_sdk_dds_example.py
- G1 eklem adları ve motor sırası:
  https://raw.githubusercontent.com/unitreerobotics/unitree_mujoco/main/unitree_robots/g1/g1_29dof.xml
- G1 73xx hata kodları:
  https://raw.githubusercontent.com/unitreerobotics/unitree_sdk2/main/include/unitree/robot/g1/loco/g1_loco_error.hpp
- Go2 konum konusu:
  https://raw.githubusercontent.com/unitreerobotics/unitree_sdk2/main/example/go2/go2_sport_client.cpp
- G1 hareket servisi, `Move` süresi: https://support.unitree.com/home/en/G1_developer/sport_services_interface
  Bu sayfa bizde boş açıldı; metin **resmi olmayan bir kopyadan** okundu, resmi sayfadan doğrulayın.
- G1 odometri konuları ve eksenleri (aynı resmi olmayan kopya)
- G1 kol örneği, 2 s'de bırakma (aynı kopya)
- Go2 "1 s" iddiası (resmi değil): https://damodev.csdn.net/69782b327c1d88441d8fdca1.html
- Go2-W forum yazısı: https://forum.mybotshop.de/t/unitree-go2-cannot-echo-sportmodestate/1810
- `cmd_vel_timeout`: https://control.ros.org/jazzy/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html
- SROS2 erişim izinleri ve twist_mux'un docs.ros.org sayfaları bize kapalıydı, okunmadı; oradaki bilgiler
  kurulu paketlerden (sros2 0.13.6, twist_mux 4.5.0) ve denemeden geliyor.
