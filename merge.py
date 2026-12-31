#!/usr/bin/env python3
"""
Tüm kaynakları ülke ülke tek şemada birleştirir.

Girdiler:
  data/github/freelancers_CC.csv   (email,name,login,city,country,source)
  data/github/orgs_CC.csv          (name,login,email,website,country,type,source)
  data/emails/agencies_CC.csv      (email,emails,name,website,country,type,source_url)

Çıktı: data/final/{CC}.csv
  email,name,type,city,country,website,source

Ayrıca data/final/_summary.csv: ülke başına satır sayısı.
"""
import csv
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("LEAD_DATA_DIR") or (BASE / "data"))
GITHUB = DATA_ROOT / "github"
EMAILS = DATA_ROOT / "emails"
FINAL = DATA_ROOT / "final"
FINAL.mkdir(parents=True, exist_ok=True)

HEADER = ["email", "name", "type", "city", "country", "website", "source"]


def norm_country(v):
    return (v or "").strip()


def main():
    countries = {}
    seen = set()

    # 1) Freelancerlar (GitHub commit e-postaları)
    for fp in sorted(GITHUB.glob("freelancers_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                email = (r.get("email") or "").strip().lower()
                if not email or email in seen:
                    continue
                seen.add(email)
                countries.setdefault(cc, []).append({
                    "email": email, "name": r.get("name", ""), "type": "freelancer",
                    "city": r.get("city", ""), "country": r.get("country", ""),
                    "website": "", "source": r.get("source", ""),
                })

    # 2) Org'lardan doğrudan e-postası olanlar (yazılım evleri)
    for fp in sorted(GITHUB.glob("orgs_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                email = (r.get("email") or "").strip().lower()
                if not email or email in seen:
                    continue
                seen.add(email)
                countries.setdefault(cc, []).append({
                    "email": email, "name": r.get("name", ""),
                    "type": "software_house", "city": "",
                    "country": r.get("country", ""), "website": r.get("website", ""),
                    "source": r.get("source", ""),
                })

    # 3) Site taramasından gelenler (ajanslar + site üzerinden bulunan yazılım evleri)
    for fp in sorted(EMAILS.glob("agencies_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                email = (r.get("email") or "").strip().lower()
                if not email or email in seen:
                    continue
                seen.add(email)
                countries.setdefault(cc, []).append({
                    "email": email, "name": r.get("name", ""),
                    "type": r.get("type", "agency"), "city": "",
                    "country": r.get("country", ""),
                    "website": r.get("website", ""),
                    "source": r.get("source_url", ""),
                })

    # Türkiye güvenliği: TR anahtarı oluşursa atla
    countries.pop("TR", None)

    summary = []
    for cc in sorted(countries):
        rows = countries[cc]
        out = FINAL / f"{cc}.csv"
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=HEADER)
            w.writeheader()
            w.writerows(rows)
        # tip dağılımı
        types = {}
        for r in rows:
            types[r["type"]] = types.get(r["type"], 0) + 1
        summary.append({"country_code": cc, "country": rows[0]["country"],
                        "total": len(rows),
                        "freelancer": types.get("freelancer", 0),
                        "software_house": types.get("software_house", 0),
                        "agency": types.get("agency", 0)})
        print(f"{cc}: {len(rows)} satır {types}")

    with open(FINAL / "_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["country_code", "country", "total",
                                          "freelancer", "software_house", "agency"])
        w.writeheader()
        w.writerows(summary)
    print(f"BİTTİ. Toplam {sum(s['total'] for s in summary)} benzersiz e-posta, "
          f"{len(summary)} ülke.")


if __name__ == "__main__":
    main()
