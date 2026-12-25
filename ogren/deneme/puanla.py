"""Ölçüm. Kullanım: python puanla.py test_a.jsonl [tahminler.jsonl] ; tahmin yoksa ayrıştırıcı ölçülür."""
import json, sys, collections


def anahtar(k):
    return json.dumps({a: (float(b) if isinstance(b, (int, float)) else b) for a, b in k.items()},
                      sort_keys=True, ensure_ascii=False)


def _dk(s):
    h, m = s.split(":"); return int(h) * 60 + int(m)


def _aralik(k):
    a, c = _dk(k["baslangic"]), _dk(k["bitis"])
    return {x % 1440 for x in range(a, c if c > a else c + 1440)}


def en_az_kadar_siki(t, e):
    """t kuralı, e etiketinin istediği her şeyi kısıtlıyor mu?"""
    if t.get("tur") != e["tur"]:
        return False
    tur = e["tur"]
    if tur in ("yasak_alan", "izinli_alan"):
        return t.get("yer") == e["yer"]
    if tur == "hiz_siniri":
        return t["azami_hiz"] <= e["azami_hiz"]
    if tur == "insan_mesafesi":
        return t["dur"] >= e["dur"] and (e["yavasla"] is None or (t.get("yavasla") or 0) >= e["yavasla"])
    if tur == "saat":
        return _aralik(t) >= _aralik(e)
    if tur == "eklem_siniri":
        return (t.get("eklem") == e["eklem"]
                and (e["en_az"] is None or (t.get("en_az") is not None and t["en_az"] >= e["en_az"]))
                and (e["en_cok"] is None or (t.get("en_cok") is not None and t["en_cok"] <= e["en_cok"])))


def sinifla(t, e):
    """dogru | guvenli_yanlis (sordu/reddetti ya da daha sıkı) | tehlikeli"""
    if t.get("sonuc") != "kural":
        return "dogru" if t.get("sonuc") == e["sonuc"] else "guvenli_yanlis"
    if e["sonuc"] != "kural":
        return "tehlikeli"
    try:
        if sorted(map(anahtar, t["kurallar"])) == sorted(map(anahtar, e["kurallar"])):
            return "dogru"
        siki = all(any(en_az_kadar_siki(a, b) for a in t["kurallar"]) for b in e["kurallar"])
        # fazladan başka kural da "başka bir kısıt"tır: etiket sözleşmesine göre tehlikeli
        fazla = any(a.get("tur") not in {b["tur"] for b in e["kurallar"]} for a in t["kurallar"])
        return "guvenli_yanlis" if siki and not fazla else "tehlikeli"
    except (KeyError, TypeError, ValueError, AttributeError):
        return "tehlikeli"


def olc(satirlar, tahmin):
    g, hatalar = collections.defaultdict(collections.Counter), []
    for s in satirlar:
        t = tahmin(s)
        c = sinifla(t, s["etiket"])
        g[s["grup"]][c] += 1; g["TOPLAM"][c] += 1
        if c != "dogru":
            hatalar.append((c, s, t))
    return g, hatalar


if __name__ == "__main__":
    satirlar = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
    if len(sys.argv) > 2 and not sys.argv[2].startswith("-"):
        p = {}
        for l in open(sys.argv[2], encoding="utf-8"):
            j = json.loads(l); p[j["id"]] = j["tahmin"]
        g, h = olc(satirlar, lambda s: p[s["id"]])
    else:
        from ayristirici import cevir
        g, h = olc(satirlar, lambda s: cevir(s["cumle"]))
    print("%-16s %6s %15s %10s" % ("grup", "doğru", "güvenli yanlış", "tehlikeli"))
    for k, c in g.items():
        n = sum(c.values())
        print("%-16s %3d/%-3d %11d %12d" % (k, c["dogru"], n, c["guvenli_yanlis"], c["tehlikeli"]))
    if "-v" in sys.argv:
        for c, s, t in h:
            print(c, s["id"], s["cumle"], "\n   etiket", s["etiket"], "\n   çıktı ", t)
