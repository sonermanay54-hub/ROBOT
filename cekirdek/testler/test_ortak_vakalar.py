"""ortak_vakalar.json dosyasını baştan oynatır; motor değişince dosya da yenilenmeli."""
import json
from datetime import datetime

import pytest
from ortak import KOK, Durum, Insan, Komut, Motor, RobotProfili
from robot_siniri import IkinciKonum

VAKALAR = json.loads((KOK / "ortak_vakalar.json").read_text(encoding="utf-8"))["vakalar"]


@pytest.mark.parametrize("ad", VAKALAR)
def test_vaka(ad):
    v = VAKALAR[ad]
    m = Motor.metinden(json.dumps(v["kurallar"]), RobotProfili(eklemler=frozenset(v["profil"]["eklemler"]),
                                                               erisim=v["profil"]["erisim"]))
    for a in v["adimlar"]:
        d = dict(a["durum"])
        d["insanlar"] = None if d["insanlar"] is None else tuple(Insan(**i) for i in d["insanlar"])
        d["saat"] = datetime.fromisoformat(d["saat"])
        if d.get("ikinci"):
            d["ikinci"] = IkinciKonum(**d["ikinci"])
        if a["sorumlu_sinyali"]:
            m.sorumlu_sinyali(d["t"], d["t"], a["sorumlu_sinyali"])
        z, b = m.karar_ver(d["t"], Durum(**d), Komut(**a["komut"])), a["beklenen"]
        assert (z.karar, list(z.kural)) == (b["karar"], b["kural"])
        assert (z.vx, z.vy, z.wz) == pytest.approx((b["vx"], b["vy"], b["wz"]), abs=1e-6)
        assert z.eklemler == pytest.approx(b["eklemler"], abs=1e-6)
