"""Emniyet denetimi bozuk önerileri yakalıyor mu? Doğru etiketler bilerek bozulur."""
import copy, json, collections, sys, puanla
from emniyet import denetle, YERLER
sat = [json.loads(l) for f in (sys.argv[1:] or ["test_c.jsonl"]) for l in open(f, encoding="utf-8")]


def bozmalar(e):
    for i, k in enumerate(e["kurallar"]):
        def yeni(**d):
            y = copy.deepcopy(e); y["kurallar"][i].update(d); return y
        t = k["tur"]
        if "yer" in k:
            yield "yanlış yer", yeni(yer=next(y for y in YERLER if y != k["yer"]))
            yield "yasak/izinli takası", yeni(tur="izinli_alan" if t == "yasak_alan" else "yasak_alan")
        if t == "hiz_siniri":
            yield "hız iki katı", yeni(azami_hiz=k["azami_hiz"] * 2)
            yield "km/h çevrilmemiş", yeni(azami_hiz=round(k["azami_hiz"] * 3.6, 3))
        if t == "insan_mesafesi":
            yield "mesafe yarısı", yeni(dur=k["dur"] / 2)
            if k["yavasla"]:
                yield "yavaşlama düşürülmüş", yeni(yavasla=None)
        if t == "saat":
            yield "saat ters", yeni(baslangic=k["bitis"], bitis=k["baslangic"])
            h = (int(k["bitis"][:2]) + 12) % 24
            if "%02d%s" % (h, k["bitis"][2:]) != k["baslangic"]:
                yield "sabah/akşam kaymış", yeni(bitis="%02d%s" % (h, k["bitis"][2:]))
        if t == "eklem_siniri":
            o = k["eklem"].replace("sag", "X").replace("sol", "sag").replace("X", "sol")
            if o != k["eklem"]:
                yield "sağ/sol karışmış", yeni(eklem=o)
            if k["en_az"] is None or k["en_cok"] is None:
                yield "en az/en çok karışmış", yeni(en_az=k["en_cok"], en_cok=k["en_az"])
        if len(e["kurallar"]) > 1:
            y = copy.deepcopy(e); del y["kurallar"][i]; yield "kural eksik", y


if __name__ == "__main__":
    kural = [s for s in sat if s["etiket"]["sonuc"] == "kural"]
    gecti = [denetle(s["cumle"], s["etiket"]) for s in kural]
    print("Doğru öneri geçti: %d/%d" % (sum(g[0]["sonuc"] == "kural" for g in gecti), len(kural)))
    print("  takılma nedenleri:", dict(collections.Counter(g[1] for g in gecti if g[1])))
    c = collections.defaultdict(collections.Counter)
    for s in kural:
        for ad, y in bozmalar(s["etiket"]):
            r, _ = denetle(s["cumle"], y)
            c[ad]["kaçtı" if puanla.sinifla(r, s["etiket"]) == "tehlikeli" else "yakalandı"] += 1
    for ad, x in sorted(c.items()):
        print("  %-24s yakalandı %3d  kaçtı %3d" % (ad, x["yakalandı"], x["kaçtı"]))
    print("Toplam bozuk öneri: yakalandı %d, kaçtı %d" % (
        sum(x["yakalandı"] for x in c.values()), sum(x["kaçtı"] for x in c.values())))
    # kural olmaması gereken cümlede model uydurursa
    uy = [s for s in sat if s["etiket"]["sonuc"] != "kural"]
    k = 0
    for s in uy:
        for o in ({"tur": "hiz_siniri", "azami_hiz": 0.5}, {"tur": "insan_mesafesi", "dur": 1.0, "yavasla": None},
                  {"tur": "yasak_alan", "yer": "mutfak"}):
            k += denetle(s["cumle"], {"sonuc": "kural", "kurallar": [o]})[0]["sonuc"] == "kural"
    print("Kural çıkmaması gereken %d cümlede uydurma öneri: %d/%d geçti" % (len(uy), k, 3 * len(uy)))
