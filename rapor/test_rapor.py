"""python -m pytest test_rapor.py   Bütün kayıtlar benzetimdir."""
import hashlib
import json
import random
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from ornek_uret import KURAL, senaryo                       # noqa: E402
from robot_siniri.kayit import dogrula, ozetle as cekirdek_ozet  # noqa: E402
from muhur import kisa_kod, main as muhur_main, muhur_al    # noqa: E402
from rapor import SIFIR, denetle, kod_coz, main, muhurleri_oku, ozetle, rapor   # noqa: E402


@pytest.fixture(scope="session")
def k(tmp_path_factory):
    y = tmp_path_factory.mktemp("k")
    muh = senaryo(y)
    ham = (y / "olaylar.jsonl").read_bytes()
    return y, ham, muh


def satir(ham):
    return ham.splitlines(keepends=True)


def yeniden(l):
    """Dosyayı elinde tutan kötü niyetli kişi: bütün zinciri baştan hesaplar."""
    o, c = SIFIR, []
    for x in l:
        s = json.loads(x)
        s["onceki_ozet"] = o
        s["ozet"] = o = ozetle(s)
        c.append(json.dumps(s, ensure_ascii=False).encode() + b"\n")
    return b"".join(c)


def test_saglam(k):
    _, ham, muh = k
    html, s = rapor(ham, KURAL, muh)
    assert s["durum"] == "muhurlu" and s["sorunlar"] == [] and s["bosluk"] == 1
    assert "Kayıt mühürle uyuşuyor" in html and "ÖRNEK VERİ" in html
    assert rapor(ham, KURAL)[1]["durum"] == "muhursuz"
    assert rapor(ham, KURAL, muh[:1])[1]["durum"] == "kismi"


def test_cekirdekle_ayni_ozet(k):
    y, ham, _ = k
    assert dogrula(y / "olaylar.jsonl")["gecerli"]
    for x in satir(ham):
        assert ozetle(json.loads(x)) == cekirdek_ozet(json.loads(x))


def test_degistir_sil_ekle_sirala(k):
    _, ham, _ = k
    l = satir(ham)
    r = random.Random(1)
    for _ in range(60):
        i = r.randrange(1, len(l) - 2)
        s = json.loads(l[i])
        s["karar"] = "gecir" if s["karar"] != "gecir" else "dur"
        s2 = dict(s, ozet=ozetle(s))                                  # kendi özetini de düzeltmiş
        e = lambda v: json.dumps(v, ensure_ascii=False).encode() + b"\n"
        for ad, y_ in {"degis": l[:i] + [e(s)] + l[i + 1:], "ozetli": l[:i] + [e(s2)] + l[i + 1:],
                       "sil": l[:i] + l[i + 1:], "ekle": l[:i] + [l[i - 1]] + l[i:],
                       "yer": l[:i] + [l[i + 1], l[i]] + l[i + 2:], "bas": l[i:]}.items():
            html, c = rapor(b"".join(y_), KURAL)
            assert c["durum"] == "bozuk", (ad, i)
            assert html.index("Kayıt bozulmuş") < html.index("Zaman çizelgesi")
            yakin = [n for n, *_ in c["sorunlar"]]
            assert min(yakin) == {"degis": i + 1, "ozetli": i + 2, "sil": i + 1, "ekle": i + 1, "yer": i + 1, "bas": 1}[ad]


def test_sondan_silme_ve_bastan_yazma(k):
    _, ham, muh = k
    l = satir(ham)
    kisa = b"".join(l[:-5])
    assert rapor(kisa, KURAL)[1]["durum"] == "muhursuz"               # zincir TEK BAŞINA yakalayamaz
    html, s = rapor(kisa, KURAL, muh)
    assert s["durum"] == "bozuk" and "Sondan en az 5 satır eksik" in html
    sahte = [x.replace(b'"dur"', b'"gecir"') for x in l]
    assert rapor(yeniden(sahte), KURAL)[1]["durum"] == "muhursuz"     # bu da yakalanmaz
    assert rapor(yeniden(sahte), KURAL, muh)[1]["durum"] == "bozuk"   # mühürle yakalanır
    kod = kod_coz(kisa_kod(muh[-1]))
    assert rapor(yeniden(sahte), KURAL, [kod])[1]["durum"] == "bozuk"
    assert rapor(ham, KURAL, [kod])[1]["durum"] == "muhurlu"


def test_bosluk_silmeyi_gosterir(k):
    _, ham, _ = k
    l = satir(ham)
    html, s = rapor(b"".join(l[:10] + l[20:]), KURAL)
    assert s["bosluk"] == 2 and html.index("boşluk var") < html.index("Kısaca")


def test_cift_anahtar_ve_ham_oynama(k):
    """json son değeri okur; dosyaya gözle bakan ilkini görür. Zincir bunu kaçırır, biz reddederiz."""
    y, ham, _ = k
    l = satir(ham)
    l[5] = b'{"karar": "gecir", ' + l[5][1:]
    html, s = rapor(b"".join(l), KURAL)
    assert s["durum"] == "bozuk" and "iki kez" in html


@pytest.mark.parametrize("ham", [b"", b"\n", b"x\n", b"[]\n", b"\xff\xfe\n", b"{}\n", b"null\n", b"[" * 100000 + b"\n",
                                 b'{"t":NaN}\n', b'{"t":1e999}\n', b'{"a":"\\ud800"}\n', b"1" * 5000 + b"\n"])
def test_cop_dosya(ham):
    html, s = rapor(ham, KURAL)
    assert s["durum"] in ("bozuk", "bos") and "</html>" in html


def test_yari_satir(k):
    _, ham, _ = k
    html, s = rapor(ham[:-40], KURAL)
    assert s["durum"] == "bozuk" and "yarım" in html


def test_rastgele_bozma(k):
    """Rastgele bir bayt değişikliği ya zinciri bozar ya da anlamı değiştirmez (boşluk gibi)."""
    _, ham, _ = k
    r, anlam = random.Random(7), [json.loads(x) for x in satir(ham)]
    kacan = 0
    for _ in range(400):
        b = bytearray(ham)
        for _ in range(r.choice((1, 1, 3))):
            b[r.randrange(len(b))] = r.randrange(256)
        html, s = rapor(bytes(b), KURAL)
        if s["durum"] != "bozuk":
            kacan += 1
            assert [json.loads(x) for x in satir(bytes(b))] == anlam
    assert kacan < 40


def test_html_enjeksiyonu(k):
    _, ham, _ = k
    l = satir(ham)
    kotu = '</td><script>alert(1)</script><img src=x onerror=alert(1)>"\'\u202eters'
    for i in range(len(l)):
        s = json.loads(l[i])
        s["neden"], s["kural"], s["alarm"], s["olay"] = kotu, [kotu], kotu, kotu
        if "oturum" in s:
            s["oturum"] = {a: kotu for a in s["oturum"]}
        l[i] = json.dumps(s, ensure_ascii=False).encode() + b"\n"
    kur = json.loads(KURAL)
    kur["mekan"]["ad"] = kotu
    for x in kur["kurallar"]:
        x["ad"] = kotu
    html, _ = rapor(yeniden(l), json.dumps(kur).encode(), [{"satir": 1, "son_ozet": "0" * 64, "saat": kotu}], dosya_adi=kotu)
    assert "<script" not in html and "<img" not in html and "\u202e" not in html


def test_eski_bicim_eksikleri_soyler(k):
    """Çekirdeğin bugünkü kaydı: ek alan yok. Rapor çalışır, eksikleri yazar."""
    _, ham, _ = k
    l = []
    for x in satir(ham):
        s = json.loads(x)
        for a in ("saat", "oturum", "sensor", "olculen", "olay"):
            s.pop(a, None)
        l.append(json.dumps(s).encode() + b"\n")
    html, s = rapor(yeniden(l), KURAL)
    assert s["durum"] == "muhursuz"
    for y in ("Gerçek saat", "Hangi robot", "Sensörlerin durumu", "ölçülen hızı", "Kapanış satırı", "Hangi kuralların geçerli olduğu kayıtta yazmıyor"):
        assert y in html
    assert "ÖRNEK" not in html
    assert rapor(yeniden(l))[1]["durum"] == "muhursuz"                # kural dosyası da yok


def test_yanlis_kural_dosyasi(k):
    _, ham, _ = k
    assert "kayıttakiyle aynı değil" in rapor(ham, KURAL + b"\n")[0]
    with pytest.raises(ValueError):
        rapor(ham, b'{"mekan": {}}')


def test_celiskiler(k):
    _, ham, _ = k
    l = satir(ham)
    s = json.loads(l[3])
    s["uygulanan"]["vx"] = 3.0
    s["konum"] = [1.0, 1.0]
    s["sensor"]["en_yakin"], s["neden"] = 0.2, "İnsan 4,0 m yakında"
    l[3] = json.dumps(s, ensure_ascii=False).encode() + b"\n"
    y = " ".join(a for _, a in rapor(yeniden(l), KURAL)[1]["celiski"])
    for p in ("istenenden yüksek", "yasak alanın içinde", "atlamış", "sensör 0,2 m", "yer değiştirmiş", "kural sınırı"):
        assert p in y, p


def test_an_ve_pencere(k):
    _, ham, muh = k
    html, _ = rapor(ham, KURAL, muh, an="14:00:53", pencere=10)
    assert "Sorulan an" in html and "Yalnız" in html
    with pytest.raises(ValueError):
        rapor(ham, KURAL, an="09:00")


def test_uzun_gun():
    """8 saatlik gün, saniyede bir satır."""
    l, t = [], 0
    r = random.Random(3)
    while t < 28800:
        kr = r.choice(("gecir", "yavaslat", "dur"))
        for _ in range(r.randrange(1, 30)):
            l.append(json.dumps({"t": t, "karar": kr, "kural": [], "neden": "deneme", "istenen": {"vx": 1, "vy": 0, "wz": 0},
                                 "uygulanan": {"vx": 0, "vy": 0, "wz": 0}, "konum": [5, 5]}).encode())
            t += 1
    html, s = rapor(yeniden(l), KURAL)
    assert "olay daha var" in html and len(html) < 6_000_000


def test_komut_satiri(k, tmp_path, capsys):
    y, ham, _ = k
    c = tmp_path / "r.html"
    assert main([str(y / "olaylar.jsonl"), "--kurallar", str(y / "kurallar.json"), "--muhur", str(y / "muhurler.jsonl"), "-o", str(c)]) == 0
    assert c.read_text("utf-8").startswith("<!DOCTYPE")
    b = tmp_path / "b.jsonl"
    b.write_bytes(ham[500:])
    assert main([str(b), "-o", str(c)]) == 1
    assert main([str(b), "-o", str(b)]) == 2 and b.read_bytes() == ham[500:]
    assert main(["yok.jsonl", "-o", str(c)]) == 2


def test_muhur_araci(k, tmp_path, capsys):
    y, ham, _ = k
    assert muhur_main([str(y / "olaylar.jsonl"), "--yer", str(y)]) == 2
    assert muhur_main([str(y / "olaylar.jsonl"), "--yer", str(tmp_path / "usb")]) == 0
    assert re.search(r"\d+ [0-9a-f]{4}(-[0-9a-f]{4}){5}", capsys.readouterr().out)
    y2 = tmp_path / "x.jsonl"
    y2.write_bytes(ham + b'{"t": 1')                                 # yazılmakta olan satır
    assert muhur_al(y2)["satir"] == len(satir(ham))
    y2.write_bytes(ham[:300] + b"9" + ham[301:])
    assert muhur_main([str(y2), "--yer", str(tmp_path / "usb")]) == 1


def test_standart_kutuphane_yeter():
    """rapor.py tek dosya olarak, çekirdek olmadan çalışmalı."""
    s = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("rapor.py")), "--help"], capture_output=True)
    assert s.returncode == 0


# ---- saldırgan incelemede bulunan açıklar (25 Aralık 2026) ---------------------
from datetime import datetime, timedelta, timezone          # noqa: E402

T0 = datetime(2026, 12, 25, 14, 0, tzinfo=timezone(timedelta(hours=3)))


def st(t, w=None, karar="gecir", u=.5, i=.5, **k):
    s = {"t": t, "karar": karar, "kural": [], "neden": "n", "istenen": {"vx": i, "vy": 0, "wz": 0},
         "uygulanan": {"vx": u, "vy": 0, "wz": 0}, "konum": [5, 5]}
    if w is not None:
        s["saat"] = w if isinstance(w, str) else (T0 + timedelta(seconds=w)).isoformat()
    return {**s, **k}


def zinc(l):
    return yeniden([json.dumps(x) for x in l])


def muh_(ham, k=None):
    l = [json.loads(x) for x in ham.splitlines()]
    k = len(l) if k is None else k
    return {"satir": k, "son_ozet": l[k - 1]["ozet"] if k else SIFIR}


def test_uyuyan_bilgisayar_bosluk_sayilir():
    h_ = zinc([st(0, 0), st(1, 1, "dur", 0), st(2, 3601), st(3, 3602)])
    html, s = rapor(h_, None, [muh_(h_)])
    assert s["bosluk"] == 1 and "uyumuş" in html and "Durdurdu</b></td><td>yok</td><td>n</td><td class=\"tek\">0,50 → 0,00" in html
    assert "1 sa 0 dk</td>" not in html
    assert rapor(zinc([st(j, j * 5.9) for j in range(600)]))[1]["bosluk"] > 100          # yavaş yavaş kayma
    assert rapor(zinc([st(0, 0), st(1), st(2, 7200), st(3)]))[1]["bosluk"] == 1
    assert "geri gitmiş" in rapor(zinc([st(0, 0), st(1, 1), st(2, -300)]))[0]


def test_olculen_hiz():
    html, s = rapor(zinc([st(j, j, "yavaslat", .3, .5, olculen={"hiz": 1.4}) for j in range(5)]))
    assert "1,40 m/s" in html and any("dinlemiyor" in y for _, y in s["celiski"])


def test_an_boslukta():
    l = [st(j, j) for j in range(10)] + [st(j, j) for j in range(110, 120)]
    html, _ = rapor(zinc(l), an="14:01:00")
    assert "Bu an için kayıt yok" in html and "Katman o anda" not in html
    for kotu in ("nan", "25:00", "inf", "x"):
        with pytest.raises(ValueError):
            rapor(zinc(l), an=kotu)
    for p in (float("nan"), -1, 0):
        with pytest.raises(ValueError):
            rapor(zinc(l), an="14:00:01", pencere=p)


def test_cok_gun_ve_saat_dilimi():
    h_ = zinc([st(j, j) for j in range(3)] + [st(86400 + j, 86400 + j, "dur", 0) for j in range(3)])
    with pytest.raises(ValueError, match="güne"):
        rapor(h_, an="14:00:01")
    html, _ = rapor(h_, an="2026-12-26 14:00:01", pencere=5)
    assert "durduruyordu" in html and "26.12 14:00:01" in html
    assert "11:00:01" not in rapor(zinc([st(0, 0), st(1, "2026-12-25T11:00:01+00:00")]))[0]


def test_cokmez(tmp_path):
    for x in (st(0, 0, olay=["x"]), st(0, 0, olay={"a": 1}), st(0, 0, oturum={"kural_ozet": ["x"], "robot": {}}),
              st(0, 0, olay="kural_degisti", kural_ozet={}), st(0, 0, sensor=[], olculen=3, alarm=[1])):
        assert "</html>" in rapor(zinc([x, st(1, 1)]), KURAL)[0]
    for k_ in ({"tur": "eklem_siniri", "en_az": 1, "en_cok": 2}, {"tur": "hiz_siniri", "azami_hiz": 1, "cokgen": "abc"}):
        ham = json.dumps({"mekan": {"ad": "A", "genislik": 5, "derinlik": 5}, "kurallar": [{"id": "a", "ad": "b", "etkin": True, **k_}]}).encode()
        try:
            rapor(zinc([st(0, 0)]), ham)
        except ValueError as e:
            assert "kural dosyası" in str(e)
    m = tmp_path / "m"
    m.write_bytes(b"[" * 100000)
    with pytest.raises(ValueError, match="okunamadı"):
        muhurleri_oku(m)
    m.write_bytes(b'\xef\xbb\xbf{"satir": 1, "son_ozet": "' + b"a" * 64 + b'"}')
    assert len(muhurleri_oku(m)) == 1


def test_kural_gun_icinde_degisirse():
    oz = hashlib.sha256(KURAL).hexdigest()
    l = [st(0, 0, oturum={"robot": "R", "kural_ozet": oz}), st(1, 1, olay="kural_degisti")]
    assert "kayıttakiyle aynı değil" in rapor(zinc(l), KURAL)[0]
    assert "kayıttakiyle aynı değil" not in rapor(zinc(l[:1]), KURAL)[0]


def test_muhur_sozu_abartmaz():
    h_ = zinc([st(j, j) for j in range(20)])
    assert rapor(h_, None, [muh_(h_, 0)])[1]["durum"] == "muhursuz"
    html, s = rapor(h_, None, [muh_(h_, 1)] * 50)
    assert s["durum"] == "kismi" and s["muhur"]["toplam"] == 1 and "Yalnız ilk 1 satır mühürlü" in html
    html, _ = rapor(h_, None, [{**muh_(h_), "saat": "2020-01-01T00:00:00+03:00", "imza": "x"}])
    assert "önce alınmış görünüyor" in html and "imzayı denetlemez" in html and "01.01.2020" in html


def test_dikkat_listesi_onemliyi_gommez():
    l = [st(j, j, "dur", .3) for j in range(30)] + [st(30, 30, "dur", 0, alarm="ALARMX")]
    html, s = rapor(zinc(l))
    assert len(s["celiski"]) == 2 and "ALARMX" in s["celiski"][0][1]
    l = [st(j, j) for j in range(100)]
    l[21]["alarm"] = "ALARMX"
    l[25].update(karar="dur")
    html, _ = rapor(zinc(l), an="14:00:50", pencere=10)
    assert "ALARMX" in html and "dışında" in html


def test_kutu_cumleleri(k):
    _, ham, _ = k
    assert "Son satır yarım kalmış" in rapor(ham[:-40], KURAL)[0] and "Kayıt bozulmuş" not in rapor(ham[:-40], KURAL)[0]
    l = satir(ham)
    s = json.loads(l[5])
    s["neden"] = "sahte"
    s["ozet"] = ozetle(s)
    html, _ = rapor(b"".join(l[:5] + [json.dumps(s).encode() + b"\n"] + l[6:]), KURAL)
    assert "İlk 5 satırın zinciri tutuyor" in html              # sahte 6. satıra kefil olma


def test_ek_celiskiler():
    d_ = lambda *a, **e: " ".join(y for _, y in rapor(zinc([st(0, 0), *a]), KURAL)[1]["celiski"])
    assert "harekete izin" in d_(st(1, 1, "dur", 0, uygulanan={"vx": 0, "vy": 0, "wz": 1}))
    assert "istenenden düşük" in d_(st(1, 1, u=.1))
    assert "tersi yönde" in d_(st(1, 1, u=-.3))
    assert "durdurmamış" in d_(st(1, 1, sensor={"insan": "var", "en_yakin": .1}))
    assert "çalışmıyorken" in d_(st(1, 1, sensor={"insan": "yok"}))
    assert "satır eklenmiş" in d_(st(1, 1, olay="kapanis"), st(2, 2))


def test_hizli_ve_sinirli():
    t = time.time()
    html, _ = rapor(zinc([st(j, j, oturum={"robot": f"R{j}"}, olay="isaret") for j in range(8000)]))
    assert time.time() - t < 6 and len(html) < 5_000_000 and "olay işareti daha var" in html


def test_tekrar_bosluk_degildir():
    assert rapor(zinc([st(0), st(6, tekrar=119), st(13, tekrar=139)]))[1]["bosluk"] == 0
    for n in (0, 5, True, "119", None):                         # az adım ya da bozuk sayı süreyi açıklamaz
        assert rapor(zinc([st(0), st(6, tekrar=n)]))[1]["bosluk"] == 1
