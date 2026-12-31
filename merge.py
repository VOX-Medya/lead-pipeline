#!/usr/bin/env python3
"""
Tüm kaynakları ülke ülke tek şemada birleştirir.

Girdiler:
  data/github/freelancers_CC.csv   (email,name,login,city,country,source)
  data/github/profiles_CC.csv      (login,name,bio,company,blog,followers,...)
  data/github/orgs_CC.csv          (name,login,email,website,country,type,source)
  data/emails/agencies_CC.csv      (email,emails,name,website,country,type,
                                    source_url,phones)
  data/dan/dan_employees_CC.csv    (source_url,employees)

Çıktı: data/final/{CC}.csv
  email,name,type,city,country,website,source,bio,company,blog,followers,
  phones,employees

Ayrıca data/final/_summary.csv: ülke başına satır sayısı.
"""
import csv
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("LEAD_DATA_DIR") or (BASE / "data"))
GITHUB = DATA_ROOT / "github"
EMAILS = DATA_ROOT / "emails"
DAN = DATA_ROOT / "dan"
FINAL = DATA_ROOT / "final"
FINAL.mkdir(parents=True, exist_ok=True)

HEADER = ["email", "name", "type", "city", "country", "website", "source",
          "bio", "company", "blog", "followers", "phones", "employees"]

EMPTY_EXTRA = {"bio": "", "company": "", "blog": "", "followers": "",
               "phones": "", "employees": ""}


def main():
    countries = {}
    seen = set()

    # Profil zenginleştirme haritası (login -> profil satırı)
    profiles = {}
    for fp in sorted(GITHUB.glob("profiles_*.csv")):
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("login"):
                    profiles[r["login"]] = r

    # DAN çalışan sayısı haritası (source_url -> employees)
    employees = {}
    for fp in sorted(DAN.glob("dan_employees_*.csv")):
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("source_url") and r.get("employees"):
                    employees[r["source_url"]] = r["employees"]

    # 1) Freelancerlar (GitHub commit e-postaları)
    for fp in sorted(GITHUB.glob("freelancers_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                email = (r.get("email") or "").strip().lower()
                if not email or email in seen:
                    continue
                seen.add(email)
                p = profiles.get(r.get("login", ""), {})
                row = dict(EMPTY_EXTRA)
                row.update({
                    "email": email, "name": r.get("name", ""), "type": "freelancer",
                    "city": r.get("city", ""), "country": r.get("country", ""),
                    "website": "", "source": r.get("source", ""),
                    "bio": p.get("bio", ""), "company": p.get("company", ""),
                    "blog": p.get("blog", ""), "followers": p.get("followers", ""),
                })
                countries.setdefault(cc, []).append(row)

    # 2) Org'lardan doğrudan e-postası olanlar (yazılım evleri)
    for fp in sorted(GITHUB.glob("orgs_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                email = (r.get("email") or "").strip().lower()
                if not email or email in seen:
                    continue
                seen.add(email)
                row = dict(EMPTY_EXTRA)
                row.update({
                    "email": email, "name": r.get("name", ""),
                    "type": "software_house", "city": "",
                    "country": r.get("country", ""), "website": r.get("website", ""),
                    "source": r.get("source", ""),
                })
                countries.setdefault(cc, []).append(row)

    # 3) Site taramasından gelenler (ajanslar + site üzerinden bulunan yazılım evleri)
    for fp in sorted(EMAILS.glob("agencies_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                email = (r.get("email") or "").strip().lower()
                if not email or email in seen:
                    continue
                seen.add(email)
                src = r.get("source_url", "")
                row = dict(EMPTY_EXTRA)
                row.update({
                    "email": email, "name": r.get("name", ""),
                    "type": r.get("type", "agency"), "city": "",
                    "country": r.get("country", ""),
                    "website": r.get("website", ""),
                    "source": src, "phones": r.get("phones", ""),
                    "employees": employees.get(src, ""),
                })
                countries.setdefault(cc, []).append(row)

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
