#!/usr/bin/env python3
"""
GitHub org (yazılım evi) toplayıcı — Avrupa + Amerika, Türkiye hariç.

Şehir ve ülke adlarıyla `type:org` araması yapar, her kuruluşun profilinden
ad, e-posta ve web sitesi alır. Ülke ülke CSV yazar.

Kullanım:
  python3 github_orgs.py --city Berlin --limit 10     # hızlı test
  python3 github_orgs.py --limit 100                   # tümü
"""
import argparse
import csv
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("LEAD_DATA_DIR") or (BASE / "data"))
DATA = DATA_ROOT / "github"
DATA.mkdir(parents=True, exist_ok=True)

API = "https://api.github.com"
HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}

# (ülke kodu, ülke adı, şehirler) — freelance toplayıcıyla aynı pazar seti
COUNTRIES = {
    "DE": ["Germany", ["Berlin", "Munich", "Hamburg", "Frankfurt", "Cologne"]],
    "GB": ["United Kingdom", ["London", "Manchester", "Birmingham", "Edinburgh", "Bristol"]],
    "FR": ["France", ["Paris", "Lyon", "Toulouse", "Bordeaux", "Lille"]],
    "NL": ["Netherlands", ["Amsterdam", "Rotterdam", "Utrecht", "Eindhoven"]],
    "ES": ["Spain", ["Madrid", "Barcelona", "Valencia", "Seville", "Malaga"]],
    "IT": ["Italy", ["Milan", "Rome", "Turin", "Bologna", "Naples"]],
    "SE": ["Sweden", ["Stockholm", "Gothenburg", "Malmo"]],
    "CH": ["Switzerland", ["Zurich", "Geneva", "Basel"]],
    "AT": ["Austria", ["Vienna", "Graz", "Linz"]],
    "PL": ["Poland", ["Warsaw", "Krakow", "Wroclaw", "Gdansk", "Poznan"]],
    "PT": ["Portugal", ["Lisbon", "Porto", "Braga"]],
    "IE": ["Ireland", ["Dublin", "Cork", "Galway"]],
    "DK": ["Denmark", ["Copenhagen", "Aarhus"]],
    "FI": ["Finland", ["Helsinki", "Tampere"]],
    "NO": ["Norway", ["Oslo", "Bergen"]],
    "BE": ["Belgium", ["Brussels", "Antwerp", "Ghent"]],
    "CZ": ["Czechia", ["Prague", "Brno"]],
    "RO": ["Romania", ["Bucharest", "Cluj-Napoca", "Timisoara"]],
    "GR": ["Greece", ["Athens", "Thessaloniki"]],
    "HU": ["Hungary", ["Budapest"]],
    "LT": ["Lithuania", ["Vilnius"]],
    "EE": ["Estonia", ["Tallinn"]],
    "LV": ["Latvia", ["Riga"]],
    "SI": ["Slovenia", ["Ljubljana"]],
    "SK": ["Slovakia", ["Bratislava"]],
    "HR": ["Croatia", ["Zagreb"]],
    "RS": ["Serbia", ["Belgrade"]],
    "BG": ["Bulgaria", ["Sofia"]],
    "UA": ["Ukraine", ["Kyiv", "Lviv", "Kharkiv"]],
    "US": ["United States", ["New York", "San Francisco", "Los Angeles", "Seattle",
                             "Austin", "Boston", "Chicago", "Denver", "Miami",
                             "Portland", "San Diego", "Atlanta", "Dallas",
                             "Philadelphia", "Salt Lake City"]],
    "CA": ["Canada", ["Toronto", "Vancouver", "Montreal", "Calgary", "Ottawa",
                      "Quebec City"]],
    "BR": ["Brazil", ["Sao Paulo", "Rio de Janeiro", "Belo Horizonte", "Curitiba",
                      "Porto Alegre", "Florianopolis", "Recife"]],
    "MX": ["Mexico", ["Mexico City", "Guadalajara", "Monterrey"]],
    "AR": ["Argentina", ["Buenos Aires", "Cordoba", "Rosario"]],
    "CL": ["Chile", ["Santiago", "Valparaiso"]],
    "CO": ["Colombia", ["Bogota", "Medellin", "Cali"]],
    "PE": ["Peru", ["Lima"]],
    "UY": ["Uruguay", ["Montevideo"]],
    "CR": ["Costa Rica", ["San Jose"]],
    # --- Asya (Çin anakarası hariç) ---
    "SG": ["Singapore", ["Singapore"]],
    "HK": ["Hong Kong", ["Hong Kong"]],
    "AE": ["United Arab Emirates", ["Dubai", "Abu Dhabi"]],
    "IL": ["Israel", ["Tel Aviv", "Jerusalem", "Haifa"]],
    "PK": ["Pakistan", ["Lahore", "Karachi", "Islamabad"]],
    "PH": ["Philippines", ["Manila", "Cebu", "Davao City"]],
    "VN": ["Vietnam", ["Ho Chi Minh City", "Hanoi", "Da Nang"]],
    "ID": ["Indonesia", ["Jakarta", "Bandung", "Yogyakarta"]],
    "MY": ["Malaysia", ["Kuala Lumpur", "Penang"]],
    "TH": ["Thailand", ["Bangkok", "Chiang Mai"]],
    "JP": ["Japan", ["Tokyo", "Osaka", "Kyoto", "Fukuoka"]],
    "KR": ["South Korea", ["Seoul", "Busan", "Incheon"]],
    "TW": ["Taiwan", ["Taipei", "Taichung", "Hsinchu"]],
    "BD": ["Bangladesh", ["Dhaka", "Chittagong"]],
    "SA": ["Saudi Arabia", ["Riyadh", "Jeddah"]],
    "QA": ["Qatar", ["Doha"]],
    "KW": ["Kuwait", ["Kuwait City"]],
    "LK": ["Sri Lanka", ["Colombo"]],
    # --- HİNDİSTAN (Asya'nın sonunda) ---
    "IN": ["India", ["Bangalore", "Mumbai", "Delhi", "Hyderabad", "Chennai",
                     "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Lucknow",
                     "Kochi", "Indore", "Coimbatore", "Chandigarh", "Gurgaon",
                     "Noida", "Surat", "Nagpur"]],
    # --- AFRİKA (en son) ---
    "ZA": ["South Africa", ["Johannesburg", "Cape Town", "Durban", "Pretoria"]],
    "NG": ["Nigeria", ["Lagos", "Abuja", "Port Harcourt", "Ibadan"]],
    "KE": ["Kenya", ["Nairobi", "Mombasa"]],
    "EG": ["Egypt", ["Cairo", "Alexandria", "Giza"]],
    "MA": ["Morocco", ["Casablanca", "Rabat", "Marrakech"]],
    "GH": ["Ghana", ["Accra", "Kumasi"]],
    "TN": ["Tunisia", ["Tunis"]],
    "DZ": ["Algeria", ["Algiers", "Oran"]],
    "ET": ["Ethiopia", ["Addis Ababa"]],
    "TZ": ["Tanzania", ["Dar es Salaam"]],
    "UG": ["Uganda", ["Kampala"]],
    "RW": ["Rwanda", ["Kigali"]],
    "SN": ["Senegal", ["Dakar"]],
    "CI": ["Ivory Coast", ["Abidjan"]],
    "CM": ["Cameroon", ["Douala", "Yaounde"]],
    "MU": ["Mauritius", ["Port Louis"]],
    "BW": ["Botswana", ["Gaborone"]],
    "ZW": ["Zimbabwe", ["Harare"]],
}

# Dalga 3: ek şehirler
NEW_CITIES = {
    "DE": ["Stuttgart", "Dusseldorf", "Leipzig", "Dresden", "Nuremberg",
           "Hannover", "Bonn", "Karlsruhe", "Mannheim"],
    "GB": ["Leeds", "Glasgow", "Liverpool", "Cambridge", "Oxford", "Cardiff",
           "Belfast", "Newcastle", "Sheffield", "Brighton"],
    "FR": ["Marseille", "Nice", "Nantes", "Strasbourg", "Montpellier",
           "Rennes", "Grenoble", "Toulon", "Dijon"],
    "NL": ["The Hague", "Groningen", "Leiden", "Delft", "Tilburg", "Nijmegen"],
    "ES": ["Zaragoza", "Bilbao", "Alicante", "Murcia", "Granada", "Palma",
           "Vigo", "Gijon"],
    "IT": ["Venice", "Verona", "Padua", "Genoa", "Bari", "Catania", "Palermo",
           "Trieste", "Parma", "Modena"],
    "SE": ["Uppsala", "Linkoping", "Vasteras", "Orebro"],
    "CH": ["Lausanne", "Bern", "Lugano", "Lucerne"],
    "AT": ["Salzburg", "Innsbruck", "Klagenfurt"],
    "PL": ["Lodz", "Lublin", "Katowice", "Bydgoszcz", "Szczecin", "Bialystok"],
    "PT": ["Coimbra", "Aveiro", "Funchal", "Faro"],
    "IE": ["Limerick", "Waterford"],
    "DK": ["Odense", "Aalborg"],
    "FI": ["Turku", "Oulu", "Jyvaskyla"],
    "NO": ["Trondheim", "Stavanger", "Tromso"],
    "BE": ["Liege", "Charleroi", "Leuven", "Namur"],
    "CZ": ["Ostrava", "Olomouc", "Plzen"],
    "RO": ["Iasi", "Brasov", "Sibiu", "Oradea", "Constanta"],
    "GR": ["Patras", "Heraklion", "Larissa"],
    "HU": ["Debrecen", "Szeged"],
    "LT": ["Kaunas", "Klaipeda"],
    "EE": ["Tartu"],
    "LV": ["Daugavpils"],
    "SK": ["Kosice", "Nitra"],
    "HR": ["Split", "Rijeka", "Osijek"],
    "RS": ["Novi Sad", "Nis", "Kragujevac"],
    "BG": ["Plovdiv", "Varna", "Burgas"],
    "UA": ["Odesa", "Dnipro", "Vinnytsia", "Zaporizhzhia", "Mykolaiv"],
    "US": ["Phoenix", "San Antonio", "San Jose", "Jacksonville", "Columbus",
           "Charlotte", "Indianapolis", "Washington", "Nashville", "Detroit",
           "Minneapolis", "St. Louis", "Tampa", "Pittsburgh", "Sacramento",
           "Baltimore", "Cleveland", "Kansas City", "Las Vegas", "Cincinnati",
           "Raleigh", "Milwaukee", "Orlando", "Madison", "Honolulu"],
    "CA": ["Winnipeg", "Edmonton", "Hamilton", "Kitchener", "Victoria",
           "Saskatoon", "London Ontario", "Mississauga"],
    "BR": ["Brasilia", "Fortaleza", "Salvador", "Manaus", "Goiania",
           "Campinas", "Vitoria", "Natal", "Joao Pessoa", "Belem"],
    "MX": ["Puebla", "Queretaro", "Merida", "Tijuana", "Leon"],
    "AR": ["Mendoza", "La Plata", "Mar del Plata", "Salta"],
    "CL": ["Concepcion", "Antofagasta", "Temuco"],
    "CO": ["Barranquilla", "Cartagena", "Bucaramanga", "Pereira"],
    "PE": ["Arequipa", "Trujillo", "Cusco"],
}

MIN_INTERVAL = 2.2
_last_req = 0.0

CSV_HEADER = ["name", "login", "email", "website", "country", "type", "source"]


def gh_token() -> str:
    env = os.environ.get("GH_PAT")
    if env:
        return env.strip()
    tok = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
    if tok.returncode != 0 or not tok.stdout.strip():
        sys.exit("GH_PAT ortam değişkeni veya `gh auth login` gerekli.")
    return tok.stdout.strip()


def api_get(session, url, params=None, retries=5):
    global _last_req
    wait = _last_req + MIN_INTERVAL - time.time()
    if wait > 0:
        time.sleep(wait)
    r = None
    for attempt in range(retries):
        _last_req = time.time()
        try:
            r = session.get(url, params=params, timeout=45)
        except requests.RequestException as e:
            sleep = 15 * (2 ** attempt)
            print(f"  bağlantı hatası ({e.__class__.__name__}), {sleep}s...", flush=True)
            time.sleep(sleep)
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (403, 429):
            reset = int(r.headers.get("X-RateLimit-Reset", time.time() + 60))
            sleep = max(reset - time.time() + 2, 30)
            print(f"  rate-limit, {sleep:.0f}s bekleniyor...", flush=True)
            time.sleep(sleep)
            continue
        if r.status_code == 422:
            return None
        time.sleep(2 ** attempt)
    print(f"  HATA {r.status_code if r is not None else 'bağlantı'}: {url}", flush=True)
    return None


def search_orgs(session, location, limit):
    q = f'location:"{location}" type:org' if " " in location else \
        f"location:{location} type:org"
    orgs, page = [], 1
    while len(orgs) < limit and page <= 34:
        params = {"q": q, "per_page": 100, "page": page,
                  "sort": "followers", "order": "desc"}
        data = api_get(session, f"{API}/search/users", params)
        if data is None:
            break
        items = data.get("items", [])
        if not items:
            break
        orgs.extend(items)
        page += 1
    return orgs[:limit]


def org_details(session, login):
    data = api_get(session, f"{API}/users/{login}")
    if not data or data.get("type") != "Organization":
        return None
    email = (data.get("email") or "").strip().lower()
    if "noreply.github.com" in email or " " in email:
        email = ""
    blog = (data.get("blog") or "").strip()
    if blog and not blog.startswith("http"):
        blog = "https://" + blog
    return {
        "name": data.get("name") or login,
        "login": login,
        "email": email,
        "website": blog,
        "location": (data.get("location") or "").strip()[:120],
        "source": f"https://github.com/{login}",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--city", help="Sadece tek şehir işle")
    ap.add_argument("--limit", type=int, default=100, help="Şehir başına org")
    ap.add_argument("--country-limit", type=int, default=150,
                    help="Ülke adı sorgusu başına org")
    ap.add_argument("--max-cities", type=int, default=0,
                    help="Bu koşuda en fazla N sorgu işle (0 = sınırsız; bulut modu)")
    args = ap.parse_args()

    token = gh_token()
    session = requests.Session()
    session.headers.update(HEADERS)
    session.headers["Authorization"] = f"Bearer {token}"

    done_path = DATA / ".done_orgs"
    done = set(done_path.read_text().split()) if done_path.exists() else set()

    # şehir sorguları + ülke adı sorguları
    targets = []  # (cc, konum metni, limit)
    for cc, (country, cities) in COUNTRIES.items():
        if args.city:
            if args.city in cities:
                targets.append((cc, args.city, args.limit))
            continue
        for city in cities + NEW_CITIES.get(cc, []):
            targets.append((cc, city, args.limit))
        targets.append((cc, country, args.country_limit))
    if args.max_cities:
        targets = targets[: args.max_cities]

    total_rows = 0
    for cc, loc, limit in targets:
        print(f"[{cc}] {loc}: org aranıyor (limit {limit})...", flush=True)
        try:
            orgs = search_orgs(session, loc, limit)
        except Exception as e:
            print(f"  arama hatası: {e}", flush=True)
            continue
        new = [o for o in orgs if o["login"] not in done]
        print(f"[{cc}] {loc}: {len(orgs)} org bulundu, işlenecek {len(new)}", flush=True)

        out_path = DATA / f"orgs_{cc}.csv"
        orgloc_path = DATA / f"org_locations_{cc}.csv"
        write_header = not out_path.exists() or out_path.stat().st_size == 0
        orgloc_wh = not orgloc_path.exists() or orgloc_path.stat().st_size == 0
        for i, o in enumerate(new, 1):
            try:
                d = org_details(session, o["login"])
            except Exception as e:
                print(f"  org hatası {o['login']}: {e}", flush=True)
                d = None
            if d:
                with open(out_path, "a", newline="") as f:
                    w = csv.writer(f)
                    if write_header:
                        w.writerow(CSV_HEADER)
                        write_header = False
                    w.writerow([d["name"], d["login"], d["email"], d["website"],
                                COUNTRIES[cc][0], "software_house", d["source"]])
                    total_rows += 1
                if d.get("location"):
                    with open(orgloc_path, "a", newline="") as f:
                        w = csv.writer(f)
                        if orgloc_wh:
                            w.writerow(["login", "location"])
                            orgloc_wh = False
                        w.writerow([d["login"], d["location"]])
            with open(done_path, "a") as f:
                f.write(o["login"] + "\n")
            done.add(o["login"])
            if i % 25 == 0:
                print(f"  {i}/{len(new)} işlendi, satır: {total_rows}", flush=True)
        print(f"[{cc}] {loc} bitti. Toplam satır: {total_rows}", flush=True)

    print(f"BİTTİ. Toplam satır: {total_rows}")


if __name__ == "__main__":
    main()
