"""Hakem, çeviricinin kendi hesabını kullanmaz: çıktı dosyası baştan okunur ve SPEC kuralıyla karşılaştırılır."""
import json
import math
import random

import jsonschema
import pytest
import yaml
from yardim import VERI, dogru_mu, dosya, g, hiz, izinli, kutu, rastgele_kurallar, yasak

from robot_cevirici import markalar, nav2, rmf, spot, temi, valetudo, vda5050
from robot_cevirici.__main__ import main
from robot_cevirici.ortak import (AYNI, KAPALI, YOK, ZAYIF, CeviriHatasi, KuralHatasi, RobotProfili, Sonuc, Yerlesim,
                                  kurallari_coz, tamamla)

BOS = {"virtualWalls": [], "restrictedZones": []}
VY = Yerlesim(500, 1500, 0, 100, True)
HEPSI = [yasak(*kutu(0, 0, 3, 2)), izinli(*kutu(0, 0, 10, 8)), hiz(0.5),
         {"tur": "insan_mesafesi", "yavasla": 2.0, "dur": 1.0}, {"tur": "saat", "baslangic": "22:00", "bitis": "08:00"},
         {"tur": "eklem_siniri", "eklem": "e", "en_az": -45, "en_cok": 90}]
GRAF = {"building_name": "b", "levels": {"L1": {
    "vertices": [[1, 1, {}], [5, 1, {}], [9, 1, {}], [1, 7, {}], [9, 7, {}], [5, 5, {}]],
    "lanes": [[0, 1, {}], [1, 0, {}], [1, 2, {"speed_limit": 0.3}], [2, 1, {}], [0, 3, {}], [3, 4, {}], [4, 2, {"speed_limit": 0}],
              [3, 5, {}]]}}}


def durum(s):
    return {x.id: x.durum for x in s.satirlar}


def hepsini_cevir(ks):
    yield nav2.cevir(ks)
    yield vda5050.cevir(ks)
    yield rmf.cevir(ks, GRAF)
    yield valetudo.cevir(ks, VY, BOS)
    yield temi.cevir(ks)
    yield spot.cevir(ks)
    for m in markalar.LISTE["markalar"]:
        yield markalar.cevir(ks, m)


# ---- kayıp listesi ----
def test_her_hedef_her_kurali_sayar():
    ks = dosya(*HEPSI, {**HEPSI[0], "etkin": False})
    for s in hepsini_cevir(ks):
        assert len(s.satirlar) == 8
        d = durum(s)
        assert d["k6"] == KAPALI and d["k5"] == YOK and d["k4"] == YOK
        assert not s.eksiksiz and "KAYBOLDU" in s.metin()
        assert all(x.neden for x in s.satirlar)


def test_unutulan_kural_kayboldu_yazilir():
    s = tamamla(Sonuc("x"), dosya(*HEPSI))
    assert set(durum(s).values()) == {YOK} and len(s.satirlar) == 7


def test_cikis_kodu_ve_dosyalar(tmp_path, capsys):
    (tmp_path / "k.json").write_text(json.dumps({"surum": "0.1", "mekan": {"ad": "m", "genislik": 10, "derinlik": 8}, "kurallar": []}))
    k = str(tmp_path / "k.json")
    assert main(["--kurallar", k, "--hedef", "nav2", "--yerlesim", "0", "0", "0", "--cikis", str(tmp_path / "c")]) == 3
    assert (tmp_path / "c/KAYIPLAR.txt").read_text(encoding="utf-8").startswith("Hedef: Nav2")
    assert main(["--kurallar", k, "--hedef", "nav2"]) == 2              # yerleşim söylenmedi
    assert "ÇEVİRİ YAPILMADI" in capsys.readouterr().err
    assert main(["--kurallar", k, "--hedef", "yok_oyle"]) == 2
    (tmp_path / "k.json").write_text("{}")
    assert main(["--kurallar", k, "--hedef", "nav2", "--yerlesim", "0", "0", "0"]) == 2


# ---- yerleşim ----
def test_iki_noktadan_yerlesim():
    for asagi, olcek in ((False, 1.0), (True, 100.0)):
        y = Yerlesim(7, -3, 33.0, olcek, asagi)
        z = Yerlesim.iki_noktadan((0, 0), y.ileri((0, 0)), (4, 3), y.ileri((4, 3)), olcek, asagi)
        for p in ((0, 0), (10, 8), (2.5, -1)):
            assert z.ileri(p) == pytest.approx(y.ileri(p)) and z.geri(y.ileri(p)) == pytest.approx(p)
    with pytest.raises(CeviriHatasi):
        Yerlesim.iki_noktadan((0, 0), (0, 0), (4, 3), (4, 4))          # santim/metre ya da ölçü hatası
    with pytest.raises(CeviriHatasi):
        Yerlesim.iki_noktadan((0, 0), (0, 0), (400, 300), (4, 3))


# ---- Nav2 ----
def nav2_oku(s):
    d = yaml.safe_load(s.dosyalar["yasak_maske.yaml"])
    b = s.dosyalar["yasak_maske.pgm"]
    _, boyut, _, veri = b.split(b"\n", 3)
    w, h = map(int, boyut.split())
    assert len(veri) == w * h and set(veri) <= {0, 100} and d["origin"][2] == 0 and d["mode"] == "raw"

    def doluluk(x, y):          # costmap_filter.cpp worldToMask + map_io.cpp dikey çevirme
        i, j = int((x - d["origin"][0]) / d["resolution"]), int((y - d["origin"][1]) / d["resolution"])
        return veri[(h - 1 - j) * w + i] if x >= d["origin"][0] and y >= d["origin"][1] and i < w and j < h else 0
    return doluluk, d, w, h


@pytest.mark.parametrize("tohum", range(40))
def test_nav2_serbest_dedigi_yer_kurala_uyar(tohum):
    r = random.Random(tohum)
    ks = rastgele_kurallar(r)
    y = Yerlesim(r.uniform(-20, 20), r.uniform(-20, 20), r.uniform(0, 360))
    p, cr = RobotProfili(yaricap=0.2, pay=0.05), r.choice([0.03, 0.05, 0.1])
    try:
        s = nav2.cevir(ks, y, p, cozunurluk=r.choice([0.05, 0.1]), costmap_cozunurluk=cr)
    except CeviriHatasi as h:
        assert "yer kalmıyor" in str(h)
        return
    dolu, d, w, h = nav2_oku(s)
    kay = (r.uniform(0, cr), r.uniform(0, cr))          # costmap ızgarası maskeyle hizalı değil
    acik = bos_kapali = 0
    for _ in range(1500):
        q = (r.uniform(-.6, 10.6), r.uniform(-.6, 8.6))          # çerçeve 1 m
        m = y.ileri(q)
        hucre = tuple((math.floor((m[i] - kay[i]) / cr) + .5) * cr + kay[i] for i in (0, 1))
        if dolu(*hucre) == 0:
            acik += 1
            assert dogru_mu(ks, q, p.yaricap + p.pay), (q, m)
        elif dogru_mu(ks, q, p.yaricap + p.pay + 2 * (d["resolution"] + cr)):
            bos_kapali += 1
    assert bos_kapali == 0           # gereğinden çok da kapatmıyor


def test_nav2_hucreden_kucuk_alan_kaybolmaz():
    s = nav2.cevir(dosya(yasak(*kutu(5, 4, 5.01, 4.01))), cozunurluk=0.2, costmap_cozunurluk=0.2)
    dolu, *_ = nav2_oku(s)
    assert dolu(5.005, 4.005) == 100 and dolu(2, 2) == 0


def test_nav2_ayar():
    ks = dosya(hiz(0.5), hiz(0.3333), HEPSI[3])
    a = yaml.safe_load(nav2.cevir(ks, yanal=True).dosyalar["nav2_ek_ayar.yaml"])
    vx, vy, _ = a["velocity_smoother"]["ros__parameters"]["max_velocity"]
    assert math.hypot(vx, vy) <= 0.3333 and vx > 0.23
    c = a["collision_monitor"]["ros__parameters"]
    assert all(c[p]["sources_names"] == ["insan"] for p in c["polygons"])
    # her uzaklıkta izin verilen hız, SPEC'in doğrusal yavaşlamasını geçmesin
    for i in range(1, 600):
        aralik = i / 100
        merkez = aralik + 0.40 + 0.25
        izin = 0.3333
        for p in c["polygons"]:
            if merkez < c[p]["radius"]:
                izin = min(izin, 0.0 if c[p]["action_type"] == "stop" else c[p]["linear_limit"])
        yol = 0.1 + 0.3333 * 0.2 + 0.3333 ** 2 / 1.6 + 1.8 * (0.2 + 0.3333 / 0.8)     # konum payı + fren + yürüyen insan
        assert izin <= max(0.0, min(1.0, aralik - yol - 1.0)) * 0.3333 + 1e-9
    # Göreli konu adı costmap'in ad alanına düşer ve maske HİÇ uygulanmaz (gerçek Nav2'de yakalandı)
    assert a["yasak_bilgi_sunucusu"]["ros__parameters"]["mask_topic"] == a["yasak_maske_sunucusu"]["ros__parameters"]["topic_name"] == "/yasak_maske"
    for m in ("global_costmap", "local_costmap"):
        assert a[m][m]["ros__parameters"]["yasak_filtre"]["filter_info_topic"] == a["yasak_bilgi_sunucusu"]["ros__parameters"]["filter_info_topic"] == "/yasak_bilgi"
    assert durum(nav2.cevir(dosya(hiz(0.0))))["k0"] == YOK


def test_nav2_harita(tmp_path):
    (tmp_path / "h.pgm").write_bytes(b"P5\n# aciklama\n600 400\n255\n" + bytes(600 * 400))
    (tmp_path / "h.yaml").write_text("image: h.pgm\nresolution: 0.05\norigin: [-10, -5, 0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.2\n")
    h = nav2.harita_sinirlari(tmp_path / "h.yaml")
    assert h == pytest.approx((-10, -5, 20, 15))
    dolu, *_ = nav2_oku(nav2.cevir(dosya(), harita=h))
    assert dolu(-9.9, -4.9) == 100 and dolu(19.9, 14.9) == 100 and dolu(5, 4) == 0
    (tmp_path / "h.yaml").write_text("image: h.pgm\nresolution: 0.05\norigin: [-10, -5, 0.1]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.2\n")
    with pytest.raises(CeviriHatasi, match="dönük"):
        nav2.harita_sinirlari(tmp_path / "h.yaml")
    with pytest.raises(CeviriHatasi):
        nav2.cevir(dosya(G=1000, D=1000), cozunurluk=0.02)


# ---- VDA 5050 ----
SEMA = {a: json.loads((VERI / f"{a}.schema").read_text(encoding="utf-8")) for a in ("zoneSet", "instantActions")}


@pytest.mark.parametrize("tohum", range(40))
def test_vda_govde_sinamasi(tohum):
    r = random.Random(100 + tohum)
    ks = rastgele_kurallar(r)
    y = Yerlesim(r.uniform(-20, 20), r.uniform(-20, 20), r.uniform(0, 360))
    s = vda5050.cevir(ks, y, zaman=None)
    d = json.loads(s.dosyalar["zoneSet.json"])
    jsonschema.validate(d, SEMA["zoneSet"], format_checker=jsonschema.FormatChecker())
    jsonschema.validate(json.loads(s.dosyalar["enableZoneSet.json"]), SEMA["instantActions"])
    bolge = [[(v["x"], v["y"]) for v in z["vertices"]] for z in d["zoneSet"]["zones"]]
    for c in bolge:
        assert g.basit_mi(c) and sum(a[0] * b[1] - b[0] * a[1] for a, b in g.kenarlar(c)) > 0
    yari = 0.25
    for _ in range(300):
        q = (r.uniform(-.7, 10.7), r.uniform(-.7, 8.7))
        m = y.ileri(q)
        serbest = all(not g.icinde(m, c) and min(g.nokta_dogru_uzakligi(m, a, b) for a, b in g.kenarlar(c)) >= yari for c in bolge)
        if serbest:
            assert dogru_mu(ks, q, yari - 2e-4, birlesim=True), q
        else:
            assert not dogru_mu(ks, q, yari + 2e-4), q


def test_vda_kimlik_ve_destek():
    a, b = (json.loads(vda5050.cevir(dosya(hiz(v))).dosyalar["zoneSet.json"])["zoneSet"]["zoneSetId"] for v in (.5, .6))
    assert a != b
    s = vda5050.cevir(dosya(*HEPSI), factsheet={"typeSpecification": {"supportedZones": ["SPEED_LIMIT"]}})
    assert durum(s)["k0"] == YOK and durum(s)["k2"] == ZAYIF and durum(s)["_mekan"] == YOK
    s = vda5050.cevir(dosya(*HEPSI), factsheet={"typeSpecification": {}})
    assert not s.dosyalar and set(durum(s).values()) == {YOK}
    f = {"typeSpecification": {"supportedZones": ["BLOCKED", "SPEED_LIMIT"]}, "protocolLimits": {"maximumArrayLengths": {"zoneSet.zones": 2}}}
    with pytest.raises(CeviriHatasi, match="en çok 2"):
        vda5050.cevir(dosya(*HEPSI), factsheet=f)
    f["protocolLimits"]["maximumArrayLengths"]["zoneSet.zones"] = 0
    d = durum(vda5050.cevir(dosya(*HEPSI), factsheet=f, harita=(-5, -5, 20, 20)))
    assert [d[k] for k in ("k0", "k1", "k2", "_mekan")] == [AYNI] * 4
    assert durum(vda5050.cevir(dosya(*HEPSI)))["k0"] == ZAYIF          # destek bilinmiyorsa "taşındı" demeyiz


# ---- RMF ----
def test_rmf_cizgiler():
    ks = dosya(yasak(*kutu(2, 0, 4, 2)), hiz(0.5))
    s = rmf.cevir(ks, GRAF)
    y = yaml.safe_load(s.dosyalar["yol_sinirli.yaml"])["levels"]["L1"]["lanes"]
    assert [x[:2] for x in y] == [[1, 2], [2, 1], [0, 3], [3, 4], [4, 2], [3, 5]]     # iki yön de kapandı
    assert [x[2]["speed_limit"] for x in y] == [.3, .5, .5, .5, .5, .5]               # 0 = sınırsız, .3 korunur
    assert json.loads(s.dosyalar["lane_request.json"])["close_lanes"] == [0, 1]
    assert GRAF["levels"]["L1"]["lanes"][0][2] == {}                                  # girdi değişmedi


def test_rmf_izinli_icbukey_ve_pay():
    u = [(0, 0), (10, 0), (10, 8), (7, 8), (7, 2.5), (3, 2.5), (3, 8), (0, 8)]
    s = rmf.cevir(dosya(izinli(*u)), GRAF)
    k = json.loads(s.dosyalar["lane_request.json"])["close_lanes"]
    assert k == [5, 7]                                     # 3-4'ün iki ucu da içeride ama ortası dışarıda
    k = json.loads(rmf.cevir(dosya(yasak(*kutu(4, 1.45, 6, 3))), GRAF).dosyalar["lane_request.json"])["close_lanes"]
    assert k == [0, 1, 2, 3]                               # çizgi değmiyor ama gövde sığmıyor


@pytest.mark.parametrize("tohum", range(40))
def test_rmf_acik_cizgi_kurala_uyar(tohum):
    r = random.Random(200 + tohum)
    ks = rastgele_kurallar(r)
    y = Yerlesim(r.uniform(-9, 9), r.uniform(-9, 9), r.uniform(0, 360))
    n = [(r.uniform(-.5, 10.5), r.uniform(-.5, 8.5)) for _ in range(14)]
    cizgi = [[a, b, {}] for a in range(14) for b in range(14) if a != b]
    gr = {"levels": {"L": {"vertices": [[*y.ileri(p), {}] for p in n], "lanes": cizgi}}}
    p = RobotProfili(yaricap=.2, pay=.05)
    try:
        kapali = set(json.loads(rmf.cevir(ks, gr, y, p).dosyalar["lane_request.json"])["close_lanes"])
    except CeviriHatasi:
        kapali = set(range(len(cizgi)))
    for i, (a, b, _) in enumerate(cizgi):
        if i not in kapali:
            for t in range(21):
                q = tuple(n[a][j] + (n[b][j] - n[a][j]) * t / 20 for j in (0, 1))
                assert dogru_mu(ks, q, .2499)


def test_rmf_red():
    with pytest.raises(CeviriHatasi, match="bütün yollar"):
        rmf.cevir(dosya(), GRAF, Yerlesim(500, 500))
    iki = {"levels": {"L1": GRAF["levels"]["L1"], "L2": GRAF["levels"]["L1"]}}
    with pytest.raises(CeviriHatasi, match="birden çok kat"):
        rmf.cevir(dosya(), iki)
    s = rmf.cevir(dosya(yasak(*kutu(2, 0, 4, 2))), iki, kat="L2")
    assert json.loads(s.dosyalar["lane_request.json"])["close_lanes"] == [8, 9]       # önceki katın çizgileri sayılır
    with pytest.raises(CeviriHatasi):
        rmf.cevir(dosya(), {})


# ---- dikdörtgen kabul edenler ----
def dik(z):
    p = z["points"]
    assert p["pA"]["y"] == p["pB"]["y"] and p["pB"]["x"] == p["pC"]["x"] and p["pA"]["x"] < p["pC"]["x"] and p["pA"]["y"] < p["pC"]["y"]
    assert all(isinstance(v, int) and v >= 0 and v % 5 == 0 for q in p.values() for v in q.values())
    return p["pA"]["x"], p["pA"]["y"], p["pC"]["x"], p["pC"]["y"]


@pytest.mark.parametrize("tohum", range(40))
def test_valetudo_yasak_yer_acikta_kalmaz(tohum):
    r = random.Random(300 + tohum)
    ks = rastgele_kurallar(r)
    y = Yerlesim(1500 + r.uniform(0, 9), 2000 + r.uniform(0, 9), r.choice([0, 90, 180, 270, r.uniform(0, 360)]), 100, True)
    try:
        s = valetudo.cevir(ks, y, BOS)
    except CeviriHatasi as h:
        assert "yetmiyor" in str(h) or "yer kalmıyor" in str(h)
        return
    z = json.loads(s.dosyalar["valetudo_put.json"])["restrictedZones"]
    ku = [dik(x) for x in z]
    assert 1 <= len(ku) <= 10
    for _ in range(1500):
        q = (r.uniform(-.3, 10.3), r.uniform(-.3, 8.3))
        m = y.ileri(q)
        if not any(a <= m[0] <= c and b <= m[1] <= d for a, b, c, d in ku):
            assert dogru_mu(ks, q, 0), q


def test_valetudo_tam_oturan_kutu_tasmaz_ve_y_ters():
    s = valetudo.cevir(dosya(yasak(*kutu(4, 1, 5, 2))), VY, BOS)
    ku = [dik(z) for z in json.loads(s.dosyalar["valetudo_put.json"])["restrictedZones"]]
    assert (900, 1300, 1000, 1400) in ku and len(ku) == 5         # 4 çerçeve + 1; y aşağı: 1500-200..1500-100


def test_valetudo_mevcut_liste_korunur_ve_redler():
    e = {"type": "mop", "points": {k: {"x": 1, "y": 1} for k in ("pA", "pB", "pC", "pD")}}
    m = {"virtualWalls": [{"points": {"pA": {"x": 1, "y": 2}, "pB": {"x": 3, "y": 4}}}], "restrictedZones": [e]}
    d = json.loads(valetudo.cevir(dosya(), VY, m).dosyalar["valetudo_put.json"])
    assert d["virtualWalls"] == m["virtualWalls"] and d["restrictedZones"][0] == e
    with pytest.raises(CeviriHatasi, match="mevcut liste"):
        valetudo.cevir(dosya(), VY)
    with pytest.raises(CeviriHatasi, match="hakkı dolu"):
        valetudo.cevir(dosya(), VY, {"virtualWalls": [], "restrictedZones": [e] * 10})
    with pytest.raises(CeviriHatasi, match="şarj"):
        valetudo.cevir(dosya(yasak(*kutu(4, 1, 5, 2))), VY, BOS, sarj=(950, 1350))
    with pytest.raises(CeviriHatasi, match="dışına"):
        valetudo.cevir(dosya(), Yerlesim(0, 0, 0, 100, True), BOS)
    with pytest.raises(CeviriHatasi, match="santimetre"):
        valetudo.cevir(dosya(), Yerlesim(), BOS)


def test_temi():
    d = json.loads(temi.cevir(dosya(yasak(*kutu(0, 0, 3, 2)), hiz(0.65))).dosyalar["temi_ayar.json"])
    p = d["upsertMapLayer"][0]["layerPoses"]
    assert p[0] == p[-1] and len(p) == 5 and d["goToSpeed"] == "SLOW"
    s = temi.cevir(dosya(hiz(0.2), izinli(*kutu(0, 0, 5, 5)), izinli(*kutu(4, 0, 9, 5))))
    assert durum(s) == {"k0": YOK, "k1": YOK, "k2": YOK, "_mekan": ZAYIF}


def test_spot_resmi_mesaj():
    pb = pytest.importorskip("bosdyn.api.world_object_pb2")
    from bosdyn.api.spot import robot_command_pb2
    from google.protobuf import json_format
    y = Yerlesim(3, 4, 30)
    ks = dosya(yasak(*kutu(4, 1, 5, 2)), izinli((0, 0), (10, 0), (10, 8)), hiz(1.0))
    s = spot.cevir(ks, y)
    ku = [json_format.ParseDict(o, pb.WorldObject()).nogo_region_properties.box for o in json.loads(s.dosyalar["spot_yasak_kutular.json"])]
    assert 1 < len(ku) <= 30 and ku[0].frame_name == "vision"
    r = random.Random(5)
    for _ in range(3000):
        q = (r.uniform(-.9, 10.9), r.uniform(-.9, 8.9))
        m = y.ileri(q)
        ic = False
        for b in ku:
            t = b.frame_name_tform_box
            a = 2 * math.atan2(t.rotation.z, t.rotation.w)
            dx, dy = m[0] - t.position.x, m[1] - t.position.y
            ic |= (abs(dx * math.cos(a) + dy * math.sin(a)) <= b.box.size.x / 2 + 1e-6 and
                   abs(-dx * math.sin(a) + dy * math.cos(a)) <= b.box.size.y / 2 + 1e-6)
        assert ic or dogru_mu(ks, q, 0)
    h = json_format.ParseDict(json.loads(s.dosyalar["spot_hiz.json"]), robot_command_pb2.MobilityParams()).vel_limit.max_vel.linear
    assert math.hypot(h.x, h.y) <= 1.0


def test_bozuk_kural_dosyasi_hic_cevrilmez():
    with pytest.raises(KuralHatasi):
        kurallari_coz('{"surum":"0.1","mekan":{"ad":"a","genislik":5,"derinlik":5},"kurallar":[{"id":"a","tur":"yeni_tur","ad":"x","etkin":true}]}')


# ---- incelemede bulunan açıklar ----
F = {"typeSpecification": {"supportedZones": ["BLOCKED", "SPEED_LIMIT"]}}


def test_vda_harita_kenari_abartilmaz():
    ks = dosya(izinli(*kutu(0, 0, 10, 8)), hiz(.5))
    d = durum(vda5050.cevir(ks, harita=(0, 0, 10, 8), factsheet=F))
    assert d == {"k0": ZAYIF, "k1": AYNI, "_mekan": ZAYIF}
    assert set(durum(vda5050.cevir(ks, factsheet=F)).values()) == {ZAYIF}
    with pytest.raises(CeviriHatasi, match="dışında"):
        vda5050.cevir(ks, harita=(50, 50, 60, 60), factsheet=F)


@pytest.mark.parametrize("tohum", range(30))
def test_vda_harita_disina_tasmaz(tohum):
    r = random.Random(500 + tohum)
    ks = rastgele_kurallar(r)
    y = Yerlesim(r.uniform(-3, 3), r.uniform(-3, 3), r.uniform(0, 360))
    k = [y.ileri(p) for p in kutu(0, 0, 10, 8)]
    h = (min(p[0] for p in k) + r.uniform(-3, 3), min(p[1] for p in k) + r.uniform(-3, 3),
         max(p[0] for p in k) + r.uniform(-3, 3), max(p[1] for p in k) + r.uniform(-3, 3))
    s = vda5050.cevir(ks, y, harita=h, factsheet=F)
    bolge = [[(v["x"], v["y"]) for v in z["vertices"]] for z in json.loads(s.dosyalar["zoneSet.json"])["zoneSet"]["zones"]]
    for c in bolge:
        assert g.basit_mi(c) and all(h[0] - 1e-5 <= a <= h[2] + 1e-5 and h[1] - 1e-5 <= b <= h[3] + 1e-5 for a, b in c)
    for _ in range(400):
        m = (r.uniform(h[0] + .2, h[2] - .2), r.uniform(h[1] + .2, h[3] - .2))
        serbest = all(not g.icinde(m, c) and min(g.nokta_dogru_uzakligi(m, a, b) for a, b in g.kenarlar(c)) >= .2 for c in bolge)
        if serbest:
            assert dogru_mu(ks, y.geri(m), .1999, birlesim=True), m
        else:
            assert not dogru_mu(ks, y.geri(m), .2002, birlesim=True), m


def test_vda_kendine_degen_koseler():
    ks = dosya(yasak((0, 1), (5, 1), (5, 1.1), (2.5, 1.00004), (0, 1.1)))
    for z in json.loads(vda5050.cevir(ks).dosyalar["zoneSet.json"])["zoneSet"]["zones"]:
        assert g.basit_mi([(v["x"], v["y"]) for v in z["vertices"]])


def test_ad_rapora_satir_ekleyemez(tmp_path):
    ks = dosya({**yasak(*kutu(0, 0, 1, 1)), "ad": "x\n[TAŞINDI] Sahte\ud800"})
    for s in hepsini_cevir(ks):
        s.metin().encode("utf-8")
        assert not any(x.startswith("[TAŞINDI] Sahte") for x in s.metin().splitlines())


def test_hizi_yukseltmez_ve_kat():
    gr = {"levels": {"L1": {"vertices": [[1, 1, None], [5, 1, {}]], "lanes": [[0, 1, {"speed_limit": -1}], [1, 0]]},
                     "L2": GRAF["levels"]["L1"]}}
    s = rmf.cevir(dosya(hiz(.5)), gr, kat="L1")
    assert [x["speed_limit"] for x in json.loads(s.dosyalar["speed_limit_request.json"])["speed_limits"]] == [.5, .5]
    assert "Öteki katlarda hiçbir sınır yok" in s.metin()
    assert "hızlandırır" in temi.cevir(dosya(hiz(2.0))).metin() and "hızlandırır" in nav2.cevir(dosya(hiz(2.0))).metin()


def test_spot_mekan_disindaki_yasak():
    n = json.loads(spot.cevir(dosya(yasak(*kutu(12, 2, 14, 4)))).dosyalar["spot_yasak_kutular.json"])
    assert any(abs(x["nogoRegionProperties"]["box"]["frameNameTformBox"]["position"]["x"] - 13) <=
               x["nogoRegionProperties"]["box"]["box"]["size"]["x"] / 2 - 1 + 1e-6 for x in n)


def test_uzun_mesafede_olcu_hatasi():
    with pytest.raises(CeviriHatasi):
        Yerlesim.iki_noktadan((0, 0), (0, 0), (100, 0), (102.9, 0))


def test_insan_kurali_tavansiz_kalmaz():
    a = yaml.safe_load(nav2.cevir(dosya(HEPSI[3])).dosyalar["nav2_ek_ayar.yaml"])
    assert a["velocity_smoother"]["ros__parameters"]["max_velocity"][0] == 1.0


def test_en_buyuk_dosya_makul_surer():
    import time
    r = random.Random(9)
    from yardim import rastgele_cokgen
    ks = dosya(*[yasak(*rastgele_cokgen(r, r.uniform(0, 90), r.uniform(0, 90), 3)) for _ in range(60)], G=90, D=90)
    t = time.monotonic()
    try:
        spot.cevir(ks)
    except CeviriHatasi:
        pass
    assert time.monotonic() - t < 20
