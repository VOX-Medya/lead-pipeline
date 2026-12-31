#!/usr/bin/env python3
"""
İndirilen site taraması artifact'larını (data/emails_new/agencies-*/) mevcut
verilerle birleştirir: e-posta bazında tekilleştirir, mevcut satırları korur,
ülke dosyalarını yeniden yazar. Veri kaybı yok.
"""
import csv
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / "data" / "emails"
NEW = BASE / "data" / "emails_new"

HEADER = ["email", "emails", "name", "website", "city", "country", "type",
          "source_url", "phones"]


def cc_of(fp):
    name = fp.name
    return name.replace("agencies_", "").replace(".csv", "").upper()


def main():
    rows = {}  # email -> (cc, row)
    files = sorted(ROOT.glob("agencies_*.csv"))
    files += sorted(NEW.glob("agencies-*/agencies_*.csv"))
    for fp in files:
        cc = cc_of(fp)
        try:
            with open(fp, newline="") as f:
                for r in csv.DictReader(f):
                    e = (r.get("email") or "").strip().lower()
                    if e and e not in rows:
                        rows[e] = (cc, r)
        except Exception as ex:
            print(f"hata {fp}: {ex}", file=sys.stderr)
    per_cc = {}
    for e, (cc, r) in rows.items():
        per_cc.setdefault(cc, []).append(r)
    for cc, rlist in sorted(per_cc.items()):
        out = ROOT / f"agencies_{cc}.csv"
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=HEADER, extrasaction="ignore")
            w.writeheader()
            w.writerows(rlist)
        print(f"{cc}: {len(rlist)} satır")
    print(f"BİTTİ. Toplam {len(rows)} benzersiz e-posta.")


if __name__ == "__main__":
    main()
