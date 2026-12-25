"""Nav2 (ROS 2 Jazzy, 1.3.x): yasak bölge maskesi, hız tavanı ve Collision Monitor ayarı.

Dayanak: navigation2 deposunun jazzy dalı okunarak yazıldı, gerçek paketle sınandı (testler/nav2_gercek.py).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from . import alan
from .ortak import (AYNI, INSAN_HIZI_BILINMIYOR, INSAN_YARICAPI, MEKAN, YOK, ZAYIF, CeviriHatasi, RobotProfili,
                    Sonuc, Yerlesim, asagi, en_dusuk_hiz, tamamla, tr)

HALKA = 4      # insan yavaşlatması kaç basamakta taklit edilsin


def harita_sinirlari(yol):
    """Nav2 harita YAML'ından (x0, y0, x1, y1). Dönük haritayı kabul etmez: filtreler dönüşü yok sayar."""
    import yaml
    yol = Path(yol)
    d = yaml.safe_load(yol.read_text(encoding="utf-8"))
    o = d["origin"]
    if len(o) > 2 and abs(float(o[2])) > 1e-9:
        raise CeviriHatasi("harita dönük (origin yaw sıfır değil). Nav2 filtreleri dönüşü yok sayar; "
                           "haritayı düzleştirip yeniden kaydet")
    with open(yol.parent / d["image"], "rb") as f:
        bas = f.read(4096)
    if bas[:8] == b"\x89PNG\r\n\x1a\n":
        en, boy = int.from_bytes(bas[16:20], "big"), int.from_bytes(bas[20:24], "big")
    elif bas[:2] in (b"P5", b"P2"):
        s = [p for sat in bas.split(b"\n") if not sat.startswith(b"#") for p in sat.split(b"#")[0].split()]
        en, boy = int(s[1]), int(s[2])
    else:
        raise CeviriHatasi("harita resmi PGM veya PNG olmalı")
    r = float(d["resolution"])
    return (float(o[0]), float(o[1]), float(o[0]) + en * r, float(o[1]) + boy * r)


def insan_halkalari(k, p: RobotProfili, v: float):
    """(durma yarıçapı, [(yarıçap, hız)]) - robot merkezinden insan merkezine, metre.

    SPEC'teki doğrusal yavaşlama basamaklara bölünür; her basamak kendi İÇ kenarındaki hızı alır.
    Yarıçaplara tepki ve fren süresince alınacak yol eklenir (insan 1,6 m/s yürüyor sayılır).
    """
    dur, yav = k.veri["dur"], k.veri["yavasla"]
    sure = p.gecikme + p.dongu
    yol = v * sure + v * v / (2 * p.fren) + (INSAN_HIZI_BILINMIYOR + 0.2) * (sure + v / p.fren)
    sabit = p.yaricap + INSAN_YARICAPI + p.pay + yol
    adim = (yav - dur) / HALKA
    halka = [(sabit + dur + (i + 1) * adim, asagi(v * i / HALKA, 3)) for i in range(1, HALKA)]
    return sabit + dur + adim, [h for h in halka if h[1] > 0]


def cevir(ks, yerlesim=Yerlesim(), profil=RobotProfili(), cozunurluk=0.05, costmap_cozunurluk=0.05,
          harita=None, yanal=False, insan_konusu="/insan_noktalari", taban="base_link", odom="odom"):
    """harita: (x0, y0, x1, y1) Nav2 haritasının sınırları; harita_sinirlari() ile okunabilir."""
    if yerlesim.olcek != 1.0 or yerlesim.y_asagi:
        raise CeviriHatasi("Nav2 metre kullanır ve y yukarıdır")
    if not (0.005 <= cozunurluk <= 1.0 and 0.005 <= costmap_cozunurluk <= 1.0):
        raise CeviriHatasi("çözünürlük 0,005 ile 1 m arasında olmalı")
    s = Sonuc("Nav2 (ROS 2 Jazzy)")
    il = yerlesim.ileri
    mekan = [il(p) for p in ((0, 0), (ks.genislik, 0), (ks.genislik, ks.derinlik), (0, ks.derinlik))]
    yasak = [(k, [il(p) for p in k.veri["cokgen"]]) for k in ks.etkinler("yasak_alan")]
    izinli = [(k, [il(p) for p in k.veri["cokgen"]]) for k in ks.etkinler("izinli_alan")]

    # Costmap hücresinin merkezi en çok yarım köşegen, maske hücresi bir yarım köşegen daha sapar.
    sapma = (cozunurluk + costmap_cozunurluk) / math.sqrt(2)
    pay = profil.yaricap + profil.pay + sapma
    halka = max(1.0, 3 * costmap_cozunurluk)
    x0, y0 = min(p[0] for p in mekan) - halka, min(p[1] for p in mekan) - halka
    x1, y1 = max(p[0] for p in mekan) + halka, max(p[1] for p in mekan) + halka
    if harita:
        x0, y0, x1, y1 = min(x0, harita[0]), min(y0, harita[1]), max(x1, harita[2]), max(y1, harita[3])
    x0, y0 = round(x0, 4), round(y0, 4)
    nx, ny = math.ceil((x1 - x0) / cozunurluk), math.ceil((y1 - y0) / cozunurluk)
    X, Y = alan.izgara(x0, y0, nx, ny, cozunurluk)
    serbest = alan.izinli_maske(X, Y, [mekan], pay)
    if izinli:
        serbest &= alan.izinli_maske(X, Y, [c for _, c in izinli], pay)
    serbest &= ~alan.yasak_maske(X, Y, [c for _, c in yasak], pay)
    if not serbest.any():
        raise CeviriHatasi(f"bu kurallarla robota gidecek yer kalmıyor (her kenara {tr(pay)} m pay ekleniyor)")

    # raw kip: piksel değeri = doluluk. Yalnız 100 geçilmezdir. Resmin ilk satırı en büyük y.
    pgm = b"P5\n%d %d\n255\n" % (nx, ny) + np.where(serbest, 0, 100).astype(np.uint8)[::-1].tobytes()
    s.dosyalar["yasak_maske.pgm"] = pgm
    s.dosyalar["yasak_maske.yaml"] = (
        "image: yasak_maske.pgm\nmode: raw\n"
        f"resolution: {cozunurluk}\norigin: [{x0}, {y0}, 0.0]\n"
        "negate: 0\noccupied_thresh: 1.0\nfree_thresh: 0.0\n").encode()

    plan = (f"Robot yolunu bu alana girmeden çizer (kenara {tr(pay)} m pay eklendi). Ama kumandayla veya doğrudan "
            "hız komutuyla sürülürse durdurmaz.")
    for k, _ in yasak + izinli:
        s.ekle(k, ZAYIF, plan)
    s.ekle(None, ZAYIF, plan)

    v = en_dusuk_hiz(ks)
    hiz = profil.azami_hiz if v is None else min(v, profil.azami_hiz)
    eksen = asagi(hiz / math.sqrt(2) if yanal else hiz, 3)
    if v is not None and eksen <= 0:
        for k in ks.etkinler("hiz_siniri"):
            s.ekle(k, YOK, "Sıfır hız, hız ayarıyla güvenle anlatılamaz. Robotu durdur veya bizim geçidi kullan.")
        eksen = asagi(profil.azami_hiz / (math.sqrt(2) if yanal else 1), 3)
        hiz = profil.azami_hiz
        v = None
    elif v is not None:
        for k in ks.etkinler("hiz_siniri"):
            s.ekle(k, AYNI, f"Hız düzleyicide tavan {tr(eksen, 3)} m/s"
                   + (" (her eksende; çapraz gidişte de sınır aşılmasın diye)." if yanal else ".")
                   + " Yalnız bu zincirden geçen komutlar için geçerli.")

    ayar = _KEEPOUT
    insan = ks.etkinler("insan_mesafesi")
    if v is not None or insan:            # insan yarıçapı bu tavana göre hesaplandı, tavan da yazılmalı
        ayar += (f"velocity_smoother:\n  ros__parameters:\n    feedback: \"OPEN_LOOP\"\n"
                 f"    max_velocity: [{eksen}, {eksen if yanal else 0.0}, {float(profil.azami_donus)}]\n"
                 f"    min_velocity: [{-eksen}, {-eksen if yanal else 0.0}, {-float(profil.azami_donus)}]\n"
                 f"    max_accel: [{float(profil.fren)}, {float(profil.fren) if yanal else 0.0}, {float(profil.donus_freni)}]\n"
                 f"    max_decel: [{-float(profil.fren)}, {-float(profil.fren) if yanal else 0.0}, {-float(profil.donus_freni)}]\n")
    if insan:
        ayar += _collision(insan, profil, hiz, insan_konusu, taban, odom, s)
    s.dosyalar["nav2_ek_ayar.yaml"] = ayar.encode()

    s.kosullar += [
        "nav2_ek_ayar.yaml mevcut ayar dosyanın yerine geçmez, onunla birleştirilir. Zincirde komut sırası: "
        "denetleyici, velocity_smoother, collision_monitor, robot.",
        "Robotunun mevcut hız tavanı buradakinden düşükse kendi değerini koru, yoksa bu dosya robotu hızlandırır.",
        "Maske yüklenmezse Nav2 yalnız uyarı yazar ve yasak alansız sürmeye devam eder. Açılışta maskenin "
        "geldiğini kontrol et.",
        "Maskenin dışında kalan yer Nav2 için serbesttir."
        + ("" if harita else " Harita sınırı verilmedi: maske mekanın 1 m dışına kadar uzanıyor, robot bunun "
           "dışından başlarsa sınırlanmaz. --harita ver."),
        f"Robot yarıçapı {tr(profil.yaricap)} m ve konum hatası {tr(profil.pay)} m varsayıldı. Kendi robotunda ölç.",
    ]
    return tamamla(s, ks)


def _collision(insan, p, hiz, konu, taban, odom, s):
    sekil = []
    for n, k in enumerate(insan):
        r, halkalar = insan_halkalari(k, p, hiz)
        sekil.append((f"InsanDur{n}", f"type: circle\n      radius: {math.ceil(r * 1000) / 1000}\n      action_type: stop"))
        for i, (rh, vh) in enumerate(halkalar):
            sekil.append((f"InsanYavas{n}_{i}", f"type: circle\n      radius: {math.ceil(rh * 1000) / 1000}\n      action_type: limit\n"
                          f"      linear_limit: {vh}\n      angular_limit: {float(p.azami_donus)}"))
        s.ekle(k, ZAYIF, f"Yalnız ayrı bir kamera/algılama insanların yerini {konu} konusuna yazarsa çalışır. Yavaşlama "
               f"düz değil {HALKA} basamaklı; robot merkezi insana {tr(r)} m kala durur (fren yolu dahil), uzaklaşırken bile. "
               f"Hesap robotun en çok {tr(hiz)} m/s gittiğini ve {tr(p.fren)} m/s² ile yavaşlayabildiğini varsayar.")
    s.kosullar.append(f"{konu}: insan başına bir nokta (yerden 0,1-1,9 m), insan yokken de saniyede en az 5 kez BOŞ bulut. "
                      "Bulut kesilirse robot durur, bu bilerek böyle.")
    s.kosullar.append("Collision Monitor'da zaten şekillerin varsa listeleri birleştir; bizimki yazarsa seninkiler silinir.")
    yaz = ("collision_monitor:\n  ros__parameters:\n"
           f"    base_frame_id: \"{taban}\"\n    odom_frame_id: \"{odom}\"\n"
           "    cmd_vel_in_topic: \"cmd_vel_smoothed\"\n    cmd_vel_out_topic: \"cmd_vel\"\n"
           "    state_topic: \"collision_monitor_state\"\n    transform_tolerance: 0.2\n    source_timeout: 0.5\n"
           "    base_shift_correction: true\n    stop_pub_timeout: 2.0\n"
           f"    polygons: [{', '.join(chr(34) + a + chr(34) for a, _ in sekil)}]\n")
    for ad, govde in sekil:
        yaz += f"    {ad}:\n      {govde}\n      min_points: 1\n      visualize: false\n      enabled: true\n      sources_names: [\"insan\"]\n"
    return yaz + ("    observation_sources: [\"insan\"]\n    insan:\n      type: pointcloud\n"
                  f"      topic: \"{konu}\"\n      min_height: 0.0\n      max_height: 2.0\n      enabled: true\n")


_KEEPOUT = """# Robot Sınırı çevirisi. Prototip, sertifikalı güvenlik ürünü değildir.
yasak_maske_sunucusu:
  ros__parameters:
    yaml_filename: "yasak_maske.yaml"     # tam yolu yaz
    topic_name: "/yasak_maske"
    frame_id: "map"
yasak_bilgi_sunucusu:
  ros__parameters:
    type: 0
    filter_info_topic: "/yasak_bilgi"
    mask_topic: "/yasak_maske"
    base: 0.0
    multiplier: 1.0
global_costmap:
  global_costmap:
    ros__parameters: &yasak
      filters: ["yasak_filtre"]           # başka filtren varsa listeye ekle
      yasak_filtre:
        plugin: "nav2_costmap_2d::KeepoutFilter"
        enabled: true
        filter_info_topic: "/yasak_bilgi"
local_costmap:
  local_costmap:
    ros__parameters:
      filters: ["yasak_filtre"]
      yasak_filtre:
        plugin: "nav2_costmap_2d::KeepoutFilter"
        enabled: true
        filter_info_topic: "/yasak_bilgi"
""".replace(" &yasak", "")
