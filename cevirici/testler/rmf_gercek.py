"""Gerçek rmf_fleet_adapter ile: verdiğimiz numaralar RMF'nin numaralarıyla aynı mı, planlayıcı kapalı yoldan geçiyor mu?

RoboStack ortamında çalıştır:  python testler/rmf_gercek.py
"""
import json
import random
import tempfile
from pathlib import Path

import rmf_adapter.geometry as geometry
import rmf_adapter.graph as graph
import rmf_adapter.vehicletraits as traits
import yaml
from yardim import VERI, dosya, hiz, kutu, yasak

from robot_cevirici import rmf

pro = traits.Profile(geometry.make_final_convex_circle(0.3), geometry.make_final_convex_circle(0.5))
tr_ = traits.VehicleTraits(linear=traits.Limits(0.7, 0.3), angular=traits.Limits(1.0, 0.45), profile=pro)
tr_.differential.reversible = True


def gercek(g):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "g.yaml"
        p.write_text(yaml.safe_dump(g, sort_keys=False))
        return graph.parse_graph(str(p), tr_)


def yer(gr, i):
    return tuple(round(float(v), 6) for v in gr.get_waypoint(i).location)


def karsilastir(g):
    """Hesapladığımız her numaranın uçları, dosyadaki çizginin uçlarında mı?"""
    gr, no, say = gercek(g), rmf.numaralar(g), 0
    for (kat, i), nolar in no.items():
        v, ln = g["levels"][kat]["vertices"], g["levels"][kat]["lanes"][i]
        a, b = (tuple(round(float(q), 6) for q in v[ln[j]][:2]) for j in (0, 1))
        son = gr.get_lane(nolar[-1])
        ilk = gr.get_lane(nolar[0])
        assert yer(gr, ilk.entry.waypoint_index) == a and yer(gr, son.exit.waypoint_index) == b, (kat, i, nolar)
        say += len(nolar)
    asansor = {}
    for sv in g["levels"].values():
        for v in sv["vertices"]:
            if v[2].get("lift"):
                asansor[v[2]["lift"]] = asansor.get(v[2]["lift"], 0) + 1
    assert gr.num_lanes == say + sum(2 * (n - 1) for n in asansor.values())
    return gr, say


ofis = yaml.safe_load((VERI / "office_nav.yaml").read_text())
_, n = karsilastir(ofis)
print(f"ofis örneği: {n} çizginin numarası tuttu")

toplam = fazla = 0
for t in range(200):                 # kapı + yanaşma, asansör, birden çok kat: numara kaydıran her şey
    r = random.Random(t)
    g = {"building_name": "b", "doors": {}, "lifts": {"A": {"position": [0, 0, 0], "dims": [2, 2]}}, "levels": {}}
    for kat in ("L2", "L1", "L10")[:r.randint(1, 3)]:
        v = [[0.0, 0.0, {"lift": "A"}]] + [[r.uniform(-20, 20), r.uniform(-20, 20), {"name": ""}] for _ in range(6)]
        ln = []
        for _ in range(r.randint(3, 15)):
            a, b = r.sample(range(7), 2)
            o = {}
            if r.random() < .4:
                o["door_name"] = "k"
            if r.random() < .4:
                o["dock_name"] = r.choice(["d", ""])
            if r.random() < .3:
                o["speed_limit"] = .4
            ln.append([a, b, o])
        g["levels"][kat] = {"vertices": v, "lanes": ln}
    _, n = karsilastir(g)
    toplam += n
    fazla += n - sum(len(x["lanes"]) for x in g["levels"].values())
print(f"200 rastgele dosya: {toplam} numara tuttu, {fazla} tanesi dosya sırasını kaydıran ek çizgi")
assert fazla > 50

ks = dosya(yasak(*kutu(2, 0, 4, 2)), hiz(0.5))
g = {"building_name": "b", "doors": {}, "lifts": {}, "levels": {"L1": {"vertices": [[1, 1, {}], [5, 1, {}], [5, 6, {}], [1, 6, {}]],
     "lanes": [[0, 1, {}], [1, 0, {}], [0, 3, {}], [3, 2, {}], [2, 1, {"speed_limit": .2}]]}}}
s = rmf.cevir(ks, g)
y = gercek(yaml.safe_load(s.dosyalar["yol_sinirli.yaml"]))
cift = [(y.get_lane(i).entry.waypoint_index, y.get_lane(i).exit.waypoint_index) for i in range(y.num_lanes)]
assert cift == [(0, 3), (3, 2), (2, 1)]
print("sınırlı yol dosyasını gerçek RMF okudu, yasak alandan geçen iki çizgi yok:", cift)

from rmf_fleet_msgs.msg import LaneRequest, SpeedLimitedLane, SpeedLimitRequest  # noqa: E402

LaneRequest(**json.loads(s.dosyalar["lane_request.json"]))
h = json.loads(s.dosyalar["speed_limit_request.json"])
m = SpeedLimitRequest(fleet_name=h["fleet_name"], speed_limits=[SpeedLimitedLane(**x) for x in h["speed_limits"]], remove_limits=[])
assert [(x.lane_index, x.speed_limit) for x in m.speed_limits] == [(2, .5), (3, .5), (4, .2)]
print("istekler gerçek mesaj türlerine oturdu")
print("TAMAM")
