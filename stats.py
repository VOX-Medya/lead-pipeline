#!/usr/bin/env python3
"""Özet istatistik satırı basar (Telegram bildirimleri için)."""
import csv
import os
from pathlib import Path

root = Path(os.environ.get("LEAD_DATA_DIR") or
            (Path(__file__).resolve().parent / "data"))
s = root / "final" / "_summary.csv"
if s.exists():
    tot = f = sh = a = cnt = 0
    with open(s) as fp:
        for r in csv.DictReader(fp):
            tot += int(r["total"])
            f += int(r["freelancer"])
            sh += int(r["software_house"])
            a += int(r["agency"])
            cnt += 1
    print(f"Toplam: {tot} | freelancer: {f} | yazılım evi: {sh} | "
          f"ajans: {a} | ülke: {cnt}")
else:
    print("henüz final yok")
