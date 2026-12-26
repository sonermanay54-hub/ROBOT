"""Robot kaçarken arkadan gelen insan: dur mesafesinin içindeyken robot hâlâ hareketli mi?"""
import json
from ortak import *
K = json.dumps({"surum": "0.1", "mekan": {"ad": "O", "genislik": 40, "derinlik": 8}, "kurallar": [{"id": "k", "tur": "insan_mesafesi", "ad": "U", "etkin": True, "yavasla": 2.0, "dur": 1.0}]})
for hiz in (0.6, 1.0, 1.4, 1.6):
    m = Motor.metinden(K, RobotProfili()); x, v, h = 10., 0., 7.; sur = en = 0; kuy = [0] * 3
    for a in range(400):
        t = a * .05; k = m.karar_ver(t, Durum(t=t, x=x, y=4, yon=0, vx=v, vy=0, wz=0, insanlar=(Insan(h, 4),), insan_t=t), Komut(1., 0, 0, t=t, sira=a)); kuy.append(k.vx); g = kuy[-4]
        v = min(g, v + 1.5 * .05) if g > v else max(g, v - .8 * .05); x += v * .05; h += hiz * .05 * (a > 40); ar = x - h - .65
        if ar < 1.0 and v > .05: sur += .05; en = max(en, v)
        if ar < .05: break
    print("insan", hiz, "m/s: dur mesafesinin içinde hareketli %.2f s, en çok %.2f m/s" % (sur, en))
