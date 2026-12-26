"""python ozetle.py KLASOR   Denemelerin özeti (yalnız dosyalardaki ham sayılardan)."""
import json, sys, collections
from pathlib import Path
R = {f.stem: json.loads(f.read_text()) for f in sorted(Path(sys.argv[1]).glob("*.json"))}; G = collections.defaultdict(list)
for ad, o in R.items(): G[ad.rsplit("_", 1)[0]].append(o)
for ad, l in sorted(G.items()):
    n = collections.Counter()
    for o in l: n.update(o["neden"])
    t = sum(n.values()) or 1; h = [o for o in l if o["yol"] > .1]
    print(f"{ad:22} n={len(l):2} çarpan {sum(o['carpma'] > 0 for o in l):2} | hareketliyken gerçek gövde arası en az {min(o['govde_hareketli'] for o in l):.2f} m | dur mesafesi içinde hareketli {sum(o['ihlal'] for o in l):5.1f}/{sum(o['sure'] for o in l):.0f} s, {sum(o['ihlal'] > .1 for o in l)} deneme | yol {sum(o['yol'] for o in l):6.1f} m, kımıldayan {len(h)} | yasak alana en yakın {min(o['yasak'] for o in l):.2f} | " + ", ".join(f"{a} %{100 * b / t:.0f}" for a, b in n.most_common(4)))
