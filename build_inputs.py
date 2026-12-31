#!/usr/bin/env python3
"""
Yerel verilerden Actions girdi dosyaları üretir (e-postasız!).

data/github/orgs_*.csv ve data/clutch/clutch_agencies_*.csv okur;
inputs/sites/{CC}.csv yazar: name,website,country,type,source_url.
E-posta sütunu bilinçli olarak ÇIKARILMAZ değil, hiç kopyalanmaz.
"""
import csv
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("LEAD_DATA_DIR") or (BASE / "data"))
GITHUB = DATA_ROOT / "github"
CLUTCH = DATA_ROOT / "clutch"
DAN = DATA_ROOT / "dan"
OUT = BASE / "inputs" / "sites"
OUT.mkdir(parents=True, exist_ok=True)

HEADER = ["name", "website", "country", "city", "type", "source_url"]


def clean_website(raw):
    raw = (raw or "").strip().lower().replace("https://", "").replace("http://", "")
    raw = raw.replace("www.", "").split("/")[0].split("?")[0].strip(".")
    return raw


def main():
    seen = set()
    # Daha önce taranmış siteleri atla (hem .done_domains hem çıktı CS'leri)
    emails_dir = DATA_ROOT / "emails"
    done_domains = emails_dir / ".done_domains"
    if done_domains.exists():
        seen.update(done_domains.read_text().split())
    for fp in sorted(emails_dir.glob("agencies_*.csv")):
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                w = clean_website(r.get("website", ""))
                if w:
                    seen.add(w)

    per_cc = {}
    for fp in sorted(GITHUB.glob("orgs_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                w = clean_website(r.get("website", ""))
                if not w or w in seen:
                    continue
                seen.add(w)
                per_cc.setdefault(cc, []).append([
                    r.get("name", ""), w, r.get("country", ""), "",
                    "software_house", r.get("source", ""),
                ])
    for fp in sorted(CLUTCH.glob("clutch_agencies_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                w = clean_website(r.get("website", ""))
                if not w or w in seen:
                    continue
                seen.add(w)
                per_cc.setdefault(cc, []).append([
                    r.get("name", ""), w, r.get("country", ""), "",
                    "agency", r.get("source_url", ""),
                ])
    for fp in sorted(DAN.glob("dan_agencies_*.csv")):
        cc = fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for r in csv.DictReader(f):
                w = clean_website(r.get("website", ""))
                if not w or w in seen:
                    continue
                seen.add(w)
                per_cc.setdefault(cc, []).append([
                    r.get("name", ""), w, r.get("country", ""),
                    r.get("city", ""), "agency", r.get("source_url", ""),
                ])
    for cc, rows in sorted(per_cc.items()):
        with open(OUT / f"{cc}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            w.writerows(rows)
        print(f"{cc}: {len(rows)} site")
    print(f"BİTTİ. {len(per_cc)} ülke, {sum(len(v) for v in per_cc.values())} site.")


if __name__ == "__main__":
    main()
