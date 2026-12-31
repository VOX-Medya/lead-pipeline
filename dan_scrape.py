#!/usr/bin/env python3
"""
Digital Agency Network (DAN) ajans toplayıcı — Avrupa + Kuzey Amerika.

Şehir listeleme sayfalarından ajans profillerini toplar, her profilin adını
ve kendi web sitesini çıkarır, ülke ülke CSV yazar. Proxy gerektirmez.

Kullanım:
  python3 dan_scrape.py --locations berlin,madrid   # hızlı test
  python3 dan_scrape.py                             # tümü
"""
import argparse
import csv
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("LEAD_DATA_DIR") or (BASE / "data"))
DATA = DATA_ROOT / "dan"
DATA.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
}
TIMEOUT = 45
SLEEP = 3.0

# slug -> (şehir, ülke kodu, ülke adı)
LOCATIONS = {
    # --- Birleşik Krallık ---
    "london": ("London", "GB", "United Kingdom"),
    "manchester": ("Manchester", "GB", "United Kingdom"),
    "birmingham": ("Birmingham", "GB", "United Kingdom"),
    "bournemouth": ("Bournemouth", "GB", "United Kingdom"),
    "brighton": ("Brighton", "GB", "United Kingdom"),
    "leeds": ("Leeds", "GB", "United Kingdom"),
    "newcastle": ("Newcastle", "GB", "United Kingdom"),
    "nottingham": ("Nottingham", "GB", "United Kingdom"),
    "oxford": ("Oxford", "GB", "United Kingdom"),
    "sheffield": ("Sheffield", "GB", "United Kingdom"),
    # --- İrlanda ---
    "dublin": ("Dublin", "IE", "Ireland"),
    # --- Almanya ---
    "berlin": ("Berlin", "DE", "Germany"),
    "munich": ("Munich", "DE", "Germany"),
    "hamburg": ("Hamburg", "DE", "Germany"),
    # --- İspanya ---
    "barcelona": ("Barcelona", "ES", "Spain"),
    "madrid": ("Madrid", "ES", "Spain"),
    # --- Portekiz ---
    "lisbon": ("Lisbon", "PT", "Portugal"),
    # --- Polonya ---
    "warsaw": ("Warsaw", "PL", "Poland"),
    # --- Çekya ---
    "prague": ("Prague", "CZ", "Czechia"),
    # --- İsviçre ---
    "zurich": ("Zurich", "CH", "Switzerland"),
    # --- Belçika ---
    "brussels": ("Brussels", "BE", "Belgium"),
    # --- Norveç ---
    "oslo": ("Oslo", "NO", "Norway"),
    # --- Finlandiya ---
    "helsinki": ("Helsinki", "FI", "Finland"),
    # --- İsveç ---
    "stockholm": ("Stockholm", "SE", "Sweden"),
    # --- Danimarka ---
    "copenhagen": ("Copenhagen", "DK", "Denmark"),
    # --- Avusturya ---
    "vienna": ("Vienna", "AT", "Austria"),
    # --- Hollanda ---
    "amsterdam": ("Amsterdam", "NL", "Netherlands"),
    # --- İtalya ---
    "milan": ("Milan", "IT", "Italy"),
    # --- Fransa ---
    "paris": ("Paris", "FR", "France"),
    # --- ABD ---
    "new-york": ("New York", "US", "United States"),
    "los-angeles": ("Los Angeles", "US", "United States"),
    "san-francisco": ("San Francisco", "US", "United States"),
    "seattle": ("Seattle", "US", "United States"),
    "chicago": ("Chicago", "US", "United States"),
    "atlanta": ("Atlanta", "US", "United States"),
    "dallas": ("Dallas", "US", "United States"),
    "miami": ("Miami", "US", "United States"),
    "philadelphia": ("Philadelphia", "US", "United States"),
    "san-diego": ("San Diego", "US", "United States"),
    # --- Kanada ---
    "toronto": ("Toronto", "CA", "Canada"),
    "montreal": ("Montreal", "CA", "Canada"),
    "vancouver": ("Vancouver", "CA", "Canada"),
    "calgary": ("Calgary", "CA", "Canada"),
    "ottawa": ("Ottawa", "CA", "Canada"),
    "halifax": ("Halifax", "CA", "Canada"),
    "canada": ("", "CA", "Canada"),
    # --- Asya ---
    "bangkok": ("Bangkok", "TH", "Thailand"),
    "dubai": ("Dubai", "AE", "United Arab Emirates"),
    "hong-kong": ("Hong Kong", "HK", "Hong Kong"),
    "singapore": ("Singapore", "SG", "Singapore"),
    "tokyo": ("Tokyo", "JP", "Japan"),
    "mumbai": ("Mumbai", "IN", "India"),
    "new-delhi": ("New Delhi", "IN", "India"),
    "shanghai": ("Shanghai", "CN", "China"),
}

PROFILE_RE = re.compile(r'https://digitalagencynetwork\.com/agency/([a-z0-9-]+)/')
PAGE_RE = re.compile(r'/agencies/[a-z-]+/page/(\d+)/')
OG_TITLE_RE = re.compile(r'<meta property="og:title" content="([^"]*)"')
# Ajansın kendi sitesi: "Visit website" butonu (normal ve premium profillerde aynı sınıf)
BUTTON_RE = re.compile(
    r'<a href="(https?://[^"]+)"[^>]*class="[^"]*thb-post-agency-top-visit-agency',
    re.I)
EMP_RE = re.compile(r'([0-9]+-[0-9]+|[0-9]+\+)\s+Employees?')


def get(url):
    for attempt in (1, 2):
        time.sleep(SLEEP)
        try:
            r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
            if r.status_code == 200:
                return r.text
        except requests.RequestException as e:
            print(f"  istek hatası {url}: {e}", file=sys.stderr)
            time.sleep(5)
    return None


def clean_url(href):
    href = href.replace("&#038;", "&")
    return urllib.parse.urlsplit(href)._replace(query="", fragment="").geturl()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--locations", default="",
                    help="Virgülle ayrılmış slug listesi (varsayılan: tümü)")
    ap.add_argument("--max-profiles", type=int, default=0,
                    help="Konum başına profil sınırı (0 = sınırsız)")
    ap.add_argument("--max-locations", type=int, default=0,
                    help="Bu koşuda en fazla N konum işle (0 = sınırsız; bulut modu)")
    args = ap.parse_args()

    if args.locations:
        slugs = [s.strip() for s in args.locations.split(",") if s.strip()]
    else:
        slugs = list(LOCATIONS.keys())
    if args.max_locations:
        slugs = slugs[: args.max_locations]

    done_path = DATA / ".done_profiles"
    done = set(done_path.read_text().split()) if done_path.exists() else set()
    seen_sites = set()
    total = 0

    for slug in slugs:
        if slug not in LOCATIONS:
            print(f"bilinmeyen konum: {slug}", file=sys.stderr)
            continue
        city, cc, country = LOCATIONS[slug]

        profiles = []
        seen = set()
        pages = [1]
        page_i = 0
        while page_i < len(pages) and len(pages) <= 20:
            p = pages[page_i]
            page_i += 1
            url = f"https://digitalagencynetwork.com/agencies/{slug}/"
            if p > 1:
                url += f"page/{p}/"
            print(f"[{cc}] {slug} sayfa {p}...", flush=True)
            html = get(url)
            if not html:
                print(f"  sayfa alınamadı, atlanıyor: {slug}/{p}", file=sys.stderr)
                continue
            found = PROFILE_RE.findall(html)
            new = [f for f in found if f not in seen]
            if not new and p > 1:
                break
            seen.update(new)
            profiles.extend(new)
            if args.max_profiles and len(profiles) >= args.max_profiles:
                break
            for pg in PAGE_RE.findall(html):
                if int(pg) not in pages:
                    pages.append(int(pg))
            pages.sort()

        profiles = profiles[: args.max_profiles] if args.max_profiles else profiles
        print(f"[{cc}] {city or slug}: {len(profiles)} profil bulundu", flush=True)

        out_path = DATA / f"dan_agencies_{cc}.csv"
        emp_path = DATA / f"dan_employees_{cc}.csv"
        write_header = not out_path.exists() or out_path.stat().st_size == 0
        emp_wh = not emp_path.exists() or emp_path.stat().st_size == 0
        for slug_p in profiles:
            if slug_p in done:
                continue
            purl = f"https://digitalagencynetwork.com/agency/{slug_p}/"
            html = get(purl)
            if not html:
                mark_done(done_path, slug_p)
                done.add(slug_p)
                continue
            em = EMP_RE.search(html)
            if em:
                with open(emp_path, "a", newline="") as f:
                    w = csv.writer(f)
                    if emp_wh:
                        w.writerow(["source_url", "employees"])
                        emp_wh = False
                    w.writerow([purl, em.group(1)])
            m = OG_TITLE_RE.search(html)
            name = m.group(1).strip() if m else slug_p.replace("-", " ").title()
            site = ""
            bm = BUTTON_RE.search(html)
            if bm:
                site = clean_url(bm.group(1))
            dom = urllib.parse.urlsplit(site).netloc.lower()
            for s in ("hubs.ly", "bit.ly", "t.co", "goo.gl", "tinyurl.com",
                      "buff.ly", "rebrand.ly", "lnkd.in"):
                if dom == s or dom.endswith("." + s):
                    site = ""
                    break
            mark_done(done_path, slug_p)
            done.add(slug_p)
            if not site or site in seen_sites:
                continue
            seen_sites.add(site)
            total += 1
            with open(out_path, "a", newline="") as f:
                w = csv.writer(f)
                if write_header:
                    w.writerow(["name", "website", "country", "city", "type",
                                "source_url"])
                    write_header = False
                w.writerow([name, site, country, city, "agency", purl])
        print(f"[{cc}] {city or slug} bitti. Toplam: {total}", flush=True)

    print(f"BİTTİ. Toplam {total} ajans satırı.")


def mark_done(done_path, slug):
    with open(done_path, "a") as f:
        f.write(slug + "\n")


if __name__ == "__main__":
    main()
