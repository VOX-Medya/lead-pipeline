#!/usr/bin/env python3
"""
GitHub freelance developer email collector (Avrupa + Amerika, Türkiye hariç).
E-postalar, kullanıcıların herkese açık push etkinliklerindeki commit yazar
e-postalarından alınır. Kaldığı yerden devam eder (--done dosyası).

Kullanım:
  python3 github_collect.py --city Berlin --limit 30     # hızlı test
  python3 github_collect.py --limit 400                   # tüm şehirler
  python3 github_collect.py --city London --limit 1000    # tek şehir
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

CITIES = {
    # --- Avrupa ---
    "DE": ["Berlin", "Munich", "Hamburg", "Frankfurt", "Cologne"],
    "GB": ["London", "Manchester", "Birmingham", "Edinburgh", "Bristol"],
    "FR": ["Paris", "Lyon", "Toulouse", "Bordeaux", "Lille"],
    "NL": ["Amsterdam", "Rotterdam", "Utrecht", "Eindhoven"],
    "ES": ["Madrid", "Barcelona", "Valencia", "Seville", "Malaga"],
    "IT": ["Milan", "Rome", "Turin", "Bologna", "Naples"],
    "SE": ["Stockholm", "Gothenburg", "Malmo"],
    "CH": ["Zurich", "Geneva", "Basel"],
    "AT": ["Vienna", "Graz", "Linz"],
    "PL": ["Warsaw", "Krakow", "Wroclaw", "Gdansk", "Poznan"],
    "PT": ["Lisbon", "Porto", "Braga"],
    "IE": ["Dublin", "Cork", "Galway"],
    "DK": ["Copenhagen", "Aarhus"],
    "FI": ["Helsinki", "Tampere"],
    "NO": ["Oslo", "Bergen"],
    "BE": ["Brussels", "Antwerp", "Ghent"],
    "CZ": ["Prague", "Brno"],
    "RO": ["Bucharest", "Cluj-Napoca", "Timisoara"],
    "GR": ["Athens", "Thessaloniki"],
    "HU": ["Budapest"],
    "LT": ["Vilnius"],
    "EE": ["Tallinn"],
    "LV": ["Riga"],
    "SI": ["Ljubljana"],
    "SK": ["Bratislava"],
    "HR": ["Zagreb"],
    "RS": ["Belgrade"],
    "BG": ["Sofia"],
    "UA": ["Kyiv", "Lviv", "Kharkiv"],
    # --- Kuzey Amerika ---
    "US": ["New York", "San Francisco", "Los Angeles", "Seattle", "Austin",
           "Boston", "Chicago", "Denver", "Miami", "Portland", "San Diego",
           "Atlanta", "Dallas", "Philadelphia", "Salt Lake City"],
    "CA": ["Toronto", "Vancouver", "Montreal", "Calgary", "Ottawa", "Quebec City"],
    # --- Latin Amerika ---
    "BR": ["Sao Paulo", "Rio de Janeiro", "Belo Horizonte", "Curitiba",
           "Porto Alegre", "Florianopolis", "Recife"],
    "MX": ["Mexico City", "Guadalajara", "Monterrey"],
    "AR": ["Buenos Aires", "Cordoba", "Rosario"],
    "CL": ["Santiago", "Valparaiso"],
    "CO": ["Bogota", "Medellin", "Cali"],
    "PE": ["Lima"],
    "UY": ["Montevideo"],
    "CR": ["San Jose"],
    # --- Asya (Çin anakarası hariç) ---
    "SG": ["Singapore"],
    "HK": ["Hong Kong"],
    "AE": ["Dubai", "Abu Dhabi"],
    "IL": ["Tel Aviv", "Jerusalem", "Haifa"],
    "PK": ["Lahore", "Karachi", "Islamabad"],
    "PH": ["Manila", "Cebu", "Davao City"],
    "VN": ["Ho Chi Minh City", "Hanoi", "Da Nang"],
    "ID": ["Jakarta", "Bandung", "Yogyakarta"],
    "MY": ["Kuala Lumpur", "Penang"],
    "TH": ["Bangkok", "Chiang Mai"],
    "JP": ["Tokyo", "Osaka", "Kyoto", "Fukuoka"],
    "KR": ["Seoul", "Busan", "Incheon"],
    "TW": ["Taipei", "Taichung", "Hsinchu"],
    "BD": ["Dhaka", "Chittagong"],
    "SA": ["Riyadh", "Jeddah"],
    "QA": ["Doha"],
    "KW": ["Kuwait City"],
    "LK": ["Colombo"],
    # --- HİNDİSTAN (Asya'nın sonunda) ---
    "IN": ["Bangalore", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune",
           "Kolkata", "Ahmedabad", "Jaipur", "Lucknow", "Kochi", "Indore",
           "Coimbatore", "Chandigarh", "Gurgaon", "Noida", "Surat", "Nagpur"],
    # --- AFRİKA (en son) ---
    "ZA": ["Johannesburg", "Cape Town", "Durban", "Pretoria"],
    "NG": ["Lagos", "Abuja", "Port Harcourt", "Ibadan"],
    "KE": ["Nairobi", "Mombasa"],
    "EG": ["Cairo", "Alexandria", "Giza"],
    "MA": ["Casablanca", "Rabat", "Marrakech"],
    "GH": ["Accra", "Kumasi"],
    "TN": ["Tunis"],
    "DZ": ["Algiers", "Oran"],
    "ET": ["Addis Ababa"],
    "TZ": ["Dar es Salaam"],
    "UG": ["Kampala"],
    "RW": ["Kigali"],
    "SN": ["Dakar"],
    "CI": ["Abidjan"],
    "CM": ["Douala", "Yaounde"],
    "MU": ["Port Louis"],
    "BW": ["Gaborone"],
    "ZW": ["Harare"],
}

COUNTRIES = {
    "DE": "Germany", "GB": "United Kingdom", "FR": "France", "NL": "Netherlands",
    "ES": "Spain", "IT": "Italy", "SE": "Sweden", "CH": "Switzerland",
    "AT": "Austria", "PL": "Poland", "PT": "Portugal", "IE": "Ireland",
    "DK": "Denmark", "FI": "Finland", "NO": "Norway", "BE": "Belgium",
    "CZ": "Czechia", "RO": "Romania", "GR": "Greece", "HU": "Hungary",
    "LT": "Lithuania", "EE": "Estonia", "LV": "Latvia", "SI": "Slovenia",
    "SK": "Slovakia", "HR": "Croatia", "RS": "Serbia", "BG": "Bulgaria",
    "UA": "Ukraine", "US": "United States", "CA": "Canada", "BR": "Brazil",
    "MX": "Mexico", "AR": "Argentina", "CL": "Chile", "CO": "Colombia",
    "PE": "Peru", "UY": "Uruguay", "CR": "Costa Rica",
    "IN": "India", "SG": "Singapore", "HK": "Hong Kong",
    "AE": "United Arab Emirates", "IL": "Israel", "PK": "Pakistan",
    "PH": "Philippines", "VN": "Vietnam", "ID": "Indonesia",
    "MY": "Malaysia", "TH": "Thailand", "JP": "Japan", "KR": "South Korea",
    "TW": "Taiwan", "BD": "Bangladesh", "SA": "Saudi Arabia", "QA": "Qatar",
    "KW": "Kuwait", "LK": "Sri Lanka",
    "ZA": "South Africa", "NG": "Nigeria", "KE": "Kenya", "EG": "Egypt",
    "MA": "Morocco", "GH": "Ghana", "TN": "Tunisia", "DZ": "Algeria",
    "ET": "Ethiopia", "TZ": "Tanzania", "UG": "Uganda", "RW": "Rwanda",
    "SN": "Senegal", "CI": "Ivory Coast", "CM": "Cameroon", "MU": "Mauritius",
    "BW": "Botswana", "ZW": "Zimbabwe",
}

# Dalga 3: ek şehirler (ilk listedeki şehirlere eklenir)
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

MIN_INTERVAL_SEARCH = 2.2  # saniye; search API limiti 30 istek/dk
MIN_INTERVAL_CORE = 0.8    # saniye; core API limiti 5000 istek/saat
_last_req = 0.0

CSV_HEADER = ["email", "name", "login", "city", "country", "source"]
PROF_HEADER = ["login", "name", "bio", "company", "blog", "followers",
               "city", "country", "source"]


def gh_token() -> str:
    env = os.environ.get("GH_PAT")
    if env:
        return env.strip()
    tok = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
    if tok.returncode != 0 or not tok.stdout.strip():
        sys.exit("GH_PAT ortam değişkeni veya `gh auth login` gerekli.")
    return tok.stdout.strip()


def api_get(session, url, params=None, retries=4):
    """Hız sınırına takılmadan tek GET; 403/429'da reset'i bekler.
    Search uçları sıkı (30/dk), core uçları gevşek (5000/saat) aralıkla gider."""
    global _last_req
    interval = MIN_INTERVAL_SEARCH if "/search/" in url else MIN_INTERVAL_CORE
    wait = _last_req + interval - time.time()
    if wait > 0:
        time.sleep(wait)
    r = None
    for attempt in range(retries):
        _last_req = time.time()
        try:
            r = session.get(url, params=params, timeout=45)
        except requests.RequestException as e:
            sleep = 15 * (2 ** attempt)
            print(f"  bağlantı hatası ({e.__class__.__name__}), {sleep}s bekleniyor...",
                  flush=True)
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


def search_users(session, city, limit, max_followers=None):
    """Şehre göre kullanıcıları takipçi sırasına göre arar."""
    q = f'location:"{city}" type:user' if " " in city else f"location:{city} type:user"
    if max_followers:
        q += f" followers:1..{max_followers}"
    users, page = [], 1
    while len(users) < limit and page <= 34:
        params = {"q": q, "per_page": 100, "page": page,
                  "sort": "followers", "order": "desc"}
        data = api_get(session, f"{API}/search/users", params)
        if data is None:
            break
        items = data.get("items", [])
        if not items:
            break
        users.extend(items)
        page += 1
    return users[:limit]


def profile_info(session, login):
    """Kullanıcının GitHub profilinden kişiselleştirme verileri."""
    data = api_get(session, f"{API}/users/{login}")
    if not data:
        return None
    blog = (data.get("blog") or "").strip()
    if blog and not blog.startswith("http"):
        blog = "https://" + blog
    return {
        "login": login,
        "name": (data.get("name") or "").strip(),
        "bio": " ".join((data.get("bio") or "").split())[:200],
        "company": (data.get("company") or "").strip()[:80],
        "blog": blog,
        "followers": data.get("followers", 0),
        "raw_location": (data.get("location") or "").strip()[:120],
    }


def emails_from_user(session, login):
    """Kullanıcının commit geçmişinden e-postalarını çıkarır (search/commits).

    Commit araması `author:LOGIN` ile yapılır; sonuçlar, commit'in gerçekten
    bu kullanıcıya ait olduğundan emin olmak için login ile doğrulanır.
    """
    params = {"q": f"author:{login}", "per_page": 100}
    data = api_get(session, f"{API}/search/commits", params)
    if not data:
        return []
    out, seen = [], set()
    for item in data.get("items", []) or []:
        author_u = (item.get("author") or {}).get("login", "")
        committer_u = (item.get("committer") or {}).get("login", "")
        if login.lower() not in (author_u.lower(), committer_u.lower()):
            continue
        a = (item.get("commit") or {}).get("author") or {}
        email = (a.get("email") or "").strip().lower()
        name = (a.get("name") or "").strip()
        if (email and "@" in email and " " not in email
                and "." in email.split("@")[-1]
                and "noreply.github.com" not in email and email not in seen):
            seen.add(email)
            out.append((email, name))
            if len(out) >= 2:  # kullanıcı başına en fazla 2 farklı e-posta
                break
    return out


def load_existing_emails():
    seen = set()
    for path in DATA.glob("freelancers_*.csv"):
        try:
            with open(path, newline="") as f:
                for row in csv.DictReader(f):
                    if row.get("email"):
                        seen.add(row["email"].strip().lower())
        except Exception:
            pass
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--city", help="Sadece tek şehir işle")
    ap.add_argument("--limit", type=int, default=400, help="Şehir başına kullanıcı")
    ap.add_argument("--max-followers", type=int, default=1000,
                    help="Bu takipçi sayısının üstündekileri atla (freelance odak)")
    ap.add_argument("--max-cities", type=int, default=0,
                    help="Bu koşuda en fazla N şehir işle (0 = sınırsız; bulut modu)")
    ap.add_argument("--country-limit", type=int, default=400,
                    help="Ülke adı sorgusu başına kullanıcı")
    args = ap.parse_args()

    token = gh_token()
    session = requests.Session()
    session.headers.update(HEADERS)
    session.headers["Authorization"] = f"Bearer {token}"

    done_path = DATA / ".done_logins"
    done = set(done_path.read_text().split()) if done_path.exists() else set()
    seen_emails = load_existing_emails()

    if args.city:
        targets = [(cc, args.city, False) for cc, cities in CITIES.items()
                   if args.city in cities]
        if not targets:
            sys.exit(f"Şehir listede yok: {args.city}")
    else:
        targets = [(cc, city, False) for cc, cities in CITIES.items()
                   for city in cities + NEW_CITIES.get(cc, [])]
        # Ülke adı sorguları (şehir belirtmeyen profiller) — tüm şehirlerden sonra
        targets += [(cc, COUNTRIES[cc], True) for cc in CITIES]
    if args.max_cities:
        targets = targets[: args.max_cities]

    total_found = 0
    for cc, loc, is_country in targets:
        lim = args.country_limit if is_country else args.limit
        city_field = "" if is_country else loc
        print(f"[{cc}] {loc}: kullanıcılar aranıyor (limit {lim})...", flush=True)
        users = search_users(session, loc, lim, args.max_followers)
        new = [u for u in users if u["login"] not in done]
        print(f"[{cc}] {loc}: {len(users)} kullanıcı bulundu, işlenecek {len(new)}",
              flush=True)

        out_path = DATA / f"freelancers_{cc}.csv"
        prof_path = DATA / f"profiles_{cc}.csv"
        loc_path = DATA / f"locations_{cc}.csv"
        write_header = not out_path.exists() or out_path.stat().st_size == 0
        prof_wh = not prof_path.exists() or prof_path.stat().st_size == 0
        loc_wh = not loc_path.exists() or loc_path.stat().st_size == 0
        for i, u in enumerate(new, 1):
            try:
                emails = emails_from_user(session, u["login"])
            except Exception as e:
                print(f"  kullanıcı hatası {u['login']}: {e}", flush=True)
                emails = []
            try:
                prof = profile_info(session, u["login"])
            except Exception as e:
                print(f"  profil hatası {u['login']}: {e}", flush=True)
                prof = None
            if prof:
                with open(prof_path, "a", newline="") as f:
                    w = csv.writer(f)
                    if prof_wh:
                        w.writerow(PROF_HEADER)
                        prof_wh = False
                    w.writerow([prof["login"], prof["name"], prof["bio"],
                                prof["company"], prof["blog"], prof["followers"],
                                city_field, COUNTRIES[cc], u["html_url"]])
                if prof.get("raw_location"):
                    with open(loc_path, "a", newline="") as f:
                        w = csv.writer(f)
                        if loc_wh:
                            w.writerow(["login", "location"])
                            loc_wh = False
                        w.writerow([u["login"], prof["raw_location"]])
            with open(out_path, "a", newline="") as f:
                w = csv.writer(f)
                if write_header:
                    w.writerow(CSV_HEADER)
                    write_header = False
                for email, name in emails:
                    if email in seen_emails:
                        continue
                    seen_emails.add(email)
                    total_found += 1
                    w.writerow([email, name, u["login"], city_field,
                                COUNTRIES[cc], u["html_url"]])
            with open(done_path, "a") as f:
                f.write(u["login"] + "\n")
            done.add(u["login"])
            if i % 20 == 0:
                print(f"  {i}/{len(new)} işlendi, toplam e-posta: {total_found}",
                      flush=True)
        print(f"[{cc}] {loc} bitti. Toplam benzersiz e-posta: {total_found}",
              flush=True)

    print(f"BİTTİ. Toplam benzersiz e-posta: {total_found}")


if __name__ == "__main__":
    main()
