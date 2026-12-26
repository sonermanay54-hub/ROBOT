"""Demo sahneleri sınırın içinde kalıyor mu? Uzaklık, robotun parça köşelerinden ölçülür."""
import sys

import pytest
from ortak import KOK

pytest.importorskip("mujoco"); pytest.importorskip("PIL")
sys.path.insert(0, str(KOK / "demo"))
import canli          # noqa: E402
import video          # noqa: E402


@pytest.mark.parametrize("i", range(4))
def test_sahne(i, tmp_path):
    s = video.SAHNELER[i]
    son = {}
    for acik in (False, True):
        for _, b in video.sahne_oyna(s, acik, tmp_path / "k.jsonl"):
            son[acik] = b["olcu"].deger
    if s["olcum"] == "mutfak":
        assert son[False] < 0 < 0.09 < son[True]
    elif s["olcum"] == "insan":
        assert son[False][0] < 0.05 and son[True] [0] >= 0.8 and son[True][1] < 0.02
    elif s["olcum"] == "kol":
        assert son[False] < -100 and son[True] >= -45
    else:
        assert son[True] < son[False] - 2
    assert video.dogrula(tmp_path / "k.jsonl")["gecerli"]


def test_canli_penceresiz():
    o = canli.Oyun(video.KURALLAR)
    for _ in range(3):
        o.tus(canli.YUKARI)
    for _ in range(200):
        o.adim()
    x, y, _ = o.robot.yer
    assert 0.6 < x < 7.4 and 0.6 < y < 5.4 and abs(o.robot._hiz[0]) < 0.05
    o.tus(ord("L"))
    for _ in range(200):
        o.adim()
    assert o.robot.yer[0] > 8


def test_canli_kaydi_ve_onay(tmp_path):
    o = canli.Oyun(video.KURALLAR, tmp_path / "s.jsonl")
    o.tus(canli.YUKARI)
    for _ in range(60):
        o.adim()
    o.tus(ord("L"))
    for _ in range(20):
        o.adim()
    o.tus(ord("L"))                       # sınır yeniden açıldı: konum bekçisi boş yere kilitlenmesin
    for _ in range(40):
        o.adim()
        assert "onayla" not in o.son
    o.gecit.bitir()
    assert video.dogrula(tmp_path / "s.jsonl")["gecerli"]
    assert "konum_onayi" in (tmp_path / "s.jsonl").read_text(encoding="utf-8")
