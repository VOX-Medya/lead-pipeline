#!/usr/bin/env python3
"""Collect web agency names and website domains from archived Clutch.co pages
served by the Wayback Machine (web.archive.org). Uses only requests."""

import argparse
import csv
import os
import re
import sys
import time

import requests

SLUGS = {
    "de": ("de", "Germany"),
    "gb": ("uk", "United Kingdom"),
    "fr": ("fr", "France"),
    "nl": ("nl", "Netherlands"),
    "es": ("es", "Spain"),
    "it": ("it", "Italy"),
    "se": ("se", "Sweden"),
    "ch": ("ch", "Switzerland"),
    "at": ("at", "Austria"),
    "pl": ("pl", "Poland"),
    "pt": ("pt", "Portugal"),
    "ie": ("ie", "Ireland"),
    "dk": ("dk", "Denmark"),
    "fi": ("fi", "Finland"),
    "no": ("no", "Norway"),
    "be": ("be", "Belgium"),
    "cz": ("cz", "Czechia"),
    "ro": ("ro", "Romania"),
    "gr": ("gr", "Greece"),
    "us": ("us", "United States"),
    "ca": ("ca", "Canada"),
    "br": ("br", "Brazil"),
    "mx": ("mx", "Mexico"),
    "ar": ("ar", "Argentina"),
    "cl": ("cl", "Chile"),
    "co": ("co", "Colombia"),
    "pe": ("pe", "Peru"),
    "uy": ("uy", "Uruguay"),
    "cr": ("cr", "Costa Rica"),
}

DEFAULT_CATEGORIES = ["web-development", "custom-software-development", "web-design"]

PROXY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "proxy.env")


def load_proxy():
    """proxy.env'den proxy URL'si çözer.

    Kabul edilen formatlar:
      http://user:pass@host:port   (tam URL)
      host:port:user:pass          (Webshare liste formatı)
    """
    if not os.path.exists(PROXY_FILE):
        return None
    raw = open(PROXY_FILE).read().strip()
    if not raw:
        return None
    if raw.startswith("http"):
        return raw
    parts = raw.split(":")
    if len(parts) == 4:
        host, port, user, pw = parts
        return f"http://{user}:{pw}@{host}:{port}"
    print(f"warning: proxy.env formatı anlaşılamadı: {raw[:30]}...", file=sys.stderr)
    return None

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
}
TIMEOUT = 60

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "clutch")
DONE_FILE = os.path.join(DATA_DIR, ".done_profiles")

PROFILE_RE = re.compile(r'https://clutch\.co/profile/([a-z0-9-]+)')
OG_TITLE_RE = re.compile(r'<meta property="og:title" content="([^"]*)"')
TITLE_RE = re.compile(r'<title>(.*?)</title>', re.DOTALL | re.IGNORECASE)
WEBSITE_RE = re.compile(r'provider_website=([A-Za-z0-9.-]+)')


def load_done():
    done = set()
    if os.path.exists(DONE_FILE):
        with open(DONE_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    done.add(line)
    return done


def mark_done(slug):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(DONE_FILE, "a", encoding="utf-8") as f:
        f.write(slug + "\n")


def get_with_retry(url, sleep_s=10, proxies=None):
    """GET with politeness sleep and exponential backoff on 429.
    Returns (status, text) or (None, None) on network error."""
    time.sleep(sleep_s)
    for attempt in range(4):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT,
                                proxies=proxies)
        except Exception as e:
            print(f"warning: request failed for {url}: {e}", file=sys.stderr)
            return None, None
        if resp.status_code == 429 and attempt < 3:
            wait = 60 * (2 ** attempt)
            print(f"warning: 429 on {url}, sleeping {wait}s (attempt {attempt+1})",
                  file=sys.stderr)
            time.sleep(wait)
            continue
        return resp.status_code, resp.text
    return None, None


def extract_profiles(html):
    slugs = []
    seen = set()
    for m in PROFILE_RE.finditer(html):
        slug = m.group(1).split("#", 1)[0]
        slug = slug.strip()
        if not slug:
            continue
        if slug not in seen:
            seen.add(slug)
            slugs.append(slug)
    return slugs


def get_agency_name(html):
    m = OG_TITLE_RE.search(html)
    if m:
        name = m.group(1).strip()
        if name:
            return name
    m = TITLE_RE.search(html)
    if m:
        name = m.group(1).strip()
        # strip " - Clutch" or " | Clutch" suffix
        for suffix in (" - Clutch", " | Clutch"):
            if name.endswith(suffix):
                name = name[: -len(suffix)].strip()
                break
        name = re.sub(r'\s*(-|\|)\s*Clutch\s*$', '', name, flags=re.IGNORECASE).strip()
        if name:
            return name
    return ""


def get_website(html):
    m = WEBSITE_RE.search(html)
    if not m:
        return ""
    site = m.group(1).strip().rstrip(".")
    if not site:
        return ""
    if site.lower() == "clutch.co":
        return ""
    return site


def country_slug_for(code):
    code = code.lower()
    if code not in SLUGS:
        return None
    return SLUGS[code]


def main():
    parser = argparse.ArgumentParser(description="Collect agency names/domains from archived Clutch.co pages.")
    parser.add_argument("--countries", default="", help="Comma-separated country codes (default all)")
    parser.add_argument("--limit-profiles", type=int, default=40, help="Max profiles per country (default 40)")
    parser.add_argument("--categories", default=",".join(DEFAULT_CATEGORIES), help="Comma-separated categories")
    args = parser.parse_args()

    if args.countries.strip():
        codes = [c.strip().lower() for c in args.countries.split(",") if c.strip()]
    else:
        codes = list(SLUGS.keys())

    categories = [c.strip() for c in args.categories.split(",") if c.strip()]

    os.makedirs(DATA_DIR, exist_ok=True)
    done = load_done()
    proxy_url = load_proxy()
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None
    if proxies:
        print(f"proxy kullanılıyor: {proxy_url.split('@')[-1]}", flush=True)

    total_rows = 0
    total_skipped = 0

    for code in codes:
        info = country_slug_for(code)
        if info is None:
            print(f"warning: unknown country code '{code}', skipping", file=sys.stderr)
            continue
        slug, full_name = info
        country_slugs = []  # (profile_slug, category)
        seen_slugs = set()
        per_category = {}

        for cat in categories:
            if len(country_slugs) >= args.limit_profiles:
                break
            for page_number in (1, 2, 3):
                if len(country_slugs) >= args.limit_profiles:
                    break
                if page_number == 1:
                    url = f"https://web.archive.org/web/2024/https://clutch.co/{slug}/{cat}"
                else:
                    url = f"https://web.archive.org/web/2024/https://clutch.co/{slug}/{cat}?page={page_number}"
                try:
                    status, text = get_with_retry(url, proxies=proxies)
                except Exception as e:
                    print(f"warning: page fetch failed for {url}: {e}", file=sys.stderr)
                    status, text = None, None
                if status != 200 or text is None:
                    print(f"warning: non-200 (status={status}) for {url}, breaking pagination for category '{cat}'", file=sys.stderr)
                    break
                slugs = extract_profiles(text)
                new_slugs = [s for s in slugs if s not in seen_slugs]
                if not new_slugs:
                    break
                for s in new_slugs:
                    seen_slugs.add(s)
                    per_category[s] = cat
                    country_slugs.append(s)
                    if len(country_slugs) >= args.limit_profiles:
                        break

        # write CSV for this country
        csv_path = os.path.join(DATA_DIR, f"clutch_agencies_{code.upper()}.csv")
        # remove prior rows for this country? Spec: append rows; we skip done slugs, so no dups.
        out_rows = []
        for slug_prof in country_slugs:
            if slug_prof in done:
                total_skipped += 1
                continue
            cat = per_category.get(slug_prof, categories[0] if categories else "")
            url = f"https://web.archive.org/web/2024/https://clutch.co/profile/{slug_prof}"
            try:
                status, text = get_with_retry(url, proxies=proxies)
            except Exception as e:
                print(f"warning: profile fetch failed for {url}: {e}", file=sys.stderr)
                status, text = None, None
            if status != 200 or text is None:
                print(f"warning: profile {slug_prof} not 200 (status={status}), skipping", file=sys.stderr)
                total_skipped += 1
                mark_done(slug_prof)
                done.add(slug_prof)
                continue
            name = get_agency_name(text)
            website = get_website(text)
            if not website:
                print(f"warning: profile {slug_prof} has empty website, skipping row", file=sys.stderr)
                total_skipped += 1
                mark_done(slug_prof)
                done.add(slug_prof)
                continue
            out_rows.append({
                "name": name,
                "website": website,
                "country": full_name,
                "category": cat,
                "source_url": f"https://clutch.co/profile/{slug_prof}",
            })
            mark_done(slug_prof)
            done.add(slug_prof)
            total_rows += 1

        if out_rows:
            write_header = not os.path.exists(csv_path)
            with open(csv_path, "a", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["name", "website", "country", "category", "source_url"])
                if write_header:
                    writer.writeheader()
                writer.writerows(out_rows)

    print(f"BİTTİ: {total_rows} agency rows, {total_skipped} skipped")


if __name__ == "__main__":
    main()