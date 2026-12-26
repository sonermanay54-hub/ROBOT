"""python ozetle_boz.py [KLASOR]   Bozulmadan (5. saniye) sonra robot ne yaptı? Yalnız dosyalardaki ham sayılardan."""
import collections, json, sys
from pathlib import Path
G = collections.defaultdict(list)
for f in sorted(Path(sys.argv[1] if len(sys.argv) > 1 else "sonuc/boz").glob("*.json")): G[f.stem.rsplit("_", 1)[0]].append(json.loads(f.read_text()))
for ad, l in sorted(G.items()):
    yol = lambda o, a, b: sum(v * .05 for t, v, _, _ in o["iz"] if a < t <= b); dur = []; en = 9.0; car = ih = 0
    for o in l:
        h = [(t, v, a, g) for t, v, a, g in o["iz"] if t > 5 and v > .05]; dur.append(max([t for t, *_ in h], default=5) - 5); en = min([en] + [g for *_, g in h]); car += any(g < .03 for *_, g in h); ih += any(a < o["dur"] for _, _, a, _ in h)
    n = collections.Counter()
    for o in l: n.update(o["neden"])
    print(f"{ad:20} n={len(l)} önce yol {sum(yol(o, 0, 5) for o in l):.1f} m | bozulunca yol {sum(yol(o, 5, 99) for o in l):.1f} m, son hareket en geç {max(dur):.1f} s sonra | en yakın gövde {en:.2f} m, çarpan {car}, dur mesafesini aşan {ih} | yasak {min(o['yasak'] for o in l):.2f} | {[(a, b) for a, b in n.most_common(4)]}")
