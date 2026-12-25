import json

import pytest
from ortak import *
from robot_siniri import KuralHatasi, kurallari_coz, kurallari_yukle

KARE = [[0, 0], [2, 0], [2, 2], [0, 2]]


def test_ornek_dosya():
    k = kurallari_yukle(KOK / "ornekler" / "fuar.json")
    assert len(k.kurallar) == 6 and k.genislik == 10


def test_kapali_kural_uygulanmaz():
    m = motor(yasak([[4, 3], [6, 3], [6, 5], [4, 5]], etkin=False))
    assert m.karar_ver(0, Durum(0, 5, 4), Komut(0.5, t=0, sira=1)).karar == "gecir"


def _boz(**d):
    r = yasak(KARE)
    r.update(d)
    return dosya({k: v for k, v in r.items() if v != "SIL"})


BOZUK = {
    "bos": "", "yari": dosya(yasak(KARE))[:-5], "liste": "[]", "null": "null",
    "surum": dosya().replace('"0.1"', '"9"'), "surum sayi": dosya().replace('"0.1"', "0.1"),
    "bilinmeyen tur": _boz(tur="uzaylı"), "bilinmeyen kapali": _boz(tur="uzaylı", etkin=False),
    "yazim hatasi": dosya({**hiz(1), "azami_hizz": 2}), "eksik": _boz(ad="SIL"),
    "etkin yazi": _boz(etkin="false"), "etkin sayi": _boz(etkin=1),
    "NaN": dosya(hiz(1)).replace('"azami_hiz": 1', '"azami_hiz": NaN'),
    "1e999": dosya(hiz(1)).replace('"azami_hiz": 1', '"azami_hiz": 1e999'),
    "dev tam sayi": dosya(hiz(1)).replace('"azami_hiz": 1', '"azami_hiz": 1' + "0" * 400),
    "eksi hiz": dosya(hiz(-1)), "hiz yazi": dosya(hiz("1")), "hiz bool": dosya(hiz(True)),
    "iki kose": _boz(cokgen=[[0, 0], [1, 1]]), "papyon": _boz(cokgen=[[0, 0], [2, 2], [2, 0], [0, 2]]),
    "cizgi": _boz(cokgen=[[0, 0], [1, 1], [2, 2]]), "ayni kose": _boz(cokgen=[[0, 0], [0, 0], [2, 2], [0, 2]]),
    "uc koordinat": _boz(cokgen=[[0, 0, 1], [2, 0], [2, 2]]),
    "ters mesafe": dosya(insan(1, 2)), "sifir dur": dosya(insan(1, 0)),
    "saat": dosya(saat("25:00", "08:00")), "saat2": dosya(saat("8:00", "09:00")),
    "saat3": dosya(saat("٠٨:٠٠", "09:00")), "ayni saat": dosya(saat("08:00", "08:00")),
    "ters eklem": dosya(eklem(10, -10)), "ayni id": dosya(hiz(1), hiz(2)),
    "alt cizgi": dosya(hiz(1, "_mekan")), "cift anahtar": dosya(hiz(1)).replace('"azami_hiz"', '"azami_hiz": 9, "azami_hiz"'),
    "negatif mekan": dosya(w=-3), "derin": "[" * 100000, "vekil": '{"surum": "\\ud800"}',
}


@pytest.mark.parametrize("ad", BOZUK)
def test_bozuk_dosya(ad):
    with pytest.raises(KuralHatasi):
        kurallari_coz(BOZUK[ad])
    k = Motor.metinden(BOZUK[ad]).karar_ver(0, Durum(0, 5, 4), Komut(0.5, t=0, sira=1))
    assert k.karar == "dur" and k.vx == 0


def test_olmayan_dosya(tmp_path):
    assert Motor.dosyadan(tmp_path / "yok.json").karar_ver(0, Durum(0, 5, 4), Komut(0.1, t=0, sira=1)).karar == "dur"
