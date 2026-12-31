#!/usr/bin/env python3
"""
Tüm kaynakları ülke ülke tek şemada birleştirir.

Girdiler:
  data/github/freelancers_CC.csv   (email,name,login,city,country,source)
  data/github/profiles_CC.csv      (login,name,bio,company,blog,followers,...)
  data/github/locations_CC.csv     (login,location)
  data/github/orgs_CC.csv          (name,login,email,website,country,type,source)
  data/github/org_locations_CC.csv (login,location)
  data/emails/agencies_CC.csv      (email,emails,name,website,city,country,type,
                                    source_url,phones)
  data/dan/dan_employees_CC.csv    (source_url,employees)

Çıktı: data/final/{CC}.csv
  email,name,type,city,state,country,location,website,source,bio,company,
  blog,followers,phones,employees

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

HEADER = ["email", "name", "type", "city", "state", "country", "location",
          "website", "source", "bio", "company", "blog", "followers",
          "phones", "employees"]

EMPTY_EXTRA = {"state": "", "location": "", "bio": "", "company": "", "blog": "",
               "followers": "", "phones": "", "employees": ""}

# Eyalet ayrıştırmada ülke adlarıyla karışmasın diye bilinen ülke adları
COUNTRY_NAMES = {
    "germany", "united kingdom", "uk", "england", "scotland", "wales",
    "france", "netherlands", "the netherlands", "spain", "italy", "sweden",
    "switzerland", "austria", "poland", "portugal", "ireland", "denmark",
    "finland", "norway", "belgium", "czechia", "czech republic", "romania",
    "greece", "hungary", "lithuania", "estonia", "latvia", "slovenia",
    "slovakia", "croatia", "serbia", "bulgaria", "ukraine", "usa", "us",
    "united states", "united states of america", "canada", "brazil", "mexico",
    "argentina", "chile", "colombia", "peru", "uruguay", "costa rica",
    "india", "bharat", "singapore", "hong kong", "uae", "united arab emirates",
    "dubai", "israel", "pakistan", "philippines", "vietnam", "indonesia",
    "malaysia", "thailand", "japan", "south korea", "korea", "taiwan",
    "bangladesh", "saudi arabia", "qatar", "kuwait", "sri lanka", "china",
    "australia", "new zealand", "turkey", "türkiye", "russia", "south africa",
}


def parse_state(raw):
    """Serbest metin konumdan eyalet çıkarmaya çalışır.

    "Pune, Maharashtra, India" -> "Maharashtra"
    "Berlin, Germany"          -> "" (ikinci kısım ülke adı)
    """
    if not raw:
        return ""
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if len(parts) >= 3:
        cand = parts[-2]
        return "" if cand.lower() in COUNTRY_NAMES else cand[:60]
    if len(parts) == 2:
        cand = parts[-1]
        return "" if cand.lower() in COUNTRY_NAMES else cand[:60]
    return ""


def main():
    countries = {}
    seen = set()

    # Profil zenginleştirme haritaları
    profiles = {}
    for fp in sorted(GITHUB.glob("profiles_*.csv")):
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("login"):
                    profiles[r["login"]] = r
    freelancer_loc = {}
    for fp in sorted(GITHUB.glob("locations_*.csv")):
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("login"):
                    freelancer_loc[r["login"]] = r.get("location", "")
    org_loc = {}
    for fp in sorted(GITHUB.glob("org_locations_*.csv")):
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("login"):
                    org_loc[r["login"]] = r.get("location", "")

    # DAN çalışan sayısı haritası
    employees = {}
    for fp in sorted(DAN.glob("dan_employees_*.csv")):
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("source_url") and r.get("employees"):
                    employees[r["source_url"]] = r["employees"]

    # 1) Freelancerlar
    for fp in sorted(GITHUB.glob("freelancers_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                email = (r.get("email") or "").strip().lower()
                if not email or email in seen:
                    continue
                seen.add(email)
                p = profiles.get(r.get("login", ""), {})
                loc = freelancer_loc.get(r.get("login", ""), "")
                row = dict(EMPTY_EXTRA)
                row.update({
                    "email": email, "name": r.get("name", ""), "type": "freelancer",
                    "city": r.get("city", ""), "state": parse_state(loc),
                    "country": r.get("country", ""), "location": loc,
                    "website": "", "source": r.get("source", ""),
                    "bio": p.get("bio", ""), "company": p.get("company", ""),
                    "blog": p.get("blog", ""), "followers": p.get("followers", ""),
                })
                countries.setdefault(cc, []).append(row)

    # 2) Yazılım evleri (org)
    for fp in sorted(GITHUB.glob("orgs_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                email = (r.get("email") or "").strip().lower()
                if not email or email in seen:
                    continue
                seen.add(email)
                loc = org_loc.get(r.get("login", ""), "")
                row = dict(EMPTY_EXTRA)
                row.update({
                    "email": email, "name": r.get("name", ""),
                    "type": "software_house", "city": "",
                    "state": parse_state(loc),
                    "country": r.get("country", ""), "location": loc,
                    "website": r.get("website", ""),
                    "source": r.get("source", ""),
                })
                countries.setdefault(cc, []).append(row)

    # 3) Site taraması (ajanslar + yazılım evleri)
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
                    "type": r.get("type", "agency"), "city": r.get("city", ""),
                    "state": "",
                    "country": r.get("country", ""),
                    "location": "",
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
