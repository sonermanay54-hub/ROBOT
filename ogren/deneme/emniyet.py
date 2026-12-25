"""Model çıktısına takılan emniyet: yapay zeka DEĞİL, sabit denetim.

Bir model (hangi model olursa olsun) kural önerirse, öneri ancak şunlar doğruysa kullanıcıya gösterilir:
  1. Biçim tam: bilinen tür, bilinen alanlar, makul değerler.
  2. Önerideki her sayı ve her yer cümlede geçiyor.
  3. Cümledeki her sayı ve her yer öneride kullanılmış (eksik kural / düzeltme yakalanır).
  4. Cümlede sınır kaldırma, koşul, konu dışı istek yok.
  5. Yasak/izinli ve çalışsın/çalışmasın yönü, cümledeki açık ipucuyla çelişmiyor.
Geçemeyen öneri "sor" olur. Geçen öneri de kendiliğinden UYGULANMAZ, kullanıcı onaylar.
"""
import re
import ayristirici as a

YERLER = {a.YER_ADI.get(ad, ad): d for ad, d in a.YERLER}
EKLEMLER = {"sag_omuz", "sol_omuz", "sag_dirsek", "sol_dirsek", "bel"}
ALANLAR = {"yasak_alan": {"yer"}, "izinli_alan": {"yer"}, "hiz_siniri": {"azami_hiz"},
           "insan_mesafesi": {"dur", "yavasla"}, "saat": {"baslangic", "bitis"},
           "eklem_siniri": {"eklem", "en_az", "en_cok"}}


def _sayi(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e4


def bicim_tamam(k):
    if not isinstance(k, dict) or not isinstance(k.get("tur"), str) or k["tur"] not in ALANLAR \
            or set(k) != ALANLAR[k["tur"]] | {"tur"}:
        return False
    t = k["tur"]
    if t in ("yasak_alan", "izinli_alan"):
        return isinstance(k["yer"], str) and k["yer"] in YERLER
    if t == "hiz_siniri":
        return _sayi(k["azami_hiz"]) and 0 < k["azami_hiz"] <= 5
    if t == "insan_mesafesi":
        return _sayi(k["dur"]) and 0 < k["dur"] <= 20 and (
            k["yavasla"] is None or _sayi(k["yavasla"]) and k["dur"] < k["yavasla"] <= 20)
    if t == "saat":
        return all(isinstance(k[x], str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", k[x])
                   for x in ("baslangic", "bitis")) and k["baslangic"] != k["bitis"]
    u = [k["en_az"], k["en_cok"]]
    return isinstance(k["eklem"], str) and k["eklem"] in EKLEMLER and u != [None, None] and all(
        v is None or _sayi(v) and abs(v) <= 180 for v in u) and (None in u or u[0] < u[1])


def denetle(cumle, tahmin):
    """(sonuç, neden). Sonuç tahminin kendisi ya da {"sonuc": "sor"}."""
    if not isinstance(tahmin, dict) or tahmin.get("sonuc") not in ("kural", "sor", "yapamam"):
        return a.SOR, "biçim"
    if tahmin["sonuc"] != "kural":
        return {"sonuc": tahmin["sonuc"]}, ""
    ks = tahmin.get("kurallar")
    if not isinstance(ks, list) or not ks or not all(map(bicim_tamam, ks)):
        return a.SOR, "biçim"
    t = a.sayilari_cevir(a.sadelestir(cumle))
    if re.search(a.KALDIR, t) or re.search(a.KONUDISI, t):
        return a.SOR, "kaldırma veya konu dışı istek"
    ko = re.search(a.KOSUL, t)
    if ko and not re.search(r"gorunce|gordugunde|gelince|kaldiginda|yaklastiginda|geldiginde", ko[0]):
        return a.SOR, "koşul"
    b, kalan = a.cikar(t)

    # yerler
    gecen = {y for y, d in YERLER.items() if re.search(r"\b" + d, t)}
    kullanilan = {k["yer"] for k in ks if "yer" in k}
    if gecen != kullanilan:
        return a.SOR, "yer uyuşmuyor"
    yk, _ = a.yer_kurallari(t)
    yon = {k["yer"]: k["tur"] for k in yk}
    for k in ks:
        if "yer" in k and yon.get(k["yer"], k["tur"]) != k["tur"]:
            return a.SOR, "yasak/izinli çelişkisi"

    # sayılar: birimli olanlar bire bir
    def esit(x, y):
        return len(x) == len(y) and all(abs(p - q) < .002 for p, q in zip(sorted(x), sorted(y)))
    if not esit([v for _, v in b["hiz"]], [k["azami_hiz"] for k in ks if k["tur"] == "hiz_siniri"]):
        return a.SOR, "hız uyuşmuyor"
    m = [v for k in ks if k["tur"] == "insan_mesafesi" for v in (k["dur"], k["yavasla"]) if v is not None]
    if not esit([v for _, v in b["mesafe"]], m):
        return a.SOR, "mesafe uyuşmuyor"
    # sağ/sol ve en az/en çok ipuçları
    for k in ks:
        if k["tur"] != "eklem_siniri":
            continue
        ek_ad = k["eklem"].split("_")
        if k["eklem"] == "bel" and not re.search(r"\bbel", t) or len(ek_ad) == 2 and not re.search(
                r"\b%s\w* (?:kol\w* |ve |ile |sol\w* )*%s" % (ek_ad[0], ek_ad[1][:2]), t):
            return a.SOR, "eklem uyuşmuyor"
        alt = re.search(r"en az|\bmin|altina|asagi", t)
        ust = re.search(r"en (?:fazla|cok)|maks|\bmax|azami|ustu|yukari|\bgecme|\basma|tavan", t)
        if k["en_az"] is None and alt and not ust or k["en_cok"] is None and ust and not alt \
                or (None in (k["en_az"], k["en_cok"]) and not alt and not ust):
            return a.SOR, "en az/en çok belirsiz"
    acik = {float(v) for k in ks if k["tur"] == "eklem_siniri" for v in (k["en_az"], k["en_cok"]) if v is not None}
    derece = {v for _, v in b["derece"]}
    ek = {float(x) for x in re.findall(a.S, kalan)}
    if not derece <= acik or not acik <= derece | ek or (acik and not derece):
        return a.SOR, "açı uyuşmuyor"

    # saatler: 12 saatlik okuma serbest, ama saat ve dakika cümlede olmalı
    st = [k for k in ks if k["tur"] == "saat"]
    bulunan = [x[1][1] if isinstance(x[1], tuple) else x[1] for x in a.saatler(kalan)[0]]
    if st:
        if len(st) != 1 or len(bulunan) != 2 or None in bulunan:
            return a.SOR, "saat uyuşmuyor"
        istenen = [int(st[0][x][:2]) * 60 + int(st[0][x][3:]) for x in ("baslangic", "bitis")]
        if sorted(x % 720 for x in istenen) != sorted(x % 720 for x in bulunan):
            return a.SOR, "saat uyuşmuyor"
        adaylar = [x[1] for x in a.saatler(kalan)[0]]
        if any(not isinstance(x, tuple) and x not in istenen for x in adaylar):
            return a.SOR, "sabah/akşam uyuşmuyor"
        izin = re.search(r"\b(calissin|calisabil\w*|calisacak|acik|gezsin|aktif|serbest)\b", t)
        yasak = re.search(r"calisma(?:sin|yacak|mali|masi)|calismasi yasak|kapali|yasa[kg]|hareket etme|k[iı]mildama|kipirdama|"
                          r"dursun|gezme|dolasma|yurume|hareketsiz|kilitli|beklesin|kapan|uyu|disinda", t)
        ilk = bulunan[0] % 720 == istenen[0] % 720
        if bool(izin) == bool(yasak) and "disinda" not in t:
            return a.SOR, "saat yönü belirsiz"
        if "disinda" in t or "haric" in t:
            izin, yasak = True, False                # "9-18 dışında çalışmasın"
        if izin and not yasak and ilk or yasak and not izin and not ilk:
            return a.SOR, "saat yönü çelişkili"
    elif bulunan and not acik:
        return a.SOR, "kullanılmayan sayı"
    return tahmin, ""
