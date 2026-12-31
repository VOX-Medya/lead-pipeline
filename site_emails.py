#!/usr/bin/env python3
"""
Ajans web sitelerinden e-posta toplayıcı.

data/clutch/clutch_agencies_*.csv girdilerini okur (name, website, country,
category, source_url), her ajansın ana sayfası + iletişim sayfalarını çeker,
e-postaları çıkarır, MX kaydı ile doğrular ve ülke ülke CSV yazar.

Kullanım:
  python3 site_emails.py --max-agencies 20          # hızlı test
  python3 site_emails.py                            # tümünü işle
"""
import argparse
import csv
import html
import os
import re
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("LEAD_DATA_DIR") or (BASE / "data"))
CLUTCH_DIR = DATA_ROOT / "clutch"
ORGS_DIR = DATA_ROOT / "github"
DAN_DIR = DATA_ROOT / "dan"
OUT_DIR = DATA_ROOT / "emails"
OUT_DIR.mkdir(parents=True, exist_ok=True)

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\+?[\d][\d ()\-./]{6,17}[\d]")
FREE_MAIL = ("gmail.com", "outlook.com", "yahoo.com", "hotmail.com", "icloud.com",
             "proton.me", "protonmail.com", "mail.com", "gmx.de", "gmx.net",
             "gmx.com", "web.de", "aol.com", "yandex.com", "live.com", "msn.com")
JUNK_PARTS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js",
              "@2x", "example.com", "domain.com", "email.com", "sentry.io",
              "wixpress.com", "yourdomain", "@site.com", "no-reply", "noreply")

_mx_cache = {}
_mx_lock = threading.Lock()
_dig_ok = True


def mx_ok(domain):
    """MX kaydı var mı? (dig ile, sonuçlar önbellekte)"""
    global _dig_ok
    domain = domain.lower()
    with _mx_lock:
        if domain in _mx_cache:
            return _mx_cache[domain]
    if not _dig_ok:
        return True
    try:
        r = subprocess.run(["dig", "+short", "+time=3", "+tries=1", "MX", domain],
                           capture_output=True, text=True, timeout=8)
        ok = bool(r.stdout.strip())
    except Exception:
        _dig_ok = False  # dig yoksa veri kaybetme, kabul et
        ok = True
    with _mx_lock:
        _mx_cache[domain] = ok
    return ok


def clean_website(raw):
    raw = (raw or "").strip().lower()
    raw = raw.replace("https://", "").replace("http://", "").replace("www.", "")
    raw = raw.split("/")[0].split("?")[0].split("#")[0]
    raw = raw.strip(".")
    return raw


def extract_emails(html_text):
    """HTML'den e-posta çıkarır (script/style temizlenir, entity'ler çözülür)."""
    text = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", html_text,
                  flags=re.S | re.I)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = html.unescape(text)
    found = set()
    for m in EMAIL_RE.finditer(text):
        e = m.group(0).lower().rstrip(".")
        if not any(j in e for j in JUNK_PARTS):
            found.add(e)
    # mailto: linkleri de (JS arkasında kalsa bile href içinde görünür)
    for m in re.finditer(r"mailto:([^\"'>\s]+)", text, flags=re.I):
        e = m.group(1).split("?")[0].lower()
        if EMAIL_RE.fullmatch(e) and not any(j in e for j in JUNK_PARTS):
            found.add(e)
    return found


def page_paths(domain):
    return [
        f"https://www.{domain}/",
        f"https://{domain}/",
        f"https://www.{domain}/contact",
        f"https://{domain}/contact",
        f"https://{domain}/contact-us",
        f"https://{domain}/kontakt",
        f"https://{domain}/about",
        f"https://{domain}/about-us",
    ]


def fetch_url(session, url):
    for attempt in (1, 2):
        try:
            r = session.get(url, timeout=15, allow_redirects=True)
            if r.status_code == 200 and "text" in r.headers.get(
                    "content-type", "text"):
                return r.text
        except requests.RequestException:
            pass
    return None


def extract_phones(html_text):
    """HTML'den telefon numarası kalıpları çıkarır (gürültüyü filtreler)."""
    text = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", html_text,
                  flags=re.S | re.I)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = html.unescape(text)
    found = set()
    for m in PHONE_RE.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if 8 <= len(digits) <= 15 and digits[0] != "0" * 4:
            found.add(m.group(0).strip().strip(".-"))
    return sorted(found)[:2]


def process_agency(session, row):
    """Tek ajans: siteleri tara, e-posta bul, doğrula."""
    domain = clean_website(row["website"])
    if not domain or "." not in domain:
        return None
    emails, phones, seen_content = set(), set(), set()
    for url in page_paths(domain):
        try:
            content = fetch_url(session, url)
        except Exception:
            content = None
        if not content:
            continue
        if content in seen_content:  # aynı sayfa farklı URL'de
            continue
        seen_content.add(content)
        emails.update(extract_emails(content))
        phones.update(extract_phones(content))
        if len(emails) >= 6:  # yeterli, dur
            break
    if not emails:
        return None

    def rank(e):
        d = e.split("@")[1]
        if d == domain or d.endswith("." + domain):
            return 0
        if d in FREE_MAIL:
            return 2
        return 1

    ranked = sorted(emails, key=rank)
    # Aynı domain'den e-posta varsa sadece onları al (üçüncü taraf gürültüsünü at)
    same_domain = [e for e in ranked if rank(e) == 0]
    candidates = same_domain if same_domain else ranked
    verified = [e for e in candidates if mx_ok(e.split("@")[1])][:3]
    if not verified and same_domain:
        verified = [e for e in ranked if mx_ok(e.split("@")[1])][:3]
    if not verified:
        return None
    return {"email": verified[0], "emails": verified,
            "name": row.get("name", ""), "website": domain,
            "country": row.get("country", ""), "city": row.get("city", ""),
            "type": row.get("type", "agency"),
            "source_url": row.get("source_url", ""),
            "phones": "|".join(phones)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-agencies", type=int, default=0,
                    help="Sadece ilk N ajansı işle (0 = hepsi)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--csv", help="Tek girdi CSV (Actions modu): "
                    "name,website,country,type,source_url")
    ap.add_argument("--out", help="Çıktı CSV yolu (--csv ile zorunlu)")
    args = ap.parse_args()

    if args.csv and not args.out:
        sys.exit("--csv modunda --out zorunlu")
    if args.csv and not Path(args.csv).exists():
        print(f"girdi yok: {args.csv}, atlanıyor")
        return

    if args.csv:
        input_files = [Path(args.csv)]
        cc_fixed = Path(args.out).stem.rsplit("_", 1)[-1]
    else:
        input_files = sorted(CLUTCH_DIR.glob("clutch_agencies_*.csv"))
        input_files += sorted(ORGS_DIR.glob("orgs_*.csv"))
        input_files += sorted(DAN_DIR.glob("dan_agencies_*.csv"))
        cc_fixed = None
        if not input_files:
            print("Girdi yok: önce clutch_wayback.py, github_orgs.py veya dan_scrape.py çalıştırın.")
            return

    done_path = OUT_DIR / ".done_domains"
    done = set(done_path.read_text().split()) if done_path.exists() else set()
    seen_emails = set()

    rows = []  # (cc, row)
    for fp in input_files:
        is_org = fp.name.startswith("orgs_")
        cc = cc_fixed or fp.stem.rsplit("_", 1)[-1]
        with open(fp, newline="") as f:
            for row in csv.DictReader(f):
                d = clean_website(row.get("website", ""))
                if d and d not in done:
                    if not row.get("type"):
                        if is_org:
                            row["type"] = "software_house"
                            row["source_url"] = row.get("source", "")
                        else:
                            row["type"] = "agency"
                    rows.append((cc, row))
    if args.max_agencies:
        rows = rows[: args.max_agencies]

    print(f"{len(rows)} ajans işlenecek ({args.workers} işçi)...", flush=True)
    session = requests.Session()
    session.headers.update(HEADERS)

    found_total = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(process_agency, session, row): (cc, row)
                   for cc, row in rows}
        for i, fut in enumerate(as_completed(futures), 1):
            cc, row = futures[fut]
            domain = clean_website(row["website"])
            try:
                res = fut.result()
            except Exception as e:
                print(f"  hata {domain}: {e}", flush=True)
                res = None
            with open(done_path, "a") as f:
                f.write(domain + "\n")
            done.add(domain)
            if res and res["emails"]:
                out = Path(args.out) if args.out else (OUT_DIR / f"agencies_{cc}.csv")
                write_header = not out.exists() or out.stat().st_size == 0
                with open(out, "a", newline="") as f:
                    w = csv.writer(f)
                    if write_header:
                        w.writerow(["email", "emails", "name", "website", "city",
                                    "country", "type", "source_url", "phones"])
                    for e in res["emails"]:
                        if e in seen_emails:
                            continue
                        seen_emails.add(e)
                        found_total += 1
                        w.writerow([e, "|".join(res["emails"]), res["name"],
                                    domain, res.get("city", ""), res["country"],
                                    res["type"], res["source_url"],
                                    res.get("phones", "")])
            if i % 25 == 0:
                print(f"  {i}/{len(rows)} işlendi, e-posta: {found_total}",
                      flush=True)

    print(f"BİTTİ. Toplam benzersiz e-posta: {found_total}")


if __name__ == "__main__":
    main()
