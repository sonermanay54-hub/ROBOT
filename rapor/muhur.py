"""Kaydın mührünü alır ve BAŞKA bir yere yazar.

    python muhur.py olaylar.jsonl --yer E:\\muhurler             (bir kez)
    python muhur.py olaylar.jsonl --yer E:\\muhurler --her 60    (dakikada bir)

Mühür = o ana kadarki satır sayısı + son satırın özeti + saat. Kişisel bilgi içermez.
Ekrana basılan kısa kodu fuar sorumlusuna veya müşteriye mesajla gönderin: kod başkasının
telefonunda durduğu sürece kaydı sonradan baştan yazmak anlaşılır.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from rapor import SIFIR, denetle


def muhur_al(kayit) -> dict:
    ham = Path(kayit).read_bytes()
    ham = ham[:ham.rfind(b"\n") + 1]            # o an yazılmakta olan satırı bekleme
    d = denetle(ham)
    if d["sorunlar"]:
        i, _, y = d["sorunlar"][0]
        raise ValueError(f"kayıt zaten bozuk, mühürlenmedi. Satır {i}: {y}")
    s = d["satirlar"]
    return {"saat": datetime.now().astimezone().isoformat(timespec="seconds"), "satir": len(s),
            "son_ozet": s[-1]["ozet"] if s else SIFIR}


def kisa_kod(m: dict) -> str:
    o = m["son_ozet"][:24]
    return f"{m['satir']} " + "-".join(o[i:i + 4] for i in range(0, 24, 4))


def yaz(m: dict, yer) -> Path:
    yol = Path(yer) / "muhurler.jsonl"
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "a", encoding="utf-8") as f:
        f.write(json.dumps(m) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return yol


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="Olay kaydının mührünü alır.")
    a.add_argument("kayit")
    a.add_argument("--yer", required=True, help="kayıttan AYRI klasör: USB bellek, paylaşılan klasör")
    a.add_argument("--her", type=float, help="kaç saniyede bir")
    s = a.parse_args(argv)
    if Path(s.yer).resolve() == Path(s.kayit).resolve().parent:
        print("Mühür, kayıtla aynı klasörde işe yaramaz. Başka bir yer seçin.", file=sys.stderr)
        return 2
    son = None
    while True:
        try:
            m = muhur_al(s.kayit)
            if m["son_ozet"] != son:
                yaz(m, s.yer)
                son = m["son_ozet"]
                print(f"Robot kaydı mührü, {datetime.now().strftime('%d.%m.%Y %H:%M')}: {kisa_kod(m)}", flush=True)
        except (OSError, ValueError) as h:
            print(f"Mühür alınamadı: {h}", file=sys.stderr, flush=True)
            if not s.her:
                return 1
        if not s.her:
            return 0
        time.sleep(max(1.0, s.her))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass
