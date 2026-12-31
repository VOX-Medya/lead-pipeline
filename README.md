# Lead Pipeline

Web ajansı, yazılım evi ve freelance geliştirici e-posta listesi toplama hattı
(Avrupa + Amerika, Türkiye hariç). Veriler ülke ülke ayrılır.

## Kaynaklar

- **Freelance geliştiriciler**: GitHub commit araması (`github_collect.py`, yerelde çalışır)
- **Yazılım evleri**: GitHub org araması (`github_orgs.py`, yerelde çalışır)
- **Web ajansları**: Clutch.co'nun Wayback Machine arşivi (`clutch_wayback.py`, Actions'ta çalışır)
- **Site e-postaları**: ajans/yazılım evi sitelerinin iletişim sayfaları + MX doğrulama
  (`site_emails.py`, Actions'ta çalışır)

## Akış

1. Yerelde `github_collect.py` ve `github_orgs.py` çalışır → `data/github/*.csv`
2. `build_inputs.py` → e-postasız girdi dosyaları `inputs/sites/{CC}.csv` (repo'ya girer)
3. GitHub Actions:
   - `site_scrape.yml`: ülke matrisi, site e-posta taraması
   - `clutch_scrape.yml`: ülke grupları, Clutch arşiv taraması
4. Artifact'lar yerelde `data/` altına indirilir → `merge.py` → `data/final/{CC}.csv`

## Yerel kullanım

```bash
python3 -m venv .venv && .venv/bin/pip install requests
.venv/bin/python github_collect.py --city Berlin --limit 30   # test
.venv/bin/python github_orgs.py --city Berlin --limit 10      # test
.venv/bin/python build_inputs.py
.venv/bin/python merge.py
```

Not: E-posta listeleri bu repoya asla commit edilmez; yalnızca artifact olarak iner.
