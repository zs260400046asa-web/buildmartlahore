#!/usr/bin/env python3
"""BuildMart static site generator.

Reads rates.json (the ONLY source of prices — never invent a price) and generates
every page of the BuildMart site into this repo directory.

Usage:  python3 build.py
Rerun after any rates.json edit; a rate change is a one-line JSON edit + rerun.

Rates sources (30 Nov 2026, Lahore): Bin Sadiq Construction rate page (refreshed
2026-11-30), PBS weekly SPI 26 Nov 2026 (via Patwari), Kamran Steel (confirmed
23 Nov 2026), checkprice.pk paint survey Nov 2026, Daraz Dulux official store,
easynowpk Lahore daily rates 30 Nov 2026, costzone.org July 2026 (Brighto/Nippon).
Cement OPC updated 4 Dec 2026 from renobild dealer lists (Lahore).
Lucky/Fauji are midpoints of the published ranges that day (Lucky 1530-1650,
Fauji 1530-1570). Tiles are ranges by design/quality. Gates/Sanitary have NO
published rate yet -> "Rate WhatsApp par lein", no number.
"""
import html
import json
import os
import re
import shutil
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "rates.json").read_text())
RATES_DATE = DATA["rates_date"]          # e.g. "11 Dec 2026" — always from rates.json
CITY = DATA["city"]                      # "Lahore"
WA = DATA["whatsapp"]                    # "923055166504"
WA_URL = f"https://wa.me/{WA}"
PHONE_TEL = "+" + WA                      # "+923055166504" — tel: link for call buttons
PHONE_DISPLAY = "0" + WA[2:5] + " " + WA[5:]  # "0305 5166504"
PHONE_INTL = "+92 305 5166504"          # international display, footer + contact page
MAPS_URL = "https://www.google.com/maps?q=31.4822020,74.4273406"
SHOP_ADDRESS = "BuildMart, Chachowali Road, Lahore"
CALL_ICON = '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6.62 10.79c1.44 2.83 3.76 5.14 6.59 6.59l2.2-2.2c.27-.27.67-.36 1.02-.24 1.12.37 2.33.57 3.57.57.55 0 1 .45 1 1V20c0 .55-.45 1-1 1-9.39 0-17-7.61-17-17 0-.55.45-1 1-1h3.5c.55 0 1 .45 1 1 0 1.25.2 2.45.57 3.57.11.35.03.74-.25 1.02l-2.2 2.2z"/></svg>'
DOMAIN = "https://buildmartlahore.company"
EMAIL = "buildmart.company.material@gmail.com"

CATS = DATA["categories"]
CAT_BY_SLUG = {c["slug"]: c for c in CATS}
ALL_PRODUCTS = [(c, p) for c in CATS for p in c["products"]]

# Category tile images (assets/manifest.json maps key -> filename)
MANIFEST = json.loads((ROOT / "assets" / "manifest.json").read_text())
CAT_IMAGE = {
    "cement": "cat-cement",
    "sarya": "cat-sarya",
    "bricks": "cat-bricks",
    "bajri-sand": "cat-sand",
    "paint": "cat-paint",
    "tiles": "cat-tiles",
    "blocks": "cat-blocks",
    "gates-grills": "cat-gate",
    "sanitary": "cat-sanitary",
}
HERO_IMAGES = [MANIFEST[f"hero-{i}"] for i in range(1, 5)]

# Cost calculator reference products (stated on the page) + thumb rules per sq ft
CALC_REF = {
    "cement": ("Maple Leaf OPC", 1560, "bag"),
    "sarya": ("Sarya Grade 60 — 1/2 inch", 262, "kg"),
    "bricks": ("Bricks A-Class", 22500, "1000 pcs"),
    "sand": ("Sand (Ret) Ravi", 20000, "trolley"),
    "bajri": ("Bajri / Crush 1/2 inch", 32000, "trolley"),
}
# thumb rules per sq ft of covered area (grey structure, standard Pakistani estimates)
CALC_RULES = {
    "cement": 0.35,   # bags per sq ft
    "sarya": 3.2,     # kg per sq ft
    "bricks": 35,     # pieces per sq ft
    "sand": 1.5,      # cft per sq ft -> trolleys of 100 cft
    "bajri": 1.8,     # cft per sq ft -> trolleys of 100 cft
}
MARLA_SQFT = 272.25


def fmt(n):
    """Rs amount with thousands separators, no decimals for whole numbers."""
    if n is None:
        return None
    if float(n) == int(n):
        return f"Rs {int(n):,}"
    return f"Rs {n:,.0f}"


def esc(s):
    return html.escape(str(s), quote=True)


def wa_text(msg):
    return WA_URL + "?text=" + urllib.parse.quote(msg)


def price_display(p):
    """HTML for a product's price. Never invents a number for null prices."""
    if p["price"] is None:
        return '<span class="price-na">Rate WhatsApp par lein</span>'
    if p.get("price2") is not None:
        return (f'<span class="price">{fmt(p["price"])}</span> <span class="per">/ {esc(p["unit"])}</span>'
                f'<span class="price-alt"> &middot; {fmt(p["price2"])} / {esc(p["unit2"])}</span>')
    if p.get("price_max") is not None:
        return (f'<span class="price">{fmt(p["price"])} – {fmt(p["price_max"])}</span> '
                f'<span class="per">/ {esc(p["unit"])}</span>')
    extra = ""
    if p.get("per_kg") is not None:
        extra = f' <span class="price-alt">({fmt(p["per_kg"])} / kg)</span>'
    return f'<span class="price">{fmt(p["price"])}</span> <span class="per">/ {esc(p["unit"])}</span>{extra}'


def product_url(cat_slug, prod_slug):
    return f"/{cat_slug}/{prod_slug}/"


def cat_url(cat):
    """Public URL slug for a category (keyword URL, falls back to internal slug)."""
    return cat.get("url_slug") or cat["slug"]


def prod_url_slug(p):
    """Public URL slug for a product (keyword URL, falls back to internal slug)."""
    return p.get("url_slug") or p["slug"]


def redirect_page(new_url):
    """Meta-refresh redirect page for an old URL (GitHub Pages has no server redirects)."""
    full = f"{DOMAIN}{new_url}"
    return ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<title>Moved — BuildMart</title>\n<link rel="canonical" href="{full}">\n'
            f'<meta http-equiv="refresh" content="0; url={new_url}">\n</head>\n<body>\n'
            f'<p>This page has moved to <a href="{new_url}">{full}</a>.</p>\n</body>\n</html>\n')


def asset_url(key):
    return f"/assets/{MANIFEST[key]}"


# Main keyword per category: category page is THE ranking page for it;
# product/blog/area pages link up to it with this anchor (anti-cannibalization).
CAT_KEYWORD = {
    "cement": "cement price in Lahore",
    "sarya": "sarya price in Lahore",
    "bricks": "bricks price in Lahore",
    "bajri-sand": "bajri price in Lahore",
    "paint": "paint price in Lahore",
    "tiles": "tiles price in Lahore",
    "blocks": "blocks price in Lahore",
    "gates-grills": "steel gate price in Lahore",
    "sanitary": "sanitary price in Lahore",
}


def minify_css(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{}:;,>])\s*", r"\1", css)
    css = css.replace(";}", "}")
    return css.strip()


def minify_js(js):
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    lines = [ln.strip() for ln in js.splitlines() if ln.strip()]
    return "\n".join(lines)


# ---------------------------------------------------------------- CSS
CSS = r"""
:root{
  --blue:#1a2179; --blue-dark:#12175c; --blue-light:#2b32a0; --blue-soft:#eef0fb;
  --gold:#d4a017; --gold-dark:#a87f0e; --ink:#1c2333; --muted:#5b6478;
  --line:#e3e6f0; --bg:#ffffff; --soft:#f6f7fc; --green:#1e7d32;
  --serif:Georgia,'Palatino Linotype','Times New Roman',serif;
  --sans:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;
  --shadow:0 2px 10px rgba(18,23,92,.08); --radius:12px;
}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{font-family:var(--sans);color:var(--ink);background:var(--bg);line-height:1.55;font-size:16px}
img{max-width:100%;display:block}
a{color:var(--blue);text-decoration:none}
a:hover{text-decoration:underline}
h1,h2,h3{line-height:1.25;color:var(--ink)}
.wrap{max-width:1140px;margin:0 auto;padding:0 16px}
.section{padding:44px 0}
.section h2{font-size:26px;margin-bottom:6px}
.section .sub{color:var(--muted);margin-bottom:22px}
.btn{display:inline-block;background:var(--gold);color:#fff;font-weight:700;border:0;border-radius:8px;
  padding:12px 22px;cursor:pointer;font-size:15px;text-align:center}
.btn:hover{background:var(--gold-dark);text-decoration:none}
.btn-blue{background:var(--blue)}
.btn-blue:hover{background:var(--blue-dark)}
.btn-ghost{background:#fff;color:var(--blue);border:1.5px solid var(--blue)}
.btn-ghost:hover{background:var(--blue-soft);text-decoration:none}
.btn-sm{padding:8px 14px;font-size:14px}
.muted{color:var(--muted)} .small{font-size:13px}
.rate-note{background:var(--blue-soft);border:1px solid #d5d9f2;border-radius:10px;padding:12px 16px;
  font-size:14px;margin:14px 0}
.rate-note b{color:var(--blue)}

/* ---------- header: transparent over hero, white on scroll ---------- */
.site-header{position:fixed;top:0;left:0;right:0;z-index:1000;transition:background .3s,box-shadow .3s}
.site-header .header-inner{max-width:1140px;margin:0 auto;padding:10px 16px;display:flex;align-items:center;gap:18px}
.site-header:not(.scrolled):not(.solid) .main-nav a{color:#fff;text-shadow:0 1px 4px rgba(0,0,0,.45)}
.site-header:not(.scrolled):not(.solid) .brand-name{color:#fff;text-shadow:0 1px 4px rgba(0,0,0,.45)}
.site-header.scrolled,.site-header.solid{background:#fff;box-shadow:0 2px 12px rgba(18,23,92,.12)}
.brand{display:flex;align-items:center;gap:10px;flex:0 0 auto}
.brand:hover{text-decoration:none}
.brand-logo{width:46px;height:46px;border-radius:10px;object-fit:cover}
.brand-name{font-family:var(--serif);font-size:26px;letter-spacing:.22em;color:var(--blue);font-weight:700}
.main-nav{flex:1;display:flex;justify-content:center;gap:26px}
.main-nav a{font-family:var(--serif);font-size:16px;letter-spacing:.04em;color:var(--ink);font-weight:600}
.main-nav a:hover,.main-nav a.active{color:var(--gold-dark);text-decoration:none}
/* DHA dropdown in menu */
.nav-drop{position:relative;display:flex;align-items:center}
.nav-drop-btn{font-family:var(--serif);font-size:16px;letter-spacing:.04em;color:var(--ink);font-weight:600;
  background:none;border:0;cursor:pointer;padding:0}
.nav-drop-btn:hover{color:var(--gold-dark)}
.site-header:not(.scrolled):not(.solid) .nav-drop-btn{color:#fff;text-shadow:0 1px 4px rgba(0,0,0,.45)}
.nav-drop-menu{display:none;position:absolute;top:calc(100% + 22px);left:50%;transform:translateX(-50%);
  background:#fff;border:1px solid var(--line);border-top:3px solid var(--gold);border-radius:0 0 10px 10px;
  box-shadow:0 10px 28px rgba(18,23,92,.18);min-width:210px;padding:8px 0;z-index:-1}
.nav-drop-menu::before{content:"";position:absolute;top:-22px;left:0;right:0;height:22px}
.nav-drop:hover .nav-drop-menu,.nav-drop:focus-within .nav-drop-menu,.nav-drop.open .nav-drop-menu{display:block}
.main-nav .nav-drop-menu a{display:block;padding:9px 18px;font-size:15px;color:var(--ink);white-space:nowrap}
.site-header:not(.scrolled):not(.solid) .main-nav .nav-drop-menu a{color:var(--ink);text-shadow:none}
.main-nav .nav-drop-menu a:hover{background:var(--blue-soft);color:var(--blue)}
/* DHA dropdown in mobile bottom nav (opens upward on tap) */
.bn-drop{flex:1;position:relative;display:flex}
.bn-drop-btn{flex:1;background:none;border:0;cursor:pointer;font-family:var(--serif);font-size:12.5px;
  color:var(--ink);letter-spacing:.02em;padding:9px 2px 8px}
.bn-drop-menu{display:none;position:absolute;bottom:100%;right:0;background:#fff;
  border:1px solid var(--line);border-bottom:3px solid var(--gold);border-radius:10px 10px 0 0;
  box-shadow:0 -8px 24px rgba(18,23,92,.16);min-width:200px;padding:8px 0;z-index:-1;
  max-height:60vh;overflow-y:auto}
.bn-drop.open .bn-drop-menu{display:block}
.bottom-nav .bn-drop-menu a{display:block;text-align:left;padding:10px 18px;font-size:15px;color:var(--ink);white-space:nowrap}
.bottom-nav .bn-drop-menu a:hover{background:var(--blue-soft);color:var(--blue)}
.call-btn{font-family:var(--serif);background:var(--blue);color:#fff;border:0;border-radius:8px;
  padding:10px 18px;font-size:16px;cursor:pointer;letter-spacing:.03em;text-decoration:none;
  display:inline-flex;align-items:center;gap:7px}
.call-btn:hover{background:var(--blue-dark);color:#fff;text-decoration:none}
.call-btn svg{flex:none}
.btn svg{vertical-align:-3px;margin-right:6px}
/* mobile bottom nav */
.bottom-nav{display:none;position:fixed;left:0;right:0;bottom:0;z-index:1000;background:#fff;
  border-top:1px solid var(--line);box-shadow:0 -2px 10px rgba(18,23,92,.08)}
.bottom-nav .bn-inner{max-width:640px;margin:0 auto;display:flex}
.bottom-nav a{flex:1;text-align:center;padding:9px 2px 8px;font-family:var(--serif);font-size:12.5px;
  color:var(--ink);letter-spacing:.02em}
.bottom-nav a:hover,.bottom-nav a.active{color:var(--blue);text-decoration:none}

/* ---------- hero carousel ---------- */
.hero{position:relative;margin-top:0}
.hero-slides{position:relative;height:560px;overflow:hidden;background:var(--blue-dark)}
.hero-slide{position:absolute;inset:0;opacity:0;transition:opacity .9s ease}
.hero-slide.active{opacity:1}
.hero-slide img{width:100%;height:100%;object-fit:cover}
.hero-slide::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,14,60,.55),rgba(10,14,60,.25) 45%,rgba(10,14,60,.65))}
.hero-content{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;
  max-width:1140px;margin:0 auto;padding:90px 16px 40px;color:#fff;z-index:2}
.hero-content h1{font-size:44px;color:#fff;max-width:640px;text-shadow:0 2px 8px rgba(0,0,0,.4)}
.hero-content p{font-size:19px;max-width:560px;margin:12px 0 22px;color:#f2f3fb;text-shadow:0 1px 4px rgba(0,0,0,.4)}
.hero-cta{display:flex;gap:12px;flex-wrap:wrap}
.hero-dots{position:absolute;bottom:18px;left:0;right:0;display:flex;justify-content:center;gap:8px;z-index:3}
.hero-dots button{width:11px;height:11px;border-radius:50%;border:0;background:rgba(255,255,255,.55);cursor:pointer;padding:0}
.hero-dots button.active{background:var(--gold)}
.hero-arrow{position:absolute;top:50%;transform:translateY(-50%);z-index:3;background:rgba(255,255,255,.85);
  border:0;width:42px;height:42px;border-radius:50%;font-size:20px;cursor:pointer;color:var(--blue)}
.hero-arrow.prev{left:14px}.hero-arrow.next{right:14px}

/* ---------- search (below hero, not in header) ---------- */
.search-bar{background:#fff;border-bottom:1px solid var(--line);padding:20px 0}
.search-box{display:flex;gap:0;max-width:720px;margin:0 auto}
.search-box input{flex:1;font-family:var(--serif);font-size:17px;padding:13px 16px;
  border:2px solid var(--blue);border-right:0;border-radius:10px 0 0 10px;outline:none;min-width:0}
.search-box input:focus{border-color:var(--blue-light)}
.search-box button{font-family:var(--serif);background:var(--gold);color:#fff;border:0;border-radius:0 10px 10px 0;
  padding:13px 26px;font-size:17px;font-weight:700;cursor:pointer;letter-spacing:.03em}
.search-box button:hover{background:var(--gold-dark)}
.search-hint{text-align:center;color:var(--muted);font-size:13.5px;margin-top:9px}

/* ---------- category tiles ---------- */
.cat-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}
.cat-tile{position:relative;border-radius:var(--radius);overflow:hidden;box-shadow:var(--shadow);
  display:block;min-height:170px;background:var(--blue-dark)}
.cat-tile img{width:100%;height:100%;object-fit:cover;position:absolute;inset:0}
.cat-tile .cat-label{position:absolute;left:0;right:0;bottom:0;padding:34px 16px 14px;color:#fff;
  background:linear-gradient(180deg,transparent,rgba(10,14,60,.85))}
.cat-tile .cat-label b{font-family:var(--serif);font-size:20px;letter-spacing:.03em;display:block}
.cat-tile .cat-label span{font-size:13.5px;opacity:.92}
.cat-tile:hover{text-decoration:none;transform:translateY(-2px);transition:transform .2s}

/* ---------- product cards ---------- */
.prod-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:18px}
.prod-card{border:1px solid var(--line);border-radius:var(--radius);overflow:hidden;background:#fff;
  display:flex;flex-direction:column;box-shadow:var(--shadow)}
.prod-card img{width:100%;height:150px;object-fit:cover}
.prod-body{padding:14px;display:flex;flex-direction:column;gap:6px;flex:1}
.prod-body h3{font-size:16.5px}
.prod-body h3 a{color:var(--ink)}
.prod-meta{font-size:13.5px;color:var(--muted)}
.price{font-size:19px;font-weight:800;color:var(--blue)}
.per{font-size:13.5px;color:var(--muted)}
.price-alt{font-size:13px;color:var(--muted)}
.price-na{font-size:15px;font-weight:700;color:var(--gold-dark)}
.prod-actions{margin-top:auto;display:flex;gap:8px;padding:0 14px 14px}
.prod-actions .btn{flex:1;padding:9px 8px;font-size:14px}
.empty-msg{display:none;text-align:center;color:var(--muted);padding:26px 0}

/* ---------- steps / trust ---------- */
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}
.step{border:1px solid var(--line);border-radius:var(--radius);padding:20px;background:var(--soft)}
.step .num{width:40px;height:40px;border-radius:50%;background:var(--blue);color:#fff;
  display:flex;align-items:center;justify-content:center;font-weight:800;font-size:18px;margin-bottom:10px}
.step h3{margin-bottom:6px}
.trust-strip{display:flex;gap:18px;flex-wrap:wrap;background:var(--blue);border-radius:var(--radius);
  padding:20px 22px;color:#fff}
.trust-strip div{flex:1;min-width:200px}
.trust-strip b{display:block;font-size:16px;margin-bottom:3px}
.trust-strip span{font-size:13.5px;opacity:.9}

/* ---------- DHA area cards (homepage) ---------- */
.area-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:18px}
.area-card{display:block;border:1px solid var(--line);border-top:4px solid var(--gold);border-radius:var(--radius);
  background:#fff;padding:20px;box-shadow:var(--shadow)}
.area-card b{font-family:var(--serif);font-size:20px;color:var(--blue);display:block;margin-bottom:4px}
.area-card span{font-size:14px;color:var(--muted);display:block;margin-bottom:10px}
.area-card em{font-style:normal;font-weight:700;font-size:14px;color:var(--gold-dark)}
.area-card:hover{text-decoration:none;transform:translateY(-2px);transition:transform .2s}

/* ---------- tables ---------- */
.rate-table{width:100%;border-collapse:collapse;font-size:15px}
.rate-table th,.rate-table td{padding:11px 12px;border-bottom:1px solid var(--line);text-align:left}
.rate-table th{background:var(--blue);color:#fff}
.rate-table tr:hover td{background:var(--soft)}
.rate-table td.num{font-weight:700;white-space:nowrap}

/* ---------- forms / calculator ---------- */
.form label{display:block;font-weight:600;margin:14px 0 5px}
.form input,.form select,.form textarea{width:100%;padding:11px 12px;border:1.5px solid var(--line);
  border-radius:8px;font-size:15px;font-family:var(--sans)}
.form input:focus,.form select:focus,.form textarea:focus{border-color:var(--blue);outline:none}
.calc-grid{display:grid;grid-template-columns:1fr 1fr;gap:26px;align-items:start}
.calc-box{border:1px solid var(--line);border-radius:var(--radius);padding:22px;background:var(--soft)}
.calc-result{border:1px solid var(--line);border-radius:var(--radius);padding:22px}
.calc-result .total{font-size:22px;font-weight:800;color:var(--blue);margin-top:12px}

/* ---------- blog ---------- */
.blog-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}
.blog-card{border:1px solid var(--line);border-radius:var(--radius);overflow:hidden;box-shadow:var(--shadow)}
.blog-card img{width:100%;height:160px;object-fit:cover}
.blog-card .blog-body{padding:16px}
.blog-card h3{font-size:17.5px;margin-bottom:6px}
.blog-card p{font-size:14px;color:var(--muted)}
.post{max-width:760px}
.post h1{font-size:32px;margin:14px 0 8px}
.post .post-meta{color:var(--muted);font-size:14px;margin-bottom:20px}
.post p{margin:12px 0}
.post h2{font-size:22px;margin:26px 0 8px}
.post ul{margin:8px 0 8px 22px}
.post li{margin:5px 0}

/* ---------- misc pages ---------- */
.page-head{padding:130px 0 26px;background:var(--blue-soft)}
@keyframes h1In{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:translateY(0)}}
@keyframes h1Line{from{transform:scaleX(0)}to{transform:scaleX(1)}}
h1{animation:h1In .7s ease both}
.page-head h1{font-size:32px;position:relative;display:inline-block;padding-bottom:10px}
.page-head h1::after{content:"";position:absolute;left:0;bottom:0;height:4px;width:72px;border-radius:4px;background:linear-gradient(90deg,var(--blue),#d9a521);transform-origin:left;animation:h1Line .8s .25s ease both}
@media (prefers-reduced-motion:reduce){h1,.page-head h1::after{animation:none}}
.page-head p{color:var(--muted);margin-top:6px}
.breadcrumb{font-size:13.5px;color:var(--muted);margin-bottom:8px}
.breadcrumb a{color:var(--blue)}
.pill{display:inline-block;background:var(--blue-soft);color:var(--blue);border-radius:999px;
  padding:4px 12px;font-size:13px;font-weight:700}
.instock{color:var(--green);font-weight:700}
.pack-opts{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0}
.pack-opts label{border:1.5px solid var(--line);border-radius:8px;padding:9px 14px;cursor:pointer;font-weight:600}
.pack-opts input{margin-right:6px}
.spec-table{width:100%;border-collapse:collapse;margin:16px 0}
.spec-table td{padding:9px 10px;border-bottom:1px solid var(--line)}
.spec-table td:first-child{font-weight:700;width:170px;color:var(--muted)}
footer.site-footer{background:var(--blue-dark);color:#dfe3f5;margin-top:50px;padding:44px 0 90px}
footer.site-footer h4{color:#fff;font-family:var(--serif);letter-spacing:.04em;margin-bottom:10px}
footer.site-footer a{color:#dfe3f5}
footer.site-footer .foot-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:26px}
footer.site-footer ul{list-style:none}
footer.site-footer li{margin:6px 0;font-size:14.5px}
.foot-bottom{border-top:1px solid rgba(255,255,255,.18);margin-top:28px;padding-top:16px;
  font-size:13px;color:#aab1d6}

/* ---------- responsive ---------- */
@media (max-width:960px){
  .prod-grid{grid-template-columns:repeat(3,1fr)}
  .cat-grid{grid-template-columns:repeat(2,1fr)}
  .blog-grid{grid-template-columns:repeat(2,1fr)}
  .hero-slides{height:460px}
  .hero-content h1{font-size:32px}
}
@media (max-width:680px){
  .main-nav{display:none}
  .bottom-nav{display:block}
  body{padding-bottom:56px}
  .brand-name{font-size:21px;letter-spacing:.14em}
  .brand-logo{width:38px;height:38px}
  .call-btn{padding:8px 12px;font-size:14px}
  .hero-slides{height:400px}
  .hero-content{padding:80px 16px 30px}
  .hero-content h1{font-size:26px}
  .hero-content p{font-size:15.5px}
  .hero-arrow{display:none}
  .prod-grid{grid-template-columns:repeat(2,1fr)}
  .cat-grid{grid-template-columns:repeat(2,1fr)}
  .blog-grid{grid-template-columns:1fr}
  .steps{grid-template-columns:1fr}
  .calc-grid{grid-template-columns:1fr}
  footer.site-footer .foot-grid{grid-template-columns:repeat(2,1fr)}
  .section{padding:32px 0}
  .section h2{font-size:22px}
  .page-head{padding:110px 0 20px}
  .page-head h1{font-size:26px}
  .rate-table{font-size:13.5px}
  .rate-table th,.rate-table td{padding:8px 7px}
  .search-box input{font-size:15px}
}
"""

# ---------------------------------------------------------------- JS (app.js)
JS = r"""
(function () {
  "use strict";
  var WA = "923055166504";
  var RATES_DATE = "__RATES_DATE__";

  function fmt(n) { return "Rs " + Number(n).toLocaleString("en-US"); }

  /* ---------- header: transparent over hero, white on scroll ---------- */
  var header = document.getElementById("siteHeader");
  function onScroll() {
    if (!header) return;
    if (window.scrollY > 40) header.classList.add("scrolled");
    else header.classList.remove("scrolled");
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* ---------- DHA dropdown: tap/click toggle (hover handled in CSS) ---------- */
  document.querySelectorAll(".nav-drop-btn, .bn-drop-btn").forEach(function (btn) {
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      var box = btn.parentElement;
      var wasOpen = box.classList.contains("open");
      document.querySelectorAll(".nav-drop.open, .bn-drop.open").forEach(function (d) {
        d.classList.remove("open");
        d.querySelector("button").setAttribute("aria-expanded", "false");
      });
      if (!wasOpen) {
        box.classList.add("open");
        btn.setAttribute("aria-expanded", "true");
      }
    });
  });
  document.addEventListener("click", function () {
    document.querySelectorAll(".nav-drop.open, .bn-drop.open").forEach(function (d) {
      d.classList.remove("open");
      d.querySelector("button").setAttribute("aria-expanded", "false");
    });
  });

  /* ---------- hero carousel: auto-scroll ~4s ---------- */
  var slides = document.querySelectorAll(".hero-slide");
  var dotsBox = document.getElementById("heroDots");
  var cur = 0, timer = null;
  function showSlide(i) {
    if (!slides.length) return;
    cur = (i + slides.length) % slides.length;
    slides.forEach(function (s, idx) { s.classList.toggle("active", idx === cur); });
    if (dotsBox) {
      dotsBox.querySelectorAll("button").forEach(function (d, idx) {
        d.classList.toggle("active", idx === cur);
      });
    }
  }
  function startAuto() {
    stopAuto();
    if (slides.length > 1) timer = setInterval(function () { showSlide(cur + 1); }, 4000);
  }
  function stopAuto() { if (timer) { clearInterval(timer); timer = null; } }
  if (slides.length) {
    if (dotsBox) {
      slides.forEach(function (_, idx) {
        var b = document.createElement("button");
        b.type = "button";
        b.setAttribute("aria-label", "Slide " + (idx + 1));
        b.addEventListener("click", function () { showSlide(idx); startAuto(); });
        dotsBox.appendChild(b);
      });
    }
    document.querySelectorAll(".hero-arrow").forEach(function (btn) {
      btn.addEventListener("click", function () {
        showSlide(cur + (btn.classList.contains("next") ? 1 : -1));
        startAuto();
      });
    });
    showSlide(0);
    startAuto();
  }

  /* ---------- live search: filters product cards as you type ---------- */
  var searchInput = document.getElementById("productSearch");
  var searchBtn = document.getElementById("searchBtn");
  var grid = document.getElementById("allProductsGrid");
  function runSearch() {
    if (!searchInput || !grid) return;
    var q = searchInput.value.trim().toLowerCase();
    var cards = grid.querySelectorAll(".prod-card");
    var shown = 0;
    cards.forEach(function (card) {
      var hay = (card.getAttribute("data-search") || "").toLowerCase();
      var ok = !q || hay.indexOf(q) !== -1;
      card.style.display = ok ? "" : "none";
      if (ok) shown++;
    });
    var empty = document.getElementById("searchEmpty");
    if (empty) empty.style.display = shown === 0 ? "block" : "none";
    var count = document.getElementById("searchCount");
    if (count) count.textContent = q ? shown + " product" + (shown === 1 ? "" : "s") + " mile" : "";
  }
  if (searchInput) {
    searchInput.addEventListener("input", runSearch);
    searchInput.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); goToGrid(); }
    });
  }
  function goToGrid() {
    if (grid) grid.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  if (searchBtn) searchBtn.addEventListener("click", goToGrid);

  /* ---------- product page: paint pack selector ---------- */
  document.querySelectorAll('input[name="pack"]').forEach(function (radio) {
    radio.addEventListener("change", function () {
      var priceEl = document.getElementById("prodPrice");
      if (!priceEl) return;
      var price = Number(radio.getAttribute("data-price"));
      var unit = radio.getAttribute("data-unit");
      priceEl.innerHTML = '<span class="price">' + fmt(price) + '</span> <span class="per">/ ' + unit + '</span>';
    });
  });

  /* ---------- cost calculator ---------- */
  var calcForm = document.getElementById("calcForm");
  if (calcForm) {
    calcForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var area = parseFloat(document.getElementById("calcArea").value);
      var unit = document.getElementById("calcUnit").value;
      if (!area || area <= 0) { alert("Covered area likhein."); return; }
      var sqft = unit === "marla" ? area * 272.25 : area;
      var rates = JSON.parse(document.getElementById("calcRates").textContent);
      var rows = [];
      var total = 0;
      function addRow(label, qty, unitLabel, rate, amount, note) {
        total += amount;
        rows.push({ label: label, qty: qty, unit: unitLabel, rate: rate, amount: amount, note: note || "" });
      }
      var bags = Math.ceil(sqft * 0.35);
      addRow("Cement — " + rates.cement.name, bags, "bags", rates.cement.price, bags * rates.cement.price, "");
      var steelKg = Math.round(sqft * 3.2);
      addRow("Sarya — " + rates.sarya.name, steelKg, "kg", rates.sarya.price, steelKg * rates.sarya.price, "");
      var bricks = Math.round(sqft * 35 / 100) / 10;
      addRow("Bricks — " + rates.bricks.name, bricks, "1000 pcs", rates.bricks.price, bricks * rates.bricks.price, "");
      var sandT = Math.ceil(sqft * 1.5 / 100 * 2) / 2;
      addRow("Sand — " + rates.sand.name, sandT, "trolleys", rates.sand.price, sandT * rates.sand.price, "1 trolley = 100 cft");
      var bajriT = Math.ceil(sqft * 1.8 / 100 * 2) / 2;
      addRow("Bajri — " + rates.bajri.name, bajriT, "trolleys", rates.bajri.price, bajriT * rates.bajri.price, "1 trolley = 100 cft");
      var out = document.getElementById("calcOut");
      out.innerHTML =
        '<p class="muted">Covered area: <b>' + sqft.toLocaleString("en-US") + ' sq ft</b>' +
        (unit === "marla" ? ' (' + area + ' marla)' : '') + ' — grey structure estimate</p>' +
        '<table class="rate-table" style="margin-top:12px"><thead><tr><th>Material</th><th>Qty</th><th>Rate</th><th>Amount</th></tr></thead><tbody>' +
        rows.map(function (r) {
          return '<tr><td>' + r.label + (r.note ? ' <span class="muted small">(' + r.note + ')</span>' : '') + '</td>' +
            '<td>' + r.qty.toLocaleString("en-US") + ' ' + r.unit + '</td>' +
            '<td>' + fmt(r.rate) + ' / ' + ({"bags":"bag","1000 pcs":"1000 pcs","trolleys":"trolley","kg":"kg"}[r.unit] || r.unit) + '</td>' +
            '<td class="num">' + fmt(r.amount) + '</td></tr>';
        }).join("") +
        '</tbody></table>' +
        '<p class="total">Estimated total: ' + fmt(total) + '</p>' +
        '<p class="muted small">Ye andaza hai — grey structure ke liye standard thumb rules par. ' +
        'Final quote aur rate WhatsApp par confirm hoga. Rates updated ' + RATES_DATE + '.</p>' +
        '<p style="margin-top:12px"><a class="btn" id="calcWaBtn" href="#" target="_blank" rel="noopener">Is estimate ko WhatsApp par bhejein</a></p>';
      var waBtn = document.getElementById("calcWaBtn");
      var msg = ["Assalam-o-Alaikum BuildMart,", "", "Cost estimate chahiye:",
        "Covered area: " + sqft.toLocaleString("en-US") + " sq ft" + (unit === "marla" ? " (" + area + " marla)" : "")];
      rows.forEach(function (r) {
        msg.push("- " + r.label + ": " + r.qty.toLocaleString("en-US") + " " + r.unit + " — " + fmt(r.amount));
      });
      msg.push("", "Estimated total: " + fmt(total), "", "Rates updated " + RATES_DATE + " — please confirm.");
      waBtn.href = "https://wa.me/" + WA + "?text=" + encodeURIComponent(msg.join("\n"));
    });
  }

})();
""".replace("__RATES_DATE__", RATES_DATE)

# ---------------------------------------------------------------- HTML templates
NAV_LINKS = [
    ("/", "Home"),
    ("/shop.html", "Shop"),
    ("/rates.html", "Rates"),
    ("/cost-calculator.html", "Cost Calculator"),
    ("/blog/", "Blog"),
]


def head(title, desc, canonical, og_image=None):
    og = og_image or "/assets/hero-1.jpg"
    return f"""<!doctype html>
<html lang="en">
<head>
<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-WZ3BSP9F4M"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', 'G-WZ3BSP9F4M');
</script>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="business-profile-verification" content="OiYBcj9B4QvAROzXf5eJ1FTTmI_PG0v2hkOI61Wo8h4">
<link rel="canonical" href="{DOMAIN}{canonical}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{DOMAIN}{canonical}">
<meta property="og:image" content="{DOMAIN}{og}">
<link rel="preconnect" href="https://www.googletagmanager.com">
<link rel="dns-prefetch" href="https://wa.me">
<link rel="stylesheet" href="/style.css">
<link rel="icon" href="/assets/logo.webp">
</head>
<body>
"""


def site_header(active):
    links = "".join(
        f'<a href="{href}" class="{"active" if href == active else ""}">{label}</a>'
        for href, label in NAV_LINKS
    )
    phase_links = "".join(
        f'<a href="/{a["slug"]}/">{esc(a["name"].replace("DHA ", ""))}</a>'
        for a in sorted(AREAS, key=lambda x: x["name"])
    )
    links += ('<div class="nav-drop"><button type="button" class="nav-drop-btn" '
              'aria-haspopup="true" aria-expanded="false">DHA &#9662;</button>'
              f'<div class="nav-drop-menu">{phase_links}</div></div>')
    return f"""<header id="siteHeader" class="site-header">
  <div class="header-inner">
    <a class="brand" href="/"><img src="/assets/logo.webp" alt="BuildMart — building material Lahore" class="brand-logo" width="46" height="46"><span class="brand-name">BuildMart</span></a>
    <nav class="main-nav" aria-label="Main menu">{links}</nav>
    <a class="call-btn" href="tel:{PHONE_TEL}" aria-label="Call karein">{CALL_ICON}<span>Call karein</span></a>
  </div>
</header>
"""


def bottom_nav(active):
    def cls(href):
        return ' class="active"' if href == active else ""
    phase_links = "".join(
        f'<a href="/{a["slug"]}/">{esc(a["name"])}</a>'
        for a in sorted(AREAS, key=lambda x: x["name"])
    )
    return f"""<nav class="bottom-nav" aria-label="Mobile menu"><div class="bn-inner">
  <a href="/"{cls("/")}>Home</a>
  <a href="/shop.html"{cls("/shop.html")}>Shop</a>
  <a href="/rates.html"{cls("/rates.html")}>Rates</a>
  <a href="/cost-calculator.html"{cls("/cost-calculator.html")}>Calculator</a>
  <div class="bn-drop"><button type="button" class="bn-drop-btn" aria-haspopup="true" aria-expanded="false">DHA &#9662;</button><div class="bn-drop-menu">{phase_links}</div></div>
  <a href="tel:{PHONE_TEL}">Call</a>
</div></nav>
"""


def site_footer():
    cat_links = "".join(
        f'<li><a href="/{cat_url(c)}/">{esc(CAT_KEYWORD[c["slug"]].capitalize())}</a></li>' for c in CATS
    )
    area_links = "".join(
        f'<li><a href="/{a["slug"]}/">Building Material {esc(a["name"])}</a></li>'
        for a in sorted(AREAS, key=lambda x: x["name"])
    )
    return f"""<footer class="site-footer">
  <div class="wrap">
    <div class="foot-grid">
      <div>
        <h4>BuildMart</h4>
        <p style="font-size:14.5px">Lahore mein building material — cement, sarya, eent, bajri, sand, paint, tiles aur sanitary. Aaj ke rates, site par delivery.</p>
        <p style="font-size:14.5px;margin-top:10px">Rates updated {RATES_DATE} — har order se pehle rate WhatsApp par reconfirm hota hai.</p>
      </div>
      <div>
        <h4>Shop</h4>
        <ul>{cat_links}</ul>
      </div>
      <div>
        <h4>Helpful Links</h4>
        <ul>
          <li><a href="/rates.html">Today's Rates</a></li>
          <li><a href="/cost-calculator.html">Cost Calculator</a></li>
          <li><a href="/blog/">Blog</a></li>
          {area_links}
          <li><a href="/delivery.html">Delivery Info</a></li>
          <li><a href="/about.html">About Us</a></li>
          <li><a href="/contact.html">Contact</a></li>
          <li><a href="/privacy-policy.html">Privacy Policy</a></li>
        </ul>
      </div>
      <div>
        <h4>Contact</h4>
        <ul>
          <li>Shop: <a href="{MAPS_URL}" target="_blank" rel="noopener">{SHOP_ADDRESS}</a></li>
          <li>Phone: <a href="tel:{PHONE_TEL}">{PHONE_INTL}</a></li>
          <li>Alternate: <a href="tel:+923047133516">0304 7133516</a></li>
          <li>WhatsApp: <a href="{WA_URL}" target="_blank" rel="noopener">{PHONE_DISPLAY}</a></li>
          <li>Email: <a href="mailto:{EMAIL}">{EMAIL}</a></li>
          <li>Delivery: Lahore aur nearby areas</li>
        </ul>
      </div>
    </div>
    <div class="foot-bottom">&copy; 2026 BuildMart — buildmartlahore.company &middot; Rates updated {RATES_DATE} &middot; Market rates, WhatsApp par reconfirm karein.</div>
  </div>
</footer>
<script src="/app.js" defer></script>
</body>
</html>
"""


def page(title, desc, canonical, active, body, og_image=None, solid_header=False):
    h = head(title, desc, canonical, og_image)
    header_html = site_header(active)
    if solid_header:
        header_html = header_html.replace('class="site-header"', 'class="site-header solid"')
    return h + header_html + body + bottom_nav(active) + site_footer()


def rate_note():
    return (f'<div class="rate-note"><b>Rates updated {RATES_DATE} ({CITY}).</b> '
            "Ye market rates hain — cement aur sarya ke rates haftay mein kai baar badal sakte hain. "
            "Har order se pehle rate WhatsApp par reconfirm hota hai.</div>")


def call_btn(p=None):
    """Call button for product cards/pages — number from rates.json (backend)."""
    if p is not None and p["price"] is None:
        return ""
    return f'<a class="btn" href="tel:{PHONE_TEL}">{CALL_ICON} Call karein</a>'


def wa_order_btn(p, label="WhatsApp par Order Karein"):
    msg = f"Assalam-o-Alaikum BuildMart, mujhe {p['name']} ({p['pack']}) chahiye. Rate confirm karein please."
    return f'<a class="btn btn-blue" href="{wa_text(msg)}" target="_blank" rel="noopener">{label}</a>'


def product_card(cat, p):
    img = asset_url(CAT_IMAGE[cat["slug"]])
    url = product_url(cat_url(cat), prod_url_slug(p))
    search = f"{p['name']} {p['brand']} {cat['name']} {p['pack']}"
    actions = call_btn(p)
    if not actions:
        actions = wa_order_btn(p, label="WhatsApp par Rate Lein")
    return f"""<article class="prod-card" data-search="{esc(search)}">
  <a href="{url}"><img src="{img}" alt="{esc(p['name'])}" loading="lazy"></a>
  <div class="prod-body">
    <h3><a href="{url}">{esc(p['name'])}</a></h3>
    <div class="prod-meta">{esc(p['brand'])} &middot; {esc(p['pack'])}</div>
    <div>{price_display(p)}</div>
  </div>
  <div class="prod-actions">{actions}</div>
</article>"""


def category_tile(cat):
    img = asset_url(CAT_IMAGE[cat["slug"]])
    return f"""<a class="cat-tile" href="/{cat_url(cat)}/">
  <img src="{img}" alt="{esc(cat['name'])}" loading="lazy">
  <span class="cat-label"><b>{esc(cat['name'])}</b><span>{len(cat['products'])} products &middot; {esc(cat['unit_note'])}</span></span>
</a>"""

# ---------------------------------------------------------------- page builders

def write(rel, content):
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return rel


def prod(cat_slug, prod_slug):
    return next(p for p in CAT_BY_SLUG[cat_slug]["products"] if p["slug"] == prod_slug)


def page_head(title, sub, breadcrumb=None, after_h1=""):
    crumb = f'<div class="breadcrumb">{breadcrumb}</div>' if breadcrumb else ""
    return f'<div class="page-head"><div class="wrap">{crumb}<h1>{esc(title)}</h1>{after_h1}<p>{sub}</p></div></div>'


def hero_section():
    slides = "".join(
        f'<div class="hero-slide"><img src="{asset_url(f"hero-{i+1}")}" alt="House under construction in Lahore"'
        + (' fetchpriority="high">' if i == 0 else ' loading="lazy">') + "</div>"
        for i in range(len(HERO_IMAGES))
    )
    return f"""<section class="hero">
  <div class="hero-slides">{slides}</div>
  <div class="hero-content">
    <h1>Building Material in Lahore</h1>
    <p>Building material near me dhoond rahe hain? Cement, sarya, eent, bajri, sand, paint aur tiles — market rates ke saath order karein. Rate WhatsApp par reconfirm hota hai, delivery seedha aap ki site par.</p>
    <div class="hero-cta">
      <a class="btn btn-blue" href="/shop.html">Shop karein</a>
      <a class="btn" href="/rates.html">Aaj ke Rates</a>
    </div>
  </div>
  <button class="hero-arrow prev" type="button" aria-label="Previous slide">&#8249;</button>
  <button class="hero-arrow next" type="button" aria-label="Next slide">&#8250;</button>
  <div class="hero-dots" id="heroDots"></div>
</section>"""


def search_section():
    return f"""<section class="search-bar"><div class="wrap">
  <div class="search-box">
    <input id="productSearch" type="search" placeholder="Cement, sarya, paint... dhoondein" aria-label="Search products">
    <button id="searchBtn" type="button">Search</button>
  </div>
  <p class="search-hint">Rates updated {RATES_DATE} — neeche tamam products hain, naam ya brand likh kar filter karein.</p>
</div></section>"""


def cement_rows():
    rows = ""
    for p in CAT_BY_SLUG["cement"]["products"]:
        rows += f'<tr><td>{esc(p["name"])}</td><td>{esc(p["pack"])}</td><td class="num">{fmt(p["price"])}</td></tr>'
    return rows


def sarya_rows():
    rows = ""
    for p in CAT_BY_SLUG["sarya"]["products"]:
        rows += (f'<tr><td>{esc(p["name"])}</td><td class="num">{fmt(p["price"])}</td>'
                 f'<td class="num">{fmt(p["per_kg"])} / kg</td></tr>')
    return rows


def price_range(slug):
    prices = [p["price"] for p in CAT_BY_SLUG[slug]["products"]]
    return fmt(min(prices)), fmt(max(prices))


CEMENT_MIN, CEMENT_MAX = price_range("cement")
SARYA_MIN, SARYA_MAX = price_range("sarya")

BLOG_POSTS = [
    {
        "slug": "paint-rate-lahore-guide",
        "title": f"Paint Rate in Lahore — Berger, Dulux, Diamond, {RATES_DATE}",
        "desc": "Lahore mein paint ke rates per gallon, andar aur bahar ke paint ka farq aur DHA delivery.",
        "img": "cat-paint",
        "body": f"""
<p>Lahore mein {RATES_DATE} ke rates ke mutabiq Berger Robbialac Plastic Emulsion ka rate <b>{fmt(prod("paint", "berger-robbialac-plastic-emulsion")["price"])} per gallon</b> hai. Tamam brands ke rates ke liye hamara <a href="/paint-price-in-lahore/">paint price in Lahore</a> wala page dekhein.</p>
<h2>Andar ka paint ya bahar ka?</h2>
<p>Rooms ke andar plastic emulsion aam chalti hai, saaf karna asaan hota hai. Bahar ki deewaron ke liye weathercoat type paint lein, wo dhoop aur baarish bardasht karta hai. Bathroom aur kitchen mein nami wali jagah ke liye washable finish behtar hai.</p>
<h2>Paint lete waqt kya dekhein?</h2>
<ul>
<li><b>Shade card:</b> Rang hamesha shade card se confirm karein, screen par rang alag dikhta hai.</li>
<li><b>Primer:</b> Nayi deewar par primer ke baghair paint zyada lagta hai aur pakar kamzor hoti hai.</li>
<li><b>Quantity:</b> Aik gallon aam tor par aik coat mein achhi coverage deta hai, final andaza deewar ki halat par hai.</li>
</ul>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 7, 8 aur 9 Prism mein paint delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/paint-price-in-lahore/">Paint ka rate dekhein</a></p>
""",
    },
    {
        "slug": "rait-rate-lahore-guide",
        "title": f"Rait Rate in Lahore — Ravi aur Chenab Sand, {RATES_DATE}",
        "desc": "Lahore mein rait ka rate per trolley, Ravi aur Chenab rait ka farq aur DHA delivery.",
        "img": "cat-sand",
        "body": f"""
<p>Lahore mein {RATES_DATE} ke rates ke mutabiq Ravi rait ka rate <b>{fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley</b> hai. Tamam rates ke liye hamara <a href="/bajri-sand-price-in-lahore/">bajri sand price in Lahore</a> wala page dekhein.</p>
<h2>Ravi rait ya Chenab rait?</h2>
<p>Plaster ke liye bareek aur saaf rait behtar hoti hai, jab ke concrete aur bharai ke kaam mein moti rait chalti hai. Kaam ke hisaab se mistri se confirm kar ke order karein.</p>
<h2>Rait lete waqt kya check karein?</h2>
<ul>
<li><b>Mitti:</b> Rait mein mitti zyada ho to plaster kamzor hota hai aur cement zyada lagta hai.</li>
<li><b>Namak:</b> Namak wali rait deewar par safed daagh chhorti hai, saaf rait lein.</li>
<li><b>Rate confirm:</b> Order se pehle rate aur transport WhatsApp par confirm kar lein.</li>
</ul>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 7, 8 aur 9 Prism mein rait delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/bajri-sand-price-in-lahore/">Rait ka rate dekhein</a></p>
""",
    },
    {
        "slug": "blocks-rate-lahore-guide",
        "title": f"Hollow Block Rate in Lahore — 4 aur 6 Inch, {RATES_DATE}",
        "desc": "Lahore mein hollow block ke rates, 4 aur 6 inch ka farq aur DHA delivery.",
        "img": "cat-blocks",
        "body": f"""
<p>Lahore mein {RATES_DATE} ke rates ke mutabiq 4 inch hollow block <b>{fmt(prod("blocks", "hollow-block-4-inch")["price"])} per piece</b> aur 6 inch hollow block <b>{fmt(prod("blocks", "hollow-block-6-inch")["price"])} per piece</b> hai. Tamam rates ke liye hamara <a href="/blocks-price-in-lahore/">blocks price in Lahore</a> wala page dekhein.</p>
<h2>4 inch ya 6 inch block?</h2>
<p>Andar ki partition deewaron ke liye 4 inch block aam hai, bahar ki deewar ke liye 6 inch zyada mazboot rehta hai. Block deewar eent se tez banti hai aur wazan bhi kam hota hai.</p>
<h2>Block lete waqt kya dekhein?</h2>
<ul>
<li><b>Kinare:</b> Toote hue kinare wale block zyada hon to wastage barh jata hai.</li>
<li><b>Curing:</b> Block lagane ke baad paani dena zaroori hai, warna pakar kamzor rehti hai.</li>
</ul>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 7, 8 aur 9 Prism mein blocks delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/blocks-price-in-lahore/">Blocks ka rate dekhein</a></p>
""",
    },
    {
        "slug": "steel-gate-grill-guide-lahore",
        "title": f"Steel Gate aur Window Grill Lahore — Rate aur Design",
        "desc": "Lahore mein steel gate aur window grill ka rate kaise banta hai, design aur DHA delivery.",
        "img": "cat-gate",
        "body": f"""
<p>Steel gate aur window grill ka rate size, lohe ki motai aur design par banta hai, is liye final rate measurement ke baad call par confirm hota hai. Maloomat ke liye hamara <a href="/gates-grills-price-in-lahore/">gates grills price in Lahore</a> wala page dekhein.</p>
<h2>Gate lete waqt kya confirm karein?</h2>
<ul>
<li><b>Measurement:</b> Gate ki chauraai aur unchai site par naap kar dein, andaze se size ghalat ho sakta hai.</li>
<li><b>Loha:</b> Pipe aur sheet ki motai pehle confirm karein, halka loha sasta lekin kamzor hota hai.</li>
<li><b>Paint:</b> Primer aur paint shamil hai ya alag, ye order se pehle saaf kar lein.</li>
</ul>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 7, 8 aur 9 Prism mein steel gate aur grill delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/gates-grills-price-in-lahore/">Gate grill ki maloomat dekhein</a></p>
""",
    },
    {
        "slug": "sanitary-rate-lahore-guide",
        "title": f"Sanitary Rate in Lahore — Commode aur Basin Set",
        "desc": "Lahore mein commode aur basin set ki maloomat, choose karne ka tareeqa aur DHA delivery.",
        "img": "cat-sanitary",
        "body": f"""
<p>Commode aur basin set ka rate brand aur design par hota hai, final rate pasand confirm kar ke call par milta hai. Maloomat ke liye hamara <a href="/sanitary-price-in-lahore/">sanitary price in Lahore</a> wala page dekhein.</p>
<h2>Sanitary lete waqt kya dekhein?</h2>
<ul>
<li><b>Size:</b> Bathroom ki jagah naap kar commode ka size choose karein.</li>
<li><b>Fitting:</b> Flush tank aur fitting shamil hai ya alag, order se pehle confirm karein.</li>
<li><b>Glaze:</b> Saaf aur chamakdar glaze wali sanitary zyada der saaf rehti hai.</li>
</ul>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 7, 8 aur 9 Prism mein sanitary delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/sanitary-price-in-lahore/">Sanitary ki maloomat dekhein</a></p>
""",
    },
    {
        "slug": "bajri-rate-lahore-guide",
        "title": f"Bajri Rate in Lahore — 1/2 aur 3/4 Inch, {RATES_DATE}",
        "desc": "Lahore mein bajri ka rate per trolley, 1/2 aur 3/4 inch ka farq aur DHA mein delivery ki maloomat.",
        "img": "cat-bajri",
        "body": f"""
<p>Lahore mein {RATES_DATE} ke rates ke mutabiq bajri ka rate <b>{fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley</b> hai. Taaza rate aur tamam sizes ke liye hamara <a href="/bajri-sand-price-in-lahore/">bajri price in Lahore</a> wala page dekhein, wahan rate table roz ki maloomat ke saath hai.</p>
<h2>1/2 inch ya 3/4 inch bajri?</h2>
<p>Slab aur beam ki concrete ke liye aam tor par 3/4 inch bajri istemal hoti hai, jab ke 1/2 inch bajri patli concrete, plaster ke neeche ki teh aur chhote kaamon mein zyada chalti hai. Kaunsa size aap ke kaam ke liye theek hai, ye mistri ya engineer se confirm kar ke order karein, ghalat size se concrete ki mazbooti par farq par sakta hai.</p>
<h2>Bajri lete waqt kya check karein?</h2>
<ul>
<li><b>Saaf bajri:</b> Bajri mein mitti aur dust zyada ho to cement zyada lagta hai aur pakar kamzor hoti hai.</li>
<li><b>Size aik jaisa:</b> Aik trolley mein size mila jula ho to concrete mein khaali jagah reh sakti hai.</li>
<li><b>Rate pehle confirm:</b> Order se pehle rate aur transport WhatsApp par confirm kar lein, taake site par koi surprise na ho.</li>
</ul>
<h2>DHA Lahore mein delivery</h2>
<p>BuildMart DHA Phase 7, Phase 8 aur Phase 9 Prism samait Lahore bhar mein bajri site par deliver karta hai. Apne area ka rate dekhne ke liye <a href="/bajri-sand-price-in-lahore/">bajri price in Lahore</a> page par jayein ya seedha call karein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 7, 8 aur 9 Prism mein bajri delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/bajri-sand-price-in-lahore/">Bajri ka rate dekhein</a></p>
""",
    },
    {
        "slug": "eent-rate-lahore-guide",
        "title": f"Eent Rate in Lahore — A-Class Bricks, {RATES_DATE}",
        "desc": "Lahore mein A-Class eent ka rate per 1000, achhi eent pehchanne ka tareeqa aur DHA delivery.",
        "img": "cat-bricks",
        "body": f"""
<p>Lahore mein {RATES_DATE} ke rates ke mutabiq A-Class eent ka site rate <b>{fmt(prod("bricks", "bricks-a-class")["price"])} per 1000</b> hai, final rate order se pehle call par confirm hota hai. Tamam types ke rates ke liye hamara <a href="/bricks-price-in-lahore/">bricks price in Lahore</a> wala page dekhein.</p>
<h2>A-Class eent kaise pehchanein?</h2>
<ul>
<li><b>Rang:</b> Achhi paki hui eent ka rang gehra surkh hota hai, kachi eent peeli ya halki dikhti hai.</li>
<li><b>Awaaz:</b> Do eenton ko aapas mein bajayein, saaf ghanti jaisi awaaz achhi pakai ki nishani hai.</li>
<li><b>Kinare:</b> Kinare seedhe aur saaf hon, zyada tooti hui eent mazbooti kam karti hai.</li>
<li><b>Paani:</b> Eent paani mein zyada der tak bulbulay chhore to andar khaali jagah zyada ho sakti hai.</li>
</ul>
<h2>Kitni eent chahiye?</h2>
<p>Deewar ki motai aur lambai par eent ki tadaad depend karti hai. Andaza lagane ke liye <a href="/cost-calculator.html">Cost Calculator</a> istemal karein, phir quantity ke hisaab se final rate call par confirm kar lein.</p>
<h2>DHA Lahore mein delivery</h2>
<p>BuildMart DHA Phase 7, Phase 8 aur Phase 9 Prism samait Lahore bhar mein eent site par deliver karta hai. Taaza rate ke liye <a href="/bricks-price-in-lahore/">bricks price in Lahore</a> page dekhein ya seedha call karein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 7, 8 aur 9 Prism mein eent delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/bricks-price-in-lahore/">Eent ka rate dekhein</a></p>
""",
    },
    {
        "slug": "cement-rate-today-lahore",
        "title": f"Cement Rate Today in Lahore — {RATES_DATE}",
        "desc": "Lahore mein 50 kg cement bag ke aaj ke rates — Maple Leaf, DG Khan, Bestway, Lucky aur Fauji.",
        "img": "cat-cement",
        "body": f"""
<p>Lahore mein {RATES_DATE} ke rates ke mutabiq 50 kg cement bag ka rate brand ke hisaab se <b>{CEMENT_MIN} se {CEMENT_MAX}</b> ke darmiyan hai. Neeche tamam brands ke rates hain — ye Lahore market rates hain.</p>
<table class="rate-table"><thead><tr><th>Brand</th><th>Pack</th><th>Rate</th></tr></thead><tbody>{cement_rows()}</tbody></table>
<h2>Cement ke rates kyun badalte hain?</h2>
<p>Cement ka rate fuel, transport aur demand ke saath badalta hai. Aik haftay mein rate kai baar upar neeche ho sakta hai — is liye bulk order se pehle hamesha aaj ka rate confirm karein. BuildMart par order se pehle rate WhatsApp par reconfirm hota hai.</p>
<h2>Kaunsa cement lein?</h2>
<p>Ghar ki tameer ke liye OPC 43 ya 53 grade aam tor par istemal hota hai. Maple Leaf, DG Khan aur Bestway Lahore mein sab se zyada bikte hain. Sulphate Resistant (SRC) cement un jagah ke liye hai jahan zameen mein namak ya seepage ka masla ho.</p>
<p><a class="btn btn-blue" href="/cement-price-in-lahore/">Cement shop karein</a></p>
""",
    },
    {
        "slug": "sarya-rate-per-ton-lahore",
        "title": f"Sarya Rate Per Ton in Lahore — Grade 60, {RATES_DATE}",
        "desc": "Grade 60 sarya ka aaj ka rate Lahore mein — per ton aur per kg, 3/8, 1/2 aur 5/8 inch.",
        "img": "cat-sarya",
        "body": f"""
<p>Lahore mein {RATES_DATE} ke rates ke mutabiq Grade 60 sarya ka rate size ke hisaab se <b>{SARYA_MIN} se {SARYA_MAX} per ton</b> hai. Sarya wazan ke hisaab se bikta hai — aik ton 1,000 kg hota hai.</p>
<table class="rate-table"><thead><tr><th>Size</th><th>Per Ton</th><th>Per Kg</th></tr></thead><tbody>{sarya_rows()}</tbody></table>
<h2>Grade 60 kyun?</h2>
<p>Grade 60 deformed steel bar columns, beams aur slabs ke liye standard hai. Grade 40 sasta hota hai lekin columns aur beams ke liye Grade 60 hi lein. Sarya khareedte waqt mill test certificate aur bar par brand ki embossing zaroor check karein.</p>
<h2>Kitna sarya chahiye?</h2>
<p>Grey structure ke liye aam andaza 3.2 kg per sq ft covered area hai. Apne ghar ka andaza lagane ke liye <a href="/cost-calculator.html">Cost Calculator</a> istemal karein.</p>
<p><a class="btn btn-blue" href="/sarya-price-in-lahore/">Sarya shop karein</a></p>
""",
    },
    {
        "slug": "how-to-choose-floor-tiles",
        "title": "Floor Tiles Kaise Choose Karein — Types aur Rates",
        "desc": "Local ceramic, porcelain aur imported tiles — farq, rates per sq ft aur choose karne ka tareeqa.",
        "img": "cat-tiles",
        "body": f"""
<p>Floor tiles choose karte waqt sab se pehle jagah dekhein — lounge aur bedrooms ke liye ceramic theek hai, jab ke bahar ya zyada chalne wali jagah ke liye porcelain behtar hai.</p>
<h2>Lahore mein tiles ke rates (per sq ft)</h2>
<ul>
<li><b>Local Ceramic:</b> {fmt(prod("tiles", "floor-tiles-local-ceramic")["price"])} – {fmt(prod("tiles", "floor-tiles-local-ceramic")["price_max"])} per sq ft</li>
<li><b>Local Porcelain:</b> {fmt(prod("tiles", "floor-tiles-local-porcelain")["price"])} – {fmt(prod("tiles", "floor-tiles-local-porcelain")["price_max"])} per sq ft</li>
<li><b>Wall Tiles (Kitchen / Bathroom):</b> {fmt(prod("tiles", "wall-tiles")["price"])} – {fmt(prod("tiles", "wall-tiles")["price_max"])} per sq ft</li>
<li><b>Imported Porcelain:</b> {fmt(prod("tiles", "imported-porcelain-tiles")["price"])} – {fmt(prod("tiles", "imported-porcelain-tiles")["price_max"])} per sq ft</li>
</ul>
<h2>Choose karne ke 3 usool</h2>
<ul>
<li><b>Size:</b> Bare rooms mein bare tiles (24x24) achhe lagte hain, chhote bathroom mein chhote.</li>
<li><b>Finish:</b> Bathroom aur kitchen mein matt ya anti-skid finish lein, glossy par phisalne ka khatra hota hai.</li>
<li><b>Shade:</b> Aik hi lot ki tiles lein — alag lot mein shade ka halka farq aa sakta hai.</li>
</ul>
<p>Apni pasand ki design WhatsApp par bhej kar rate lein — final rate design aur quantity par depend karta hai.</p>
<p><a class="btn btn-blue" href="/tiles-price-in-lahore/">Tiles shop karein</a></p>
""",
    },
    {
        "slug": "building-material-dha-phase-7-guide",
        "title": f"Building Material in DHA Phase 7 Lahore — Rates Guide, {RATES_DATE}",
        "desc": "DHA Phase 7 Lahore mein cement, sarya, eent, bajri aur rait ke rates aur site delivery ki guide.",
        "img": "cat-paint",
        "body": f"""
<p>DHA Phase 7 mein 5 marla se 2 kanal tak ghar ban rahe hain aur nayi construction zoron par hai. Hamari dukaan Chachowali Road se qareeb hai, is liye Phase 7 ki delivery aam tor par jaldi ho jati hai. Tamam rates aik jagah dekhne ke liye hamara <a href="/building-material-dha-phase-7-lahore/">Building Material in DHA Phase 7 Lahore</a> wala page dekhein.</p>
<h2>DHA Phase 7 ke rates, {RATES_DATE}</h2>
<ul>
<li><b>Cement:</b> Maple Leaf OPC {fmt(prod("cement", "maple-leaf-opc-50kg")["price"])} per 50 kg bag, DG Khan {fmt(prod("cement", "dg-khan-opc-50kg")["price"])} aur Bestway {fmt(prod("cement", "bestway-opc-53-50kg")["price"])}.</li>
<li><b>Sarya Grade 60:</b> {fmt(prod("sarya", "sarya-grade60-3-8-inch")["price"])} per ton se shuru, size ke hisaab se rate badalta hai.</li>
<li><b>Eent A-Class:</b> {fmt(prod("bricks", "bricks-a-class")["price"])} per 1000, final rate call par confirm hota hai.</li>
<li><b>Bajri:</b> {fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley aur Ravi rait {fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley.</li>
</ul>
<h2>Order se pehle ye confirm karein</h2>
<p>Rate, quantity aur transport teeno WhatsApp par likh kar confirm karein. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye purani list par order na karein. Taaza maloomat ke liye <a href="/building-material-dha-phase-7-lahore/">Building Material in DHA Phase 7 Lahore</a> page par jayein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 7 mein cement, sarya, eent, bajri aur rait ki delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/building-material-dha-phase-7-lahore/">DHA Phase 7 ke rates dekhein</a></p>
""",
    },
    {
        "slug": "building-material-dha-phase-8-guide",
        "title": f"Building Material in DHA Phase 8 Lahore — Rates Guide, {RATES_DATE}",
        "desc": "DHA Phase 8 Lahore mein cement, sarya, eent, bajri aur rait ke rates aur site delivery ki guide.",
        "img": "cat-blocks",
        "body": f"""
<p>DHA Phase 8 hamaray sab se qareeb phases mein se hai, Ismailpura side se lagta hai. Qareeb honay ki wajah se chhota order bhi asaani se site par pahuncha diya jata hai, phir bhi rate pehle confirm karein. Tamam rates aik jagah dekhne ke liye hamara <a href="/building-material-dha-phase-8-lahore/">Building Material in DHA Phase 8 Lahore</a> wala page dekhein.</p>
<h2>DHA Phase 8 ke rates, {RATES_DATE}</h2>
<ul>
<li><b>Cement:</b> Maple Leaf OPC {fmt(prod("cement", "maple-leaf-opc-50kg")["price"])} per 50 kg bag, DG Khan {fmt(prod("cement", "dg-khan-opc-50kg")["price"])} aur Bestway {fmt(prod("cement", "bestway-opc-53-50kg")["price"])}.</li>
<li><b>Sarya Grade 60:</b> {fmt(prod("sarya", "sarya-grade60-3-8-inch")["price"])} per ton se shuru, size ke hisaab se rate badalta hai.</li>
<li><b>Eent A-Class:</b> {fmt(prod("bricks", "bricks-a-class")["price"])} per 1000, final rate call par confirm hota hai.</li>
<li><b>Bajri:</b> {fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley aur Ravi rait {fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley.</li>
</ul>
<h2>Order se pehle ye confirm karein</h2>
<p>Rate, quantity aur transport teeno WhatsApp par likh kar confirm karein. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye purani list par order na karein. Taaza maloomat ke liye <a href="/building-material-dha-phase-8-lahore/">Building Material in DHA Phase 8 Lahore</a> page par jayein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 8 mein cement, sarya, eent, bajri aur rait ki delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/building-material-dha-phase-8-lahore/">DHA Phase 8 ke rates dekhein</a></p>
""",
    },
    {
        "slug": "building-material-dha-phase-9-prism-guide",
        "title": f"Building Material in DHA Phase 9 Prism Lahore — Rates Guide, {RATES_DATE}",
        "desc": "DHA Phase 9 Prism Lahore mein cement, sarya, eent, bajri aur rait ke rates aur site delivery ki guide.",
        "img": "cat-gate",
        "body": f"""
<p>DHA Phase 9 Prism naya phase hai jahan plots par construction ab tez ho rahi hai. Naye phase mein site tak rasta aur plot ki location pehle share kar dein taake trolley ko dhundna na pare. Tamam rates aik jagah dekhne ke liye hamara <a href="/building-material-dha-phase-9-prism-lahore/">Building Material in DHA Phase 9 Prism Lahore</a> wala page dekhein.</p>
<h2>DHA Phase 9 Prism ke rates, {RATES_DATE}</h2>
<ul>
<li><b>Cement:</b> Maple Leaf OPC {fmt(prod("cement", "maple-leaf-opc-50kg")["price"])} per 50 kg bag, DG Khan {fmt(prod("cement", "dg-khan-opc-50kg")["price"])} aur Bestway {fmt(prod("cement", "bestway-opc-53-50kg")["price"])}.</li>
<li><b>Sarya Grade 60:</b> {fmt(prod("sarya", "sarya-grade60-3-8-inch")["price"])} per ton se shuru, size ke hisaab se rate badalta hai.</li>
<li><b>Eent A-Class:</b> {fmt(prod("bricks", "bricks-a-class")["price"])} per 1000, final rate call par confirm hota hai.</li>
<li><b>Bajri:</b> {fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley aur Ravi rait {fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley.</li>
</ul>
<h2>Order se pehle ye confirm karein</h2>
<p>Rate, quantity aur transport teeno WhatsApp par likh kar confirm karein. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye purani list par order na karein. Taaza maloomat ke liye <a href="/building-material-dha-phase-9-prism-lahore/">Building Material in DHA Phase 9 Prism Lahore</a> page par jayein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 9 Prism mein cement, sarya, eent, bajri aur rait ki delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/building-material-dha-phase-9-prism-lahore/">DHA Phase 9 Prism ke rates dekhein</a></p>
""",
    },
    {
        "slug": "building-material-dha-phase-1-guide",
        "title": f"Building Material in DHA Phase 1 Lahore — Rates Guide, {RATES_DATE}",
        "desc": "DHA Phase 1 Lahore mein cement, sarya, eent, bajri aur rait ke rates aur site delivery ki guide.",
        "img": "cat-cement",
        "body": f"""
<p>DHA Phase 1 DHA ka sab se purana aur abad phase hai, yahan purane gharon ki renovation, extension aur nayi construction ka kaam saal bhar chalta rehta hai. Renovation ka chhota order ho ya poora grey structure, hamari dukaan Chachowali Road, Lahore se material seedha aap ki site par deliver hota hai. Tamam rates aik jagah dekhne ke liye hamara <a href="/building-material-dha-phase-1-lahore/">Building Material in DHA Phase 1 Lahore</a> wala page dekhein.</p>
<h2>DHA Phase 1 ke rates, {RATES_DATE}</h2>
<ul>
<li><b>Cement:</b> Maple Leaf OPC {fmt(prod("cement", "maple-leaf-opc-50kg")["price"])} per 50 kg bag, DG Khan {fmt(prod("cement", "dg-khan-opc-50kg")["price"])} aur Bestway {fmt(prod("cement", "bestway-opc-53-50kg")["price"])}.</li>
<li><b>Sarya Grade 60:</b> {fmt(prod("sarya", "sarya-grade60-3-8-inch")["price"])} per ton se shuru, size ke hisaab se rate badalta hai.</li>
<li><b>Eent A-Class:</b> {fmt(prod("bricks", "bricks-a-class")["price"])} per 1000, final rate call par confirm hota hai.</li>
<li><b>Bajri:</b> {fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley aur Ravi rait {fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley.</li>
</ul>
<h2>Order se pehle ye confirm karein</h2>
<p>Rate, quantity aur transport teeno WhatsApp par likh kar confirm karein. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye purani list par order na karein. Taaza maloomat ke liye <a href="/building-material-dha-phase-1-lahore/">Building Material in DHA Phase 1 Lahore</a> page par jayein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 1 mein cement, sarya, eent, bajri aur rait ki delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/building-material-dha-phase-1-lahore/">DHA Phase 1 ke rates dekhein</a></p>
""",
    },
    {
        "slug": "building-material-dha-phase-2-guide",
        "title": f"Building Material in DHA Phase 2 Lahore — Rates Guide, {RATES_DATE}",
        "desc": "DHA Phase 2 Lahore mein cement, sarya, eent, bajri aur rait ke rates aur site delivery ki guide.",
        "img": "cat-bricks",
        "body": f"""
<p>DHA Phase 2 aik mukammal abad phase hai jahan gharon ki renovation, upper portion aur extension ka kaam aam hai. Hamari dukaan Chachowali Road, Lahore par hai aur Phase 2 hamari delivery range mein hai, is liye order se pehle rate aur transport confirm kar ke delivery site par bheji jati hai. Tamam rates aik jagah dekhne ke liye hamara <a href="/building-material-dha-phase-2-lahore/">Building Material in DHA Phase 2 Lahore</a> wala page dekhein.</p>
<h2>DHA Phase 2 ke rates, {RATES_DATE}</h2>
<ul>
<li><b>Cement:</b> Maple Leaf OPC {fmt(prod("cement", "maple-leaf-opc-50kg")["price"])} per 50 kg bag, DG Khan {fmt(prod("cement", "dg-khan-opc-50kg")["price"])} aur Bestway {fmt(prod("cement", "bestway-opc-53-50kg")["price"])}.</li>
<li><b>Sarya Grade 60:</b> {fmt(prod("sarya", "sarya-grade60-3-8-inch")["price"])} per ton se shuru, size ke hisaab se rate badalta hai.</li>
<li><b>Eent A-Class:</b> {fmt(prod("bricks", "bricks-a-class")["price"])} per 1000, final rate call par confirm hota hai.</li>
<li><b>Bajri:</b> {fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley aur Ravi rait {fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley.</li>
</ul>
<h2>Order se pehle ye confirm karein</h2>
<p>Rate, quantity aur transport teeno WhatsApp par likh kar confirm karein. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye purani list par order na karein. Taaza maloomat ke liye <a href="/building-material-dha-phase-2-lahore/">Building Material in DHA Phase 2 Lahore</a> page par jayein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 2 mein cement, sarya, eent, bajri aur rait ki delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/building-material-dha-phase-2-lahore/">DHA Phase 2 ke rates dekhein</a></p>
""",
    },
    {
        "slug": "building-material-dha-phase-3-guide",
        "title": f"Building Material in DHA Phase 3 Lahore — Rates Guide, {RATES_DATE}",
        "desc": "DHA Phase 3 Lahore mein cement, sarya, eent, bajri aur rait ke rates aur site delivery ki guide.",
        "img": "cat-bajri",
        "body": f"""
<p>DHA Phase 3 Y Block market ke gird abad area hai, yahan residential gharon ke saath commercial construction aur renovation bhi hoti rehti hai. Bulk order ho ya chhota, BuildMart Chachowali Road, Lahore se rate pehle tay kar ke material seedha site par deliver karta hai. Tamam rates aik jagah dekhne ke liye hamara <a href="/building-material-dha-phase-3-lahore/">Building Material in DHA Phase 3 Lahore</a> wala page dekhein.</p>
<h2>DHA Phase 3 ke rates, {RATES_DATE}</h2>
<ul>
<li><b>Cement:</b> Maple Leaf OPC {fmt(prod("cement", "maple-leaf-opc-50kg")["price"])} per 50 kg bag, DG Khan {fmt(prod("cement", "dg-khan-opc-50kg")["price"])} aur Bestway {fmt(prod("cement", "bestway-opc-53-50kg")["price"])}.</li>
<li><b>Sarya Grade 60:</b> {fmt(prod("sarya", "sarya-grade60-3-8-inch")["price"])} per ton se shuru, size ke hisaab se rate badalta hai.</li>
<li><b>Eent A-Class:</b> {fmt(prod("bricks", "bricks-a-class")["price"])} per 1000, final rate call par confirm hota hai.</li>
<li><b>Bajri:</b> {fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley aur Ravi rait {fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley.</li>
</ul>
<h2>Order se pehle ye confirm karein</h2>
<p>Rate, quantity aur transport teeno WhatsApp par likh kar confirm karein. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye purani list par order na karein. Taaza maloomat ke liye <a href="/building-material-dha-phase-3-lahore/">Building Material in DHA Phase 3 Lahore</a> page par jayein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 3 mein cement, sarya, eent, bajri aur rait ki delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/building-material-dha-phase-3-lahore/">DHA Phase 3 ke rates dekhein</a></p>
""",
    },
    {
        "slug": "building-material-dha-phase-4-guide",
        "title": f"Building Material in DHA Phase 4 Lahore — Rates Guide, {RATES_DATE}",
        "desc": "DHA Phase 4 Lahore mein cement, sarya, eent, bajri aur rait ke rates aur site delivery ki guide.",
        "img": "cat-sarya",
        "body": f"""
<p>DHA Phase 4 mein bare ghar aur commercial plots par construction aur renovation ka kaam musalsal chalta hai. Grey structure ka bulk order ho ya finishing ka chhota saman, BuildMart Chachowali Road, Lahore se rate aur transport pehle confirm kar ke material site par deliver karta hai. Tamam rates aik jagah dekhne ke liye hamara <a href="/building-material-dha-phase-4-lahore/">Building Material in DHA Phase 4 Lahore</a> wala page dekhein.</p>
<h2>DHA Phase 4 ke rates, {RATES_DATE}</h2>
<ul>
<li><b>Cement:</b> Maple Leaf OPC {fmt(prod("cement", "maple-leaf-opc-50kg")["price"])} per 50 kg bag, DG Khan {fmt(prod("cement", "dg-khan-opc-50kg")["price"])} aur Bestway {fmt(prod("cement", "bestway-opc-53-50kg")["price"])}.</li>
<li><b>Sarya Grade 60:</b> {fmt(prod("sarya", "sarya-grade60-3-8-inch")["price"])} per ton se shuru, size ke hisaab se rate badalta hai.</li>
<li><b>Eent A-Class:</b> {fmt(prod("bricks", "bricks-a-class")["price"])} per 1000, final rate call par confirm hota hai.</li>
<li><b>Bajri:</b> {fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley aur Ravi rait {fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley.</li>
</ul>
<h2>Order se pehle ye confirm karein</h2>
<p>Rate, quantity aur transport teeno WhatsApp par likh kar confirm karein. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye purani list par order na karein. Taaza maloomat ke liye <a href="/building-material-dha-phase-4-lahore/">Building Material in DHA Phase 4 Lahore</a> page par jayein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 4 mein cement, sarya, eent, bajri aur rait ki delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/building-material-dha-phase-4-lahore/">DHA Phase 4 ke rates dekhein</a></p>
""",
    },
    {
        "slug": "building-material-dha-phase-5-guide",
        "title": f"Building Material in DHA Phase 5 Lahore — Rates Guide, {RATES_DATE}",
        "desc": "DHA Phase 5 Lahore mein cement, sarya, eent, bajri aur rait ke rates aur site delivery ki guide.",
        "img": "cat-sand",
        "body": f"""
<p>DHA Phase 5 abad phase hai jahan purane gharon ki renovation, upper portion aur nayi construction teeno ka kaam hota hai. Hamari dukaan Chachowali Road, Lahore par hai, is liye Phase 5 ke order rate confirm honay ke baad seedha site par bheje jate hain. Tamam rates aik jagah dekhne ke liye hamara <a href="/building-material-dha-phase-5-lahore/">Building Material in DHA Phase 5 Lahore</a> wala page dekhein.</p>
<h2>DHA Phase 5 ke rates, {RATES_DATE}</h2>
<ul>
<li><b>Cement:</b> Maple Leaf OPC {fmt(prod("cement", "maple-leaf-opc-50kg")["price"])} per 50 kg bag, DG Khan {fmt(prod("cement", "dg-khan-opc-50kg")["price"])} aur Bestway {fmt(prod("cement", "bestway-opc-53-50kg")["price"])}.</li>
<li><b>Sarya Grade 60:</b> {fmt(prod("sarya", "sarya-grade60-3-8-inch")["price"])} per ton se shuru, size ke hisaab se rate badalta hai.</li>
<li><b>Eent A-Class:</b> {fmt(prod("bricks", "bricks-a-class")["price"])} per 1000, final rate call par confirm hota hai.</li>
<li><b>Bajri:</b> {fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley aur Ravi rait {fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley.</li>
</ul>
<h2>Order se pehle ye confirm karein</h2>
<p>Rate, quantity aur transport teeno WhatsApp par likh kar confirm karein. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye purani list par order na karein. Taaza maloomat ke liye <a href="/building-material-dha-phase-5-lahore/">Building Material in DHA Phase 5 Lahore</a> page par jayein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 5 mein cement, sarya, eent, bajri aur rait ki delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/building-material-dha-phase-5-lahore/">DHA Phase 5 ke rates dekhein</a></p>
""",
    },
    {
        "slug": "building-material-dha-phase-6-guide",
        "title": f"Building Material in DHA Phase 6 Lahore — Rates Guide, {RATES_DATE}",
        "desc": "DHA Phase 6 Lahore mein cement, sarya, eent, bajri aur rait ke rates aur site delivery ki guide.",
        "img": "cat-tiles",
        "body": f"""
<p>DHA Phase 6 mein 1 kanal aur us se bare gharon ki construction ke saath renovation ka kaam bhi aam hai. Bulk quantity par rate pehle tay karna zaroori hai taake transport ke saath total kharcha wazeh ho, aur BuildMart Chachowali Road, Lahore se delivery site tak hoti hai. Tamam rates aik jagah dekhne ke liye hamara <a href="/building-material-dha-phase-6-lahore/">Building Material in DHA Phase 6 Lahore</a> wala page dekhein.</p>
<h2>DHA Phase 6 ke rates, {RATES_DATE}</h2>
<ul>
<li><b>Cement:</b> Maple Leaf OPC {fmt(prod("cement", "maple-leaf-opc-50kg")["price"])} per 50 kg bag, DG Khan {fmt(prod("cement", "dg-khan-opc-50kg")["price"])} aur Bestway {fmt(prod("cement", "bestway-opc-53-50kg")["price"])}.</li>
<li><b>Sarya Grade 60:</b> {fmt(prod("sarya", "sarya-grade60-3-8-inch")["price"])} per ton se shuru, size ke hisaab se rate badalta hai.</li>
<li><b>Eent A-Class:</b> {fmt(prod("bricks", "bricks-a-class")["price"])} per 1000, final rate call par confirm hota hai.</li>
<li><b>Bajri:</b> {fmt(prod("bajri-sand", "bajri-half-inch")["price"])} per trolley aur Ravi rait {fmt(prod("bajri-sand", "sand-ravi")["price"])} per trolley.</li>
</ul>
<h2>Order se pehle ye confirm karein</h2>
<p>Rate, quantity aur transport teeno WhatsApp par likh kar confirm karein. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye purani list par order na karein. Taaza maloomat ke liye <a href="/building-material-dha-phase-6-lahore/">Building Material in DHA Phase 6 Lahore</a> page par jayein.</p>
<p>BuildMart, Chachowali Road, Lahore se DHA Phase 6 mein cement, sarya, eent, bajri aur rait ki delivery hoti hai. Order ke liye call ya WhatsApp karein: <a href="tel:+923055166504">0305 5166504</a>.</p>
<p><a class="btn btn-blue" href="/building-material-dha-phase-6-lahore/">DHA Phase 6 ke rates dekhein</a></p>
""",
    },
]


def blog_cards_html():
    cards = ""
    for b in BLOG_POSTS:
        cards += f"""<article class="blog-card">
  <a href="/blog/{b['slug']}/"><img src="{asset_url(b['img'])}" alt="{esc(b['title'])}" loading="lazy"></a>
  <div class="blog-body"><h3><a href="/blog/{b['slug']}/">{esc(b['title'])}</a></h3><p>{esc(b['desc'])}</p>
  <p style="margin-top:10px"><a href="/blog/{b['slug']}/">Parhein &rarr;</a></p></div>
</article>"""
    return cards

BEST_SELLERS = [
    ("cement", "maple-leaf-opc-50kg"),
    ("cement", "dg-khan-opc-50kg"),
    ("sarya", "sarya-grade60-1-2-inch"),
    ("bricks", "bricks-a-class"),
    ("bajri-sand", "bajri-half-inch"),
    ("bajri-sand", "sand-ravi"),
    ("paint", "berger-robbialac-plastic-emulsion"),
    ("paint", "diamond-ace-plastic-emulsion"),
]


def build_homepage():
    cats_html = "".join(category_tile(c) for c in CATS)
    best = "".join(product_card(CAT_BY_SLUG[s], prod(s, ps)) for s, ps in BEST_SELLERS)
    all_cards = "".join(product_card(c, p) for c, p in ALL_PRODUCTS)
    area_cards = "".join(
        f'<a class="area-card" href="/{a["slug"]}/"><b>{esc(a["name"])}</b>'
        f'<span>Cement, sarya, eent, bajri aur sand — aaj ke rates, site par delivery.</span>'
        f'<em>Rates dekhein &rarr;</em></a>'
        for a in sorted(AREAS, key=lambda x: x["name"])
    )
    body = hero_section() + search_section() + f"""
<section class="section"><div class="wrap">
  <h2>Categories</h2>
  <p class="sub">Har category ka apna page — rates ke saath.</p>
  <div class="cat-grid">{cats_html}</div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap">
  <h2>Best Sellers</h2>
  <p class="sub">Lahore mein sab se zyada mangwaya jaane wala material — aaj ke rates. Taaza rates dekhein: <a href="/cement-price-in-lahore/">cement price in Lahore</a>, <a href="/sarya-price-in-lahore/">sarya price in Lahore</a>, <a href="/bricks-price-in-lahore/">bricks price in Lahore</a> aur <a href="/bajri-sand-price-in-lahore/">bajri price in Lahore</a>.</p>
  <div class="prod-grid">{best}</div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap">
  <h2>Order kaise karein — 3 steps</h2>
  <div class="steps">
    <div class="step"><div class="num">1</div><h3>Material chunein</h3><p>Product chunein aur call karein, ya seedha WhatsApp par likhein.</p></div>
    <div class="step"><div class="num">2</div><h3>WhatsApp par order bhejein</h3><p>WhatsApp par naam, phone aur delivery address likhein — order ek WhatsApp message mein jayega.</p></div>
    <div class="step"><div class="num">3</div><h3>Rate confirm, phir delivery</h3><p>Rate aur transport WhatsApp par reconfirm hoga. Bulk par 50% advance, halki cheezon par COD. Delivery seedha site par.</p></div>
  </div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap">
  <div class="trust-strip">
    <div><b>Lahore delivery</b><span>Poora Lahore aur nearby areas — DHA, Bahria, Gulberg, Johar Town, Cantt aur aas paas.</span></div>
    <div><b>Rates roz update</b><span>Rates updated {RATES_DATE}. Cement aur sarya ke rates haftay mein kai baar badal sakte hain.</span></div>
    <div><b>WhatsApp reconfirm</b><span>Har order se pehle rate aur transport WhatsApp par confirm hota hai — koi surprise nahi.</span></div>
  </div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap">
  <h2>DHA Areas Mein Delivery</h2>
  <p class="sub">DHA ke har phase ke liye building material — apna phase chunein, rates dekhein, call ya WhatsApp par order karein.</p>
  <div class="area-grid">{area_cards}</div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap">
  <h2>Blog — Rates aur Guides</h2>
  <p class="sub">Aaj ke rates aur material choose karne ki guides.</p>
  <div class="blog-grid">{blog_cards_html()}</div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap">
  <h2>Tamam Products</h2>
  <p class="sub"><span id="searchCount"></span></p>
  <div class="prod-grid" id="allProductsGrid">{all_cards}</div>
  <p class="empty-msg" id="searchEmpty">Koi product nahi mila — doosra lafz likh kar dekhein.</p>
  {rate_note()}
</div></section>"""
    schema = json.dumps({
        "@context": "https://schema.org", "@type": "LocalBusiness",
        "name": "BuildMart",
        "description": "Building materials supplier in Lahore — cement, sarya, eent, bajri, sand, paint, tiles aur sanitary. Aaj ke rates, site par delivery.",
        "url": DOMAIN + "/", "telephone": PHONE_TEL, "email": EMAIL,
        "image": DOMAIN + "/assets/logo.webp",
        "address": {"@type": "PostalAddress", "streetAddress": "Chachowali Road",
                    "addressLocality": "Lahore", "addressRegion": "Punjab", "addressCountry": "PK"},
        "areaServed": "Lahore",
        "openingHours": "Mo-Su 00:00-23:59",
        "hasMap": MAPS_URL,
    })
    body += f'<script type="application/ld+json">{schema}</script>'
    return page("Building Material in Lahore | BuildMart — Cement, Sarya",
                "Building material in Lahore aur building material near me — cement, sarya, eent, bajri, sand, paint aur tiles. Aaj ke rates, site par delivery, WhatsApp par order.",
                "/", "/", body)


def build_shop():
    sections = ""
    for c in CATS:
        cards = "".join(product_card(c, p) for p in c["products"])
        sections += f"""<section class="section" style="padding-top:0"><div class="wrap">
  <h2><a href="/{cat_url(c)}/">{esc(CAT_KEYWORD[c['slug']].capitalize())}</a></h2>
  <p class="sub">{esc(c['unit_note'])}</p>
  <div class="prod-grid">{cards}</div>
</div></section>"""
    body = page_head("Shop — All Building Materials", "Tamam products aik jagah — rates ke saath. Call karein ya WhatsApp par order karein.", '<a href="/">Home</a> &rsaquo; Shop') + sections + f'<div class="wrap">{rate_note()}</div>'
    return page("Shop — All Building Materials | BuildMart",
                "BuildMart shop — cement, sarya, eent, bajri, sand, paint, tiles aur sanitary. Aaj ke rates ke saath.",
                "/shop.html", "/shop.html", body, solid_header=True)


def build_rates():
    sections = ""
    for c in CATS:
        rows = ""
        for p in c["products"]:
            if p["price"] is None:
                price = '<span class="price-na">Rate WhatsApp par lein</span>'
            elif p.get("price2") is not None:
                price = f'{fmt(p["price"])} / {esc(p["unit"])} &middot; {fmt(p["price2"])} / {esc(p["unit2"])}'
            elif p.get("price_max") is not None:
                price = f'{fmt(p["price"])} – {fmt(p["price_max"])} / {esc(p["unit"])}'
            else:
                extra = f' ({fmt(p["per_kg"])} / kg)' if p.get("per_kg") is not None else ""
                price = f'{fmt(p["price"])} / {esc(p["unit"])}{extra}'
            rows += (f'<tr><td><a href="{product_url(cat_url(c), prod_url_slug(p))}">{esc(p["name"])}</a></td>'
                     f'<td>{esc(p["brand"])}</td><td>{esc(p["pack"])}</td><td class="num">{price}</td></tr>')
        sections += f"""<h2 style="margin-top:28px"><a href="/{cat_url(c)}/">{esc(CAT_KEYWORD[c['slug']].capitalize())}</a></h2>
<table class="rate-table"><thead><tr><th>Product</th><th>Brand</th><th>Pack</th><th>Rate</th></tr></thead><tbody>{rows}</tbody></table>"""
    body = page_head(f"Today's Rates — {RATES_DATE}", "Lahore market rates — tamam products aik jagah.", '<a href="/">Home</a> &rsaquo; Rates') + f'<div class="wrap">{rate_note()}{sections}<p style="margin-top:18px"><a class="btn btn-blue" href="/shop.html">Shop karein</a></p></div>'
    return page(f"Today's Rates Lahore — {RATES_DATE} | BuildMart",
                f"Building material rates Lahore {RATES_DATE} — cement, sarya, bricks, bajri, sand, paint aur tiles.",
                "/rates.html", "/rates.html", body, solid_header=True)


def bajri_faq():
    half = prod("bajri-sand", "bajri-half-inch")
    three = prod("bajri-sand", "bajri-three-quarter-inch")
    return [
        ("Lahore mein bajri ka rate kya hai?",
         f"Bajri price in Lahore is waqt 1/2 inch bajri {fmt(half['price'])} per trolley aur 3/4 inch bajri {fmt(three['price'])} per trolley hai. Rates updated {RATES_DATE}. Order se pehle final rate Call ya WhatsApp {PHONE_DISPLAY} par reconfirm kar lein."),
        ("1/2 inch aur 3/4 inch bajri mein kya farq hai, kaun si leni chahiye?",
         "1/2 inch bajri aam tor par slab, beam aur column ki concrete mein zyada istemal hoti hai kyunke mix achi tarah baithta hai. 3/4 inch bajri bhi concrete aur base ke kaam mein chalti hai. Kaun sa size aap ke kaam ke liye theek hai, ye apne thekedar ya engineer se confirm kar ke order karein."),
        ("Kya bajri DHA Phase 7, 8 aur 9 mein deliver hoti hai?",
         "Ji haan, BuildMart DHA Phase 7, Phase 8, Phase 9 Prism aur aas paas ke ilaqon mein bajri deliver karta hai. Delivery seedha aap ki site par hoti hai, transport ka kharcha alag se WhatsApp par confirm hota hai."),
        ("Bajri ka order kaise karun?",
         f"Call karein ya WhatsApp {PHONE_DISPLAY} par message bhejein. Bajri ka size, kitni trolley chahiye aur delivery ka address likhein. Rate aur transport confirm honay ke baad delivery bhej di jayegi."),
        ("Kya bajri ka rate badal sakta hai?",
         f"Ji, bajri price in Lahore market ke hisaab se badal sakta hai. Is page par rates {RATES_DATE} ke hain, is liye order se pehle taaza rate WhatsApp par reconfirm kar lein taake koi surprise na ho."),
    ]


CAT_SEO = {
    "cement": ("Cement ghar ki bunyad hai — slab, column, beam aur plaster, har jagah cement lagta hai. "
               "BuildMart par Maple Leaf, DG Khan, Bestway, Lucky aur Fauji OPC 50 kg bag mein milta hai, "
               "aur jahan sulphate wali mitti ya pani ka masla ho wahan ke liye Maple Leaf SRC bhi hai. "
               "Bag lete waqt packing date aur bag ki halat zaroor check karein, purana ya geela cement taqat kho deta hai.",
               "OPC aam construction ke liye hai. SRC (Sulphate Resistant) wahan istemal hota hai jahan mitti ya pani mein sulphate zyada ho, maslan nehar ya drain ke qareeb. Kaun sa cement aap ke kaam ke liye theek hai, ye apne thekedar ya engineer se confirm karein."),
    "sarya": ("Sarya ghar ke dhanchay ki jaan hai — column, beam aur slab ki taqat sarya se aati hai. "
              "BuildMart par Grade 60 sarya 3/8, 1/2 aur 5/8 inch mein per ton rate par milta hai. "
              "Sarya lete waqt grade aur wazan zaroor check karein, kam wazan wala sarya sasta lagta hai lekin taqat kam deta hai.",
              "Grade 60 ka matlab hai sarya ki yield strength 60,000 psi hai — ye aaj kal ghar ki construction ka standard grade hai. Hamesha Grade 60 hi lein aur mill ka tag ya wazan confirm kar ke order karein."),
    "bricks": ("Eent deewaron ka sab se bara kharcha hai, is liye eent rate in Lahore har ghar banane wala pehle poochhta hai. "
               "BuildMart par A-Class (Awwal), B-Class, Sum Sara aur Machine Pressed eent per 1000 pcs rate par milti hai. "
               "Achi eent ki pehchan: rang gehra surkh, kinare saaf, aur do eenton ko bajane par saaf awaz aaye.",
               "A-Class (Awwal) sab se achi quality hai — bahar wali aur load-bearing deewaron ke liye yehi leni chahiye. B-Class aur Sum Sara andar ki partition deewaron ya bharai mein chal sakti hai jahan taqat kam chahiye."),
    "paint": ("Paint ghar ka aakhri aur sab se nazar aane wala kaam hai. BuildMart par Berger, Dulux, Diamond, Brighto aur Nippon ke "
              "plastic emulsion, matt, weathercoat aur enamel gallon (4L) aur drummy (16L) dono pack mein milte hain. "
              "Paint se pehle deewar ki putty aur primer ka kaam theek ho to paint zyada arsa chalta hai.",
              "Andar ki deewaron ke liye plastic ya matt emulsion, bahar ki deewaron ke liye weathercoat ya weather defense, aur darwazon/khirkiyon ke liye enamel istemal hota hai. Shade card dekh kar rang choose karein, screen par rang asal se mukhtalif lag sakta hai."),
    "tiles": ("Tiles floor aur bathroom/kitchen ki finishing ka sab se aham hissa hain. BuildMart par local ceramic, local porcelain, "
              "wall tiles aur imported porcelain per sq ft rate par milti hain, rate design aur quality ke hisaab se hota hai. "
              "Tiles lete waqt 5-10% extra rakhein taake cutting aur tootne ki kami poori ho jaye.",
              "Ceramic tiles aam floor aur deewaron ke liye theek hain, porcelain zyada mazboot aur pani kam sokhti hai is liye bathroom aur zyada chalne wali jagah ke liye behtar hai. Imported porcelain ki finishing sab se achi hoti hai."),
    "blocks": ("Hollow blocks tez aur halki construction ke liye istemal hote hain — partition deewaren aur boundary ke liye acha option hain. "
               "BuildMart par 4 inch aur 6 inch hollow block per piece, marble chips white per cft aur binding wire per kg milti hai.",
               "4 inch block andar ki partition deewaron ke liye aur 6 inch block bahar ya zyada mazbooti wali deewar ke liye istemal hota hai. Block lete waqt kinare toote hue na hon, ye check kar lein."),
    "gates-grills": ("Steel gate aur window grill ghar ki hifazat aur look dono ke liye zaroori hain. "
                     "In ka rate design, lohay ki motai aur size par hota hai, is liye fixed rate ki bajaye measurement ke baad WhatsApp par rate diya jata hai.",
                     "Rate design (simple ya fancy), sheet/pipe ki motai aur total sq ft par depend karta hai. Apni jagah ka size aur pasandeeda design WhatsApp par bhejein, rate confirm kar diya jayega."),
    "sanitary": ("Sanitary mein commode set aur basin set bathroom ki bunyadi cheezen hain. "
                 "In ka rate brand aur design par hota hai, is liye fixed rate ki bajaye brand/design confirm kar ke WhatsApp par rate diya jata hai.",
                 "Rate brand, design aur quality par depend karta hai. Jo brand ya design chahiye wo WhatsApp par batayein ya photo bhejein, rate aur availability confirm kar di jayegi."),
}


def cat_faq(cat):
    kw = CAT_KEYWORD[cat["slug"]]
    priced = [q for q in cat["products"] if q["price"] is not None]
    if cat["slug"] == "bajri-sand":
        return bajri_faq()
    faq = []
    if priced:
        lo = min(q["price"] for q in priced); hi = max(q["price"] for q in priced)
        rng = fmt(lo) if lo == hi else f"{fmt(lo)} se {fmt(hi)}"
        faq.append((f"Lahore mein {kw.split(' price')[0]} ka rate kya hai?",
                    f"{kw.capitalize()} is waqt {rng} hai ({cat['unit_note']}). Rates updated {RATES_DATE}. "
                    f"Order se pehle final rate Call ya WhatsApp {PHONE_DISPLAY} par reconfirm kar lein."))
    else:
        faq.append((f"Lahore mein {kw.split(' price')[0]} ka rate kya hai?",
                    f"Is ka rate design aur size par hota hai, is liye fixed rate nahi diya jata. "
                    f"Call ya WhatsApp {PHONE_DISPLAY} par apni requirement batayein, rate confirm kar diya jayega."))
    if cat["slug"] == "cement":
        fauji = prod("cement", "fauji-opc-50kg")
        maple = prod("cement", "maple-leaf-opc-50kg")
        src = prod("cement", "maple-leaf-src-50kg")
        faq.append(("Lahore mein sab se kam rate wala cement kaun sa hai?",
                    f"BuildMart ki rates list mein Fauji OPC 50 kg bag {fmt(fauji['price'])} par sab se kam rate par hai, "
                    f"Maple Leaf OPC {fmt(maple['price'])} per bag hai. Rates updated {RATES_DATE}. "
                    f"Final rate order se pehle Call ya WhatsApp {PHONE_DISPLAY} par reconfirm kar lein."))
        faq.append(("Maple Leaf SRC cement ka rate kya hai?",
                    f"Maple Leaf SRC (Sulphate Resistant) 50 kg bag ka rate {fmt(src['price'])} hai, rates updated {RATES_DATE}. "
                    f"SRC wahan istemal hota hai jahan mitti ya pani mein sulphate zyada ho. Final rate Call ya WhatsApp {PHONE_DISPLAY} par confirm kar lein."))
    if cat["slug"] == "paint":
        defense = prod("paint", "diamond-weather-defense")
        faq.append(("Diamond Weather Sheet 16 liter price kya hai?",
                    f"Diamond Weather Sheet 16 liter ka rate BuildMart ki rates list mein listed nahi hai, is liye yahan koi andazay wala rate nahi diya gaya. "
                    f"Is ka final rate Call ya WhatsApp {PHONE_DISPLAY} par confirm kar lein. "
                    f"Agar aap ko Diamond Weather Defense (Exterior) chahiye to us ka drummy 16L rate {fmt(defense['price2'])} hai aur gallon 4L {fmt(defense['price'])} hai, rates updated {RATES_DATE}."))
        faq.append(("Paint ka 16 liter drummy lena behtar hai ya gallon?",
                    "Agar poora ghar ya bari deewaren paint karni hain to 16 liter drummy aam tor par gallon ke muqablay mein sasta parta hai. "
                    "Chhota kaam ya touch-up ho to gallon 4L kaafi hota hai. Quantity aur shade Call ya WhatsApp par confirm kar ke order karein."))
    if cat["slug"] in CAT_SEO:
        faq.append((f"{cat['name']} lete waqt kya check karna chahiye?", CAT_SEO[cat["slug"]][1]))
    faq.append(("Kya DHA Phase 7, 8 aur 9 mein delivery hoti hai?",
                "Ji haan, BuildMart DHA Phase 7, Phase 8, Phase 9 Prism aur aas paas ke ilaqon sameet poore Lahore mein deliver karta hai. "
                "Delivery seedha aap ki site par hoti hai, transport ka kharcha order se pehle WhatsApp par confirm hota hai."))
    faq.append(("Order kaise karun?",
                f"Call karein ya WhatsApp {PHONE_DISPLAY} par message bhejein — product, quantity aur delivery ka address likhein. "
                "Rate aur transport confirm honay ke baad delivery bhej di jayegi."))
    faq.append(("Kya rate badal sakta hai?",
                f"Ji, {kw} market ke hisaab se badal sakta hai. Is page par rates {RATES_DATE} ke hain, "
                "is liye order se pehle taaza rate WhatsApp par reconfirm kar lein taake koi surprise na ho."))
    return faq


def product_rate_text(p):
    if p["price"] is None:
        return "fixed rate listed nahi hai, rate design aur size par confirm hoga"
    if p.get("price2") is not None:
        return f"{fmt(p['price'])} / {p['unit']} aur {fmt(p['price2'])} / {p['unit2']}"
    if p.get("price_max") is not None:
        return f"{fmt(p['price'])} se {fmt(p['price_max'])} / {p['unit']}"
    extra = f" ({fmt(p['per_kg'])} / kg)" if p.get("per_kg") is not None else ""
    return f"{fmt(p['price'])} / {p['unit']}{extra}"


def cat_direct(cat):
    kw = CAT_KEYWORD[cat["slug"]]
    priced = [q for q in cat["products"] if q["price"] is not None]
    if not priced:
        return (f"<p><strong>Direct jawab:</strong> {esc(kw.capitalize())} ka fixed rate listed nahi hai kyunke rate design, size aur requirement par hota hai. "
                f"Apni requirement Call ya WhatsApp {PHONE_DISPLAY} par batayein, final rate aur delivery wahi confirm hoga. "
                f"Delivery DHA Phase 7, 8 aur 9 Prism sameet Lahore mein hoti hai.</p>")
    if cat["slug"] == "bajri-sand":
        rates = ", ".join(f"{esc(q['name'])} {product_rate_text(q)}" for q in priced)
        return (f"<p><strong>Direct jawab:</strong> {esc(kw.capitalize())} is waqt ye hai: {rates}. "
                f"Rates updated {RATES_DATE}. Final rate, trolley quantity aur transport Call ya WhatsApp {PHONE_DISPLAY} par confirm karein.</p>")
    if cat["slug"] == "blocks":
        rates = ", ".join(f"{esc(q['name'])} {product_rate_text(q)}" for q in priced)
        return (f"<p><strong>Direct jawab:</strong> {esc(kw.capitalize())} is waqt ye hai: {rates}. "
                f"Rates updated {RATES_DATE}. Final rate aur delivery Call ya WhatsApp {PHONE_DISPLAY} par confirm karein.</p>")
    lo = min(q["price"] for q in priced)
    hi = max(q.get("price_max") or q["price"] for q in priced)
    unit = priced[0]["unit"]
    rng = fmt(lo) if lo == hi else f"{fmt(lo)} se {fmt(hi)}"
    return (f"<p><strong>Direct jawab:</strong> {esc(kw.capitalize())} is waqt {rng} / {esc(unit)} hai ({esc(cat['unit_note'])}). "
            f"Rates updated {RATES_DATE}. Har product ka alag rate is page par diya hai, final rate aur delivery Call ya WhatsApp {PHONE_DISPLAY} par confirm karein.</p>")


def cat_extra(cat):
    """Roman Urdu content + FAQ + schema on the main keyword (category) page."""
    kw = CAT_KEYWORD[cat["slug"]]
    faq = cat_faq(cat)
    faq_html = "".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)
    graph = [{
        "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq],
    }]
    priced = [q for q in cat["products"] if q["price"] is not None]
    if priced:
        first = priced[0]
        graph.append({
            "@type": "Product", "name": first["name"],
            "image": DOMAIN + asset_url(CAT_IMAGE[cat["slug"]]),
            "description": f"{kw.capitalize()} — {fmt(first['price'])} / {first['unit']}. Rates updated {RATES_DATE}.",
            "brand": {"@type": "Brand", "name": first["brand"]},
            "offers": {"@type": "Offer", "url": f"{DOMAIN}/{cat_url(cat)}/",
                       "priceCurrency": "PKR", "price": first["price"],
                       "availability": "https://schema.org/InStock"},
        })
    schema = json.dumps({"@context": "https://schema.org", "@graph": graph})
    intro = ""
    if cat["slug"] == "cement":
        fauji = prod("cement", "fauji-opc-50kg")
        maple = prod("cement", "maple-leaf-opc-50kg")
        src = prod("cement", "maple-leaf-src-50kg")
        intro = (f"<p><strong>Direct jawab:</strong> Lahore mein cement price in Lahore is waqt 50 kg bag {fmt(fauji['price'])} se {fmt(src['price'])} tak hai. "
                 f"Fauji OPC {fmt(fauji['price'])} per bag sab se kam rate par hai, Maple Leaf OPC {fmt(maple['price'])} aur Maple Leaf SRC {fmt(src['price'])} per bag hai. "
                 f"Rates updated {RATES_DATE}. Final rate aur delivery ke liye Call ya WhatsApp {PHONE_DISPLAY} par rabta karein.</p>"
                 f"<p>{esc(CAT_SEO[cat['slug']][0])}</p>")
    elif cat["slug"] == "paint":
        defense = prod("paint", "diamond-weather-defense")
        intro = (f"<p><strong>Direct jawab:</strong> Diamond Weather Sheet 16 liter ka rate BuildMart ki rates list mein listed nahi hai, is liye is ka final rate Call ya WhatsApp {PHONE_DISPLAY} par confirm hoga, yahan andazay wala rate nahi diya gaya. "
                 f"Diamond Weather Defense (Exterior) ka drummy 16L rate {fmt(defense['price2'])} hai aur gallon 4L {fmt(defense['price'])} hai, rates updated {RATES_DATE}.</p>"
                 f"<p>{esc(CAT_SEO[cat['slug']][0])}</p>")
    elif cat["slug"] in CAT_SEO:
        intro = cat_direct(cat) + f"<p>{esc(CAT_SEO[cat['slug']][0])}</p>"
    elif cat["slug"] == "bajri-sand":
        half = prod("bajri-sand", "bajri-half-inch")
        intro = (cat_direct(cat) + f"<p>Lahore mein ghar banane ke liye bajri price in Lahore sab se pehle poochha jata hai. "
                 f"BuildMart par 1/2 inch bajri {fmt(half['price'])} per trolley hai, rates updated {RATES_DATE}. "
                 f"Bajri Sargodha / Margalla crush hai aur DHA Phase 7, 8, 9 sameet poore Lahore mein site par deliver hoti hai. "
                 f"Ravi aur Chenab sand (rait) bhi isi page par hai. Order ke liye Call ya WhatsApp {PHONE_DISPLAY} par rabta karein, "
                 f"final rate aur transport wahi confirm hoga.</p>")
    return f"""
<section class="section" style="padding-top:0"><div class="wrap">
  <h2>{esc(kw.capitalize())} — Aaj Ka Rate</h2>
  {intro}
  <h2 style="margin-top:28px">Aam Sawal</h2>
  {faq_html}
  <script type="application/ld+json">{schema}</script>
</div></section>"""



def build_category(cat):
    cards = "".join(product_card(cat, p) for p in cat["products"])
    h1 = cat.get("h1") or cat["name"]
    seo_title = cat.get("seo_title") or f"{cat['name']} — Rates {RATES_DATE} | BuildMart"
    if len(seo_title) > 60:
        seo_title = seo_title.replace(" — Hollow Blocks, Marble Chips", " — Hollow Blocks")
    extra = cat_extra(cat)
    video_html = ""
    if cat["slug"] == "bricks":
        video_html = ('<div style="display:flex;justify-content:center;margin:18px 0 10px">'
                      '<video controls preload="none" playsinline poster="/assets/bricks-video-poster.jpg" '
                      'style="width:100%;max-width:720px;border-radius:18px;display:block;'
                      'box-shadow:0 10px 30px rgba(10,40,110,.22);border:3px solid #ffffff;outline:1px solid rgba(10,40,110,.15)" '
                      'aria-label="BuildMart A-Class eent video">'
                      '<source src="/assets/bricks-video.mp4" type="video/mp4"></video></div>')
    body = page_head(h1, f"{len(cat['products'])} products &middot; {esc(cat['unit_note'])} — rates updated {RATES_DATE}.",
                    f'<a href="/">Home</a> &rsaquo; <a href="/shop.html">Shop</a> &rsaquo; {esc(cat["name"])}',
                    after_h1=video_html) + f"""
<section class="section"><div class="wrap">
  <div class="prod-grid">{cards}</div>
  {rate_note()}
</div></section>{extra}"""
    return page(seo_title,
                f"{h1} — rates {RATES_DATE}. {len(cat['products'])} products, WhatsApp par order karein.",
                f"/{cat_url(cat)}/", "/shop.html", body, solid_header=True)


def build_product(cat, p):
    img = asset_url(CAT_IMAGE[cat["slug"]])
    url = product_url(cat_url(cat), prod_url_slug(p))
    if p["price"] is None:
        price_html = '<div id="prodPrice">' + price_display(p) + '</div>'
        pack_html = ""
        actions = wa_order_btn(p, label="WhatsApp par Rate Lein")
    elif p.get("price2") is not None:
        opts = (
            f'<label><input type="radio" name="pack" data-price="{p["price"]}" data-unit="{esc(p["unit"])}" '
            f'data-pack="{esc(p["unit"])}" checked> Gallon 4L — {fmt(p["price"])}</label>'
            f'<label><input type="radio" name="pack" data-price="{p["price2"]}" data-unit="{esc(p["unit2"])}" '
            f'data-pack="{esc(p["unit2"])}"> Drummy 16L — {fmt(p["price2"])}</label>'
        )
        pack_html = f'<div class="pack-opts">{opts}</div>'
        price_html = f'<div id="prodPrice">{price_display(p)}</div>'
        actions = call_btn()
    else:
        price_html = f'<div id="prodPrice">{price_display(p)}</div>'
        pack_html = ""
        actions = call_btn()
    kw = CAT_KEYWORD[cat["slug"]]
    if p["price"] is not None:
        rate_txt = product_rate_text(p)
        faq = [
            (f"{p['name']} ka rate kya hai?",
             f"{p['name']} ({p['pack']}) ka rate {rate_txt} hai, rates updated {RATES_DATE}. "
             f"Final rate order se pehle Call ya WhatsApp {PHONE_DISPLAY} par reconfirm kar lein."),
            ("Delivery kahan hoti hai?",
             "Delivery DHA Phase 7, 8, 9 Prism sameet poore Lahore mein site par hoti hai. "
             "Transport ka kharcha order se pehle WhatsApp par confirm hota hai."),
            ("Order kaise karun?",
             f"Call karein ya WhatsApp {PHONE_DISPLAY} par product ka naam, quantity aur delivery address bhejein. "
             "Rate confirm honay ke baad delivery bhej di jayegi."),
            ("Kya rate badal sakta hai?",
             f"Ji, market ke hisaab se rate badal sakta hai. Is page par rate {RATES_DATE} ka hai, "
             f"is liye order se pehle taaza rate Call ya WhatsApp {PHONE_DISPLAY} par reconfirm kar lein."),
        ]
        offers = {"@type": "Offer", "url": DOMAIN + url, "priceCurrency": "PKR",
                  "price": p["price"], "availability": "https://schema.org/InStock"}
    else:
        faq = [
            (f"{p['name']} ka rate kya hai?",
             f"Is ka rate design aur size par hota hai. Call ya WhatsApp {PHONE_DISPLAY} par apni requirement batayein, "
             "rate confirm kar diya jayega."),
            ("Delivery kahan hoti hai?",
             "Delivery DHA Phase 7, 8, 9 Prism sameet poore Lahore mein site par hoti hai. "
             "Transport ka kharcha order se pehle WhatsApp par confirm hota hai."),
            ("Order kaise karun?",
             f"Call karein ya WhatsApp {PHONE_DISPLAY} par product ka naam, size ya design aur delivery address bhejein. "
             "Rate confirm honay ke baad order aage barhega."),
        ]
        offers = None
    prod_schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "Product", "name": p["name"], "image": DOMAIN + img,
         "description": f"{p['name']} ({p['pack']}) price in Lahore. Rates updated {RATES_DATE}.",
         "brand": {"@type": "Brand", "name": p["brand"]},
         **({"offers": offers} if offers else {})},
        {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
    ]}
    if p["price"] is not None:
        direct_html = (f"<p><strong>Direct jawab:</strong> {esc(p['name'])} ({esc(p['pack'])}) ka Lahore rate {esc(product_rate_text(p))} hai, "
                       f"rates updated {RATES_DATE}. Final rate aur delivery Call ya WhatsApp {PHONE_DISPLAY} par confirm karein.</p>")
    else:
        direct_html = (f"<p><strong>Direct jawab:</strong> {esc(p['name'])} ka fixed rate listed nahi hai kyunke rate design aur size par hota hai. "
                       f"Apni requirement Call ya WhatsApp {PHONE_DISPLAY} par batayein, final rate aur delivery wahi confirm hoga.</p>")
    if p["slug"] == "diamond-weather-defense":
        faq.insert(1, ("Diamond Weather Sheet 16 liter price kya hai?",
                       f"Diamond Weather Sheet 16 liter ka rate BuildMart ki rates list mein listed nahi hai, is liye yahan koi andazay wala rate nahi diya gaya. "
                       f"Is ka final rate Call ya WhatsApp {PHONE_DISPLAY} par confirm kar lein. "
                       f"Diamond Weather Defense (Exterior) ka drummy 16L rate {fmt(p['price2'])} hai aur gallon 4L {fmt(p['price'])} hai, rates updated {RATES_DATE}."))
        # Rebuild schema FAQ after inserting the GEO question.
        prod_schema["@graph"][1]["mainEntity"] = [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]
        direct_html = (f"<p><strong>Direct jawab:</strong> Diamond Weather Sheet 16 liter ka rate rates list mein listed nahi hai, final rate Call ya WhatsApp {PHONE_DISPLAY} par confirm hoga. "
                       f"Diamond Weather Defense (Exterior) drummy 16L {fmt(p['price2'])} hai, rates updated {RATES_DATE}.</p>")
    faq_html = "".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)
    content_html = f"""<section class="section" style="padding-top:0"><div class="wrap">
  <h2>{esc(p['name'])} — Lahore Mein Rate aur Delivery</h2>{direct_html}
  <p>{esc(p['name'])} ({esc(p['pack'])}) BuildMart, Chachowali Road Lahore se milta hai. Tamam brands aur taaza rates ke liye
  <a href="/{cat_url(cat)}/">{esc(kw)}</a> wala main page dekhein — wahan har product ka rate aik jagah hai.
  Order ke liye Call ya WhatsApp {PHONE_DISPLAY} par rabta karein, final rate aur transport wahi confirm hoga.</p>
  <h2 style="margin-top:24px">Aam Sawal</h2>
  {faq_html}
  <script type="application/ld+json">{json.dumps(prod_schema)}</script>
</div></section>"""
    others = [q for q in cat["products"] if q["slug"] != p["slug"]]
    related = "".join(product_card(cat, q) for q in others[:4])
    related_html = (f'<section class="section" style="padding-top:0"><div class="wrap"><h2>Isi category mein aur</h2>'
                    f'<div class="prod-grid">{related}</div></div></section>') if related else ""
    body = page_head(f"{p['name']} — Price in Lahore", f'{esc(p["brand"])} &middot; {esc(p["pack"])}',
                     f'<a href="/">Home</a> &rsaquo; <a href="/shop.html">Shop</a> &rsaquo; <a href="/{cat_url(cat)}/">{esc(cat["name"])}</a> &rsaquo; {esc(p["name"])}') + f"""
<section class="section"><div class="wrap">
  <div class="calc-grid">
    <div><img src="{img}" alt="{esc(p['name'])}" style="border-radius:12px;width:100%"></div>
    <div>
      <span class="pill">{esc(cat['name'])}</span>
      <h2 style="margin:12px 0 6px">{esc(p['name'])}</h2>
      <p class="muted">{esc(p['brand'])} &middot; {esc(p['pack'])}</p>
      <p style="margin:14px 0"><span class="instock">&#9679; In Stock</span> &middot; Lahore delivery</p>
      {price_html}
      {pack_html}
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:16px">{actions} {wa_order_btn(p)}</div>
      <table class="spec-table">
        <tr><td>Brand</td><td>{esc(p['brand'])}</td></tr>
        <tr><td>Pack / Size</td><td>{esc(p['pack'])}</td></tr>
        <tr><td>Unit</td><td>{esc(p['unit'])}</td></tr>
        <tr><td>Rates updated</td><td>{RATES_DATE}</td></tr>
        <tr><td>Delivery</td><td>Lahore aur nearby areas — transport alag se, WhatsApp par confirm hoga</td></tr>
      </table>
      {rate_note()}
    </div>
  </div>
</div></section>
{content_html}
{related_html}"""
    title = f"{p['name']} Price in Lahore — {fmt(p['price']) if p['price'] is not None else 'Rate on WhatsApp'} | BuildMart"
    if len(title) > 60:
        title = title.replace(" | BuildMart", "")
    if len(title) > 60:
        title = f"{p['name']} Price in Lahore"
    return page(title,
                f"{p['name']} ({p['pack']}) price in Lahore — rate {RATES_DATE}. WhatsApp par order karein.",
                url, "/shop.html", body, solid_header=True)

def build_calculator():
    rates_json = json.dumps({
        "cement": {"name": CALC_REF["cement"][0], "price": CALC_REF["cement"][1]},
        "sarya": {"name": CALC_REF["sarya"][0], "price": CALC_REF["sarya"][1]},
        "bricks": {"name": CALC_REF["bricks"][0], "price": CALC_REF["bricks"][1]},
        "sand": {"name": CALC_REF["sand"][0], "price": CALC_REF["sand"][1]},
        "bajri": {"name": CALC_REF["bajri"][0], "price": CALC_REF["bajri"][1]},
    })
    body = page_head("Cost Calculator", "Covered area likhein — cement, sarya, bricks, sand aur bajri ka andaza lagayein.", '<a href="/">Home</a> &rsaquo; Cost Calculator') + f"""
<section class="section"><div class="wrap">
  <div class="calc-grid">
    <div class="calc-box">
      <form class="form" id="calcForm">
        <label for="calcArea">Covered area</label>
        <input id="calcArea" type="number" min="1" step="any" placeholder="Misal: 5" required>
        <label for="calcUnit">Unit</label>
        <select id="calcUnit">
          <option value="marla">Marla</option>
          <option value="sqft">Square feet</option>
        </select>
        <button class="btn btn-blue" type="submit" style="width:100%;margin-top:18px">Estimate lagayein</button>
      </form>
      <p class="muted small" style="margin-top:14px">Thumb rules (grey structure): cement 0.35 bag / sq ft, sarya 3.2 kg / sq ft, bricks 35 pcs / sq ft, sand 1.5 cft / sq ft, bajri 1.8 cft / sq ft. 1 trolley = 100 cft. 1 marla = 272.25 sq ft.</p>
    </div>
    <div class="calc-result" id="calcOut">
      <h2 style="margin-bottom:8px">Aap ka estimate</h2>
      <p class="muted">Area likh kar "Estimate lagayein" dabayein — yahan material aur total aa jayega.</p>
    </div>
  </div>
  <script type="application/json" id="calcRates">{rates_json}</script>
  {rate_note()}
</div></section>"""
    return page("Cost Calculator — House Construction Cost Lahore | BuildMart",
                "Ghar banane ki cost ka andaza — covered area likhein, cement, sarya, bricks, sand aur bajri ka estimate payein.",
                "/cost-calculator.html", "/cost-calculator.html", body, solid_header=True)


def build_blog_index():
    body = page_head("Blog — Rates aur Guides", "Aaj ke rates aur material choose karne ki guides.", '<a href="/">Home</a> &rsaquo; Blog') + f"""
<section class="section"><div class="wrap">
  <div class="blog-grid">{blog_cards_html()}</div>
</div></section>"""
    return page("Blog — Building Material Rates aur Guides | BuildMart",
                "BuildMart blog — cement rate today, sarya rate per ton aur tiles choose karne ki guides.",
                "/blog/", "/blog/", body, solid_header=True)


def build_blog_post(b):
    body = f"""<div class="page-head"><div class="wrap"><div class="breadcrumb"><a href="/">Home</a> &rsaquo; <a href="/blog/">Blog</a> &rsaquo; {esc(b['title'])}</div></div></div>
<section class="section"><div class="wrap"><article class="post">
  <img src="{asset_url(b['img'])}" alt="{esc(b['title'])}" style="border-radius:12px;width:100%">
  <h1>{esc(b['title'])}</h1>
  <p class="post-meta">BuildMart &middot; {RATES_DATE} &middot; Lahore</p>
  {b['body']}
  {rate_note()}
</article></div></section>"""
    return page(b["title"] if len(b["title"]) > 48 else f"{b['title']} | BuildMart", b["desc"], f"/blog/{b['slug']}/", "/blog/", body, solid_header=True)


def simple_page(slug, title, desc, heading, html_body):
    body = page_head(heading, desc, f'<a href="/">Home</a> &rsaquo; {esc(heading)}') + f"""
<section class="section"><div class="wrap"><div class="post">{html_body}</div></div></section>"""
    return page(f"{title} | BuildMart", desc, f"/{slug}.html", f"/{slug}.html", body, solid_header=True)


# ---------------------------------------------------------------- area pages
# DHA area landing pages (Phase 1, 14 Dec 2026 plan). Rates always derived
# from rates.json via cement_rows()/sarya_rows()/prod() — never hardcoded.
AREAS = [
    {
        "slug": "building-material-dha-phase-1-lahore",
        "name": "DHA Phase 1",
        "title": "Building Material in DHA Phase 1 Lahore | BuildMart",
        "desc": "DHA Phase 1 Lahore mein building material — cement, sarya, eent, bajri aur sand ke aaj ke rates. Call ya WhatsApp par order, delivery seedha site par.",
        "intro": (
            "<p>DHA Phase 1 DHA ka sab se purana aur abad phase hai — yahan purane gharon ki renovation, "
            "extension aur nayi construction ka kaam saal bhar chalta rehta hai. BuildMart se Phase 1 ke liye "
            "cement, sarya, eent, bajri aur sand aik hi jagah se milta hai, aaj ke market rates ke saath.</p>"
            "<p>Renovation ka chhota order ho ya poora grey structure, rate call ya WhatsApp par pehle confirm hota hai, "
            "phir delivery seedha aap ki site par. Transport order se pehle tay hoga — koi chhupa kharcha nahi.</p>"
        ),
        "faq": [
            ("DHA Phase 1 mein delivery hoti hai?", "Ji haan, delivery hoti hai. Order confirm hone ke baad delivery ka waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din. Transport load aur distance ke hisaab se order se pehle confirm hota hai."),
            ("Renovation ke liye chhota order bhi milta hai?", "Ji haan, chhota order bhi hota hai — cement ki kuch boriyan hon ya eent, bajri, sand. Call ya WhatsApp par quantity batayein, rate aur delivery confirm kar di jayegi."),
            ("Cement ka rate kya hai?", "Cement ke taaza rates neeche table mein hain. Har order se pehle rate WhatsApp par reconfirm hota hai, taake aap ko wohi rate mile jo tay hua tha."),
        ],
    },
    {
        "slug": "building-material-dha-phase-2-lahore",
        "name": "DHA Phase 2",
        "title": "Building Material in DHA Phase 2 Lahore | BuildMart",
        "desc": "DHA Phase 2 Lahore mein building material — cement, sarya, eent, bajri aur sand ke aaj ke rates. Call ya WhatsApp par order, delivery seedha site par.",
        "intro": (
            "<p>DHA Phase 2 aik mukammal abad phase hai jahan gharon ki renovation, upper portion aur extension "
            "ka kaam aam hai. BuildMart Phase 2 ke liye cement, sarya, eent, bajri aur sand aaj ke market rates par "
            "faraham karta hai — rate pehle confirm, phir delivery.</p>"
            "<p>Hamari dukaan Chachowali Road par hai aur Phase 2 hamari delivery range mein hai. "
            "Call ya WhatsApp par material aur quantity batayein, final rate wahi par confirm kar diya jayega.</p>"
        ),
        "faq": [
            ("DHA Phase 2 mein delivery hoti hai?", "Ji haan, delivery hoti hai. Order confirm hone ke baad delivery ka waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din. Transport load aur distance ke hisaab se order se pehle confirm hota hai."),
            ("Sarya ka rate per ton kya hai?", "Grade 60 sarya ke taaza rates neeche table mein hain, per ton aur per kg dono. Final rate order se pehle WhatsApp par reconfirm hota hai."),
            ("Payment kaise hoti hai?", "Bulk orders par 50% advance, halki cheezon par cash on delivery (COD). Tafseel order ke waqt WhatsApp par tay ho jati hai."),
        ],
    },
    {
        "slug": "building-material-dha-phase-3-lahore",
        "name": "DHA Phase 3",
        "title": "Building Material in DHA Phase 3 Lahore | BuildMart",
        "desc": "DHA Phase 3 Lahore mein building material — cement, sarya, eent, bajri aur sand ke aaj ke rates. Call ya WhatsApp par order, delivery seedha site par.",
        "intro": (
            "<p>DHA Phase 3 Y Block market ke gird abad area hai — yahan residential gharon ke saath commercial "
            "construction aur renovation bhi hoti rehti hai. BuildMart se Phase 3 ke liye cement, sarya, eent, "
            "bajri aur sand aik hi jagah, aaj ke rates ke saath milta hai.</p>"
            "<p>Order call ya WhatsApp par karein, rate aur transport pehle confirm hoga aur delivery seedha site par hogi. "
            "Bulk order ho ya chhota, rate pehle tay, phir delivery.</p>"
        ),
        "faq": [
            ("DHA Phase 3 mein delivery hoti hai?", "Ji haan, delivery hoti hai. Order confirm hone ke baad delivery ka waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din. Transport load aur distance ke hisaab se order se pehle confirm hota hai."),
            ("Cement ka rate kya hai?", "Cement ke taaza rates neeche table mein hain. Har order se pehle rate WhatsApp par reconfirm hota hai, taake aap ko wohi rate mile jo tay hua tha."),
            ("Renovation ke liye chhota order bhi milta hai?", "Ji haan, chhota order bhi hota hai — cement ki kuch boriyan hon ya eent, bajri, sand. Call ya WhatsApp par quantity batayein, rate aur delivery confirm kar di jayegi."),
        ],
    },
    {
        "slug": "building-material-dha-phase-4-lahore",
        "name": "DHA Phase 4",
        "title": "Building Material in DHA Phase 4 Lahore | BuildMart",
        "desc": "DHA Phase 4 Lahore mein building material — cement, sarya, eent, bajri aur sand ke aaj ke rates. Call ya WhatsApp par order, delivery seedha site par.",
        "intro": (
            "<p>DHA Phase 4 mein abad gharon ki renovation aur nayi construction dono chalti hain. "
            "BuildMart Phase 4 ke liye building material — cement, sarya, eent, bajri aur sand — aaj ke market "
            "rates par deta hai, delivery seedha aap ki site par.</p>"
            "<p>Rate call ya WhatsApp par confirm karein, transport order se pehle tay hoga. "
            "Har order se pehle rate reconfirm hota hai, taake aap ko wohi rate mile jo tay hua tha.</p>"
        ),
        "faq": [
            ("DHA Phase 4 mein delivery hoti hai?", "Ji haan, delivery hoti hai. Order confirm hone ke baad delivery ka waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din. Transport load aur distance ke hisaab se order se pehle confirm hota hai."),
            ("Grey structure ke liye material ka andaza kaise lagega?", "Hamari website par Cost Calculator hai — covered area daalein, cement, sarya, eent, bajri aur sand ka andaza rates ke saath mil jayega. Final quote WhatsApp par confirm hoga."),
            ("Payment kaise hoti hai?", "Bulk orders par 50% advance, halki cheezon par cash on delivery (COD). Tafseel order ke waqt WhatsApp par tay ho jati hai."),
        ],
    },
    {
        "slug": "building-material-dha-phase-5-lahore",
        "name": "DHA Phase 5",
        "title": "Building Material in DHA Phase 5 Lahore | BuildMart",
        "desc": "DHA Phase 5 Lahore mein building material — cement, sarya, eent, bajri aur sand ke aaj ke rates. Call ya WhatsApp par order, delivery seedha site par.",
        "intro": (
            "<p>DHA Phase 5 M Block commercial ke gird tezi se abad ho raha hai — yahan naye ghar aur commercial "
            "projects dono ban rahe hain. BuildMart se Phase 5 ke liye cement, sarya, eent, bajri aur sand "
            "aaj ke market rates ke saath milta hai.</p>"
            "<p>Grey structure ka poora material ho ya finishing ke liye paint aur tiles, order call ya WhatsApp par karein. "
            "Rate aur transport pehle confirm, delivery seedha site par.</p>"
        ),
        "faq": [
            ("DHA Phase 5 mein delivery hoti hai?", "Ji haan, delivery hoti hai. Order confirm hone ke baad delivery ka waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din. Transport load aur distance ke hisaab se order se pehle confirm hota hai."),
            ("Sarya ka rate per ton kya hai?", "Grade 60 sarya ke taaza rates neeche table mein hain, per ton aur per kg dono. Final rate order se pehle WhatsApp par reconfirm hota hai."),
            ("Cement ka rate kya hai?", "Cement ke taaza rates neeche table mein hain. Har order se pehle rate WhatsApp par reconfirm hota hai, taake aap ko wohi rate mile jo tay hua tha."),
        ],
    },
    {
        "slug": "building-material-dha-phase-6-lahore",
        "name": "DHA Phase 6",
        "title": "Building Material in DHA Phase 6 Lahore | BuildMart",
        "desc": "DHA Phase 6 Lahore mein building material — cement, sarya, eent, bajri aur sand ke aaj ke rates. Call ya WhatsApp par order, delivery seedha site par.",
        "intro": (
            "<p>DHA Phase 6 Raya side par hai aur yahan nayi construction ka silsila jaari hai. "
            "BuildMart Phase 6 ke liye cement, sarya, eent, bajri aur sand aaj ke market rates par faraham karta hai — "
            "aik hi jagah se tamam material, delivery seedha site par.</p>"
            "<p>Hamari dukaan Chachowali Road par hai aur Phase 6 hamari delivery range mein hai. "
            "Call ya WhatsApp par rate confirm karein, transport order se pehle tay hoga — koi chhupa kharcha nahi.</p>"
        ),
        "faq": [
            ("DHA Phase 6 mein delivery hoti hai?", "Ji haan, delivery hoti hai. Order confirm hone ke baad delivery ka waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din. Transport load aur distance ke hisaab se order se pehle confirm hota hai."),
            ("Grey structure ke liye material ka andaza kaise lagega?", "Hamari website par Cost Calculator hai — covered area daalein, cement, sarya, eent, bajri aur sand ka andaza rates ke saath mil jayega. Final quote WhatsApp par confirm hoga."),
            ("Payment kaise hoti hai?", "Bulk orders par 50% advance, halki cheezon par cash on delivery (COD). Tafseel order ke waqt WhatsApp par tay ho jati hai."),
        ],
    },
    {
        "slug": "building-material-dha-phase-8-lahore",
        "name": "DHA Phase 8",
        "title": "Building Material in DHA Phase 8 Lahore | BuildMart",
        "desc": "DHA Phase 8 Lahore mein building material — cement, sarya, eent, bajri aur sand ke aaj ke rates. Call ya WhatsApp par order, delivery seedha site par.",
        "intro": (
            "<p>DHA Phase 8 mein ghar bana rahe hain — Park View, Air Avenue, Ivy Green ya Broadway side — "
            "to building material ke liye idhar udhar rate dhoondne ki zaroorat nahi. BuildMart Chachowali Road se "
            "Phase 8 ke bilkul qareeb hai, is liye delivery tez aur transport ka kharcha kam padta hai.</p>"
            "<p>Grey structure ke liye cement aur sarya ho, ya eent, bajri aur sand — tamam material aik jagah, "
            "aaj ke market rates ke saath. Rate call ya WhatsApp par confirm kar ke order karein, delivery seedha aap ki site par hogi.</p>"
        ),
        "faq": [
            ("DHA Phase 8 mein delivery kitni der mein hoti hai?",
             "Order confirm hone ke baad delivery ka waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din. Phase 8 hamari dukaan ke qareeb hai, is liye aksar jaldi ho jati hai."),
            ("Phase 8 mein cement ka rate kya hai?",
             "Cement ke taaza rates neeche table mein hain. Har order se pehle rate WhatsApp par reconfirm hota hai, taake aap ko wohi rate mile jo tay hua tha."),
            ("Transport charges rate mein shamil hain?",
             "Nahi, transport load aur distance ke hisaab se alag hota hai aur order se pehle WhatsApp par confirm kiya jata hai."),
        ],
    },
    {
        "slug": "building-material-dha-phase-7-lahore",
        "name": "DHA Phase 7",
        "title": "Building Material in DHA Phase 7 Lahore | BuildMart",
        "desc": "DHA Phase 7 Lahore mein building material — cement, sarya, eent, bajri aur sand ke aaj ke rates. Call ya WhatsApp par order, delivery seedha site par.",
        "intro": (
            "<p>DHA Phase 7 mein nayi construction zoron par hai — 5 marla se 2 kanal tak ghar ban rahe hain. "
            "BuildMart se Phase 7 ke liye cement, sarya, eent, bajri aur sand aik hi jagah se milta hai, "
            "aaj ke market rates ke saath.</p>"
            "<p>Hamari dukaan Chachowali Road par hai, Phase 7 se qareeb — delivery seedha site par, aur har order se pehle "
            "rate call ya WhatsApp par confirm hota hai. Bulk order ho ya chhota, rate pehle tay, phir delivery.</p>"
        ),
        "faq": [
            ("DHA Phase 7 mein delivery hoti hai?",
             "Ji haan, Phase 7 mein delivery hoti hai. Order confirm hone ke baad waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din."),
            ("Sarya ka rate per ton kya hai?",
             "Grade 60 sarya ke taaza rates neeche table mein hain, per ton aur per kg dono. Final rate order se pehle WhatsApp par reconfirm hota hai."),
            ("Payment kaise hoti hai?",
             "Bulk orders par 50% advance, halki cheezon par cash on delivery (COD). Tafseel order ke waqt WhatsApp par tay ho jati hai."),
        ],
    },
    {
        "slug": "building-material-dha-phase-9-prism-lahore",
        "name": "DHA Phase 9 Prism",
        "title": "Building Material in DHA Phase 9 Prism Lahore | BuildMart",
        "desc": "DHA Phase 9 Prism Lahore mein building material — cement, sarya, eent, bajri aur sand ke aaj ke rates. Call ya WhatsApp par order, delivery seedha site par.",
        "intro": (
            "<p>DHA Phase 9 Prism mein possession milne ke baad ghar banne ka silsila tez ho raha hai. "
            "Prism mein plot par grey structure shuru kar rahe hain to cement, sarya, eent, bajri aur sand ke liye "
            "BuildMart hazir hai — aaj ke market rates, seedha site par delivery.</p>"
            "<p>Hamari dukaan Chachowali Road par hai aur Prism hamari delivery range mein hai. "
            "Rate call ya WhatsApp par confirm karein, transport order se pehle tay hoga — koi chhupa kharcha nahi.</p>"
        ),
        "faq": [
            ("DHA Phase 9 Prism mein delivery hoti hai?",
             "Ji haan, Prism mein delivery hoti hai. Order confirm hone ke baad delivery ka waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din."),
            ("Grey structure ke liye material ka andaza kaise lagega?",
             "Hamari website par Cost Calculator hai — covered area daalein, cement, sarya, eent, bajri aur sand ka andaza rates ke saath mil jayega. Final quote WhatsApp par confirm hoga."),
            ("Rate confirm kaise hoga?",
             "Neeche table mein taaza rates hain. Call ya WhatsApp par apna material aur quantity batayein, final rate wahi par confirm kar diya jayega."),
        ],
    },
]


def build_area(area):
    bricks = prod("bricks", "bricks-a-class")
    bajri = prod("bajri-sand", "bajri-half-inch")
    sand = prod("bajri-sand", "sand-ravi")
    wa_msg = (f"Assalam-o-Alaikum BuildMart, mein {area['name']} mein ghar bana raha hoon. "
              "Mujhe building material ke rates chahiye, confirm karein please.")
    faq_html = "".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in area["faq"])
    other_links = " &middot; ".join(
        f'<a href="/{a["slug"]}/">Building Material in {esc(a["name"])} Lahore</a>'
        for a in sorted(AREAS, key=lambda x: x["name"]) if a["slug"] != area["slug"]
    )
    schema = json.dumps({
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "name": "BuildMart",
        "description": f"Building material supplier for {area['name']}, Lahore — cement, sarya, bricks, bajri, sand, paint and tiles.",
        "url": f"{DOMAIN}/{area['slug']}/",
        "telephone": PHONE_TEL,
        "email": EMAIL,
        "address": {"@type": "PostalAddress", "streetAddress": "Chachowali Road",
                    "addressLocality": "Lahore", "addressCountry": "PK"},
        "areaServed": f"{area['name']}, Lahore",
    })
    body = page_head(f"Building Material in {area['name']} Lahore",
                     f"Cement, sarya, eent, bajri aur sand — aaj ke rates, site par delivery. Rates updated {RATES_DATE}.",
                     f'<a href="/">Home</a> &rsaquo; Building Material in {esc(area["name"])} Lahore') + f"""
<section class="section"><div class="wrap"><div class="post">
  {area['intro']}
  <p style="display:flex;gap:10px;flex-wrap:wrap;margin:16px 0">
    <a class="btn" href="tel:{PHONE_TEL}">{CALL_ICON} Call karein {PHONE_DISPLAY}</a>
    <a class="btn btn-blue" href="{wa_text(wa_msg)}" target="_blank" rel="noopener">WhatsApp par Rate Lein</a>
  </p>
  <h2>Cement Rates — {RATES_DATE}</h2>
  <table class="rate-table"><thead><tr><th>Cement</th><th>Pack</th><th>Rate (Rs)</th></tr></thead><tbody>{cement_rows()}</tbody></table>
  <p><a href="/cement-price-in-lahore/">Tamam cement brands aur rates dekhein &rarr;</a></p>
  <h2>Sarya (Grade 60) Rates — {RATES_DATE}</h2>
  <table class="rate-table"><thead><tr><th>Sarya</th><th>Rate per Ton (Rs)</th><th>Rate per Kg</th></tr></thead><tbody>{sarya_rows()}</tbody></table>
  <p><a href="/sarya-price-in-lahore/">Sarya ke tamam sizes aur rates dekhein &rarr;</a></p>
  <h2>Eent, Bajri aur Sand</h2>
  <table class="rate-table"><thead><tr><th>Material</th><th>Unit</th><th>Rate (Rs)</th></tr></thead><tbody>
    <tr><td><a href="/bricks-price-in-lahore/">Bricks A-Class (Awwal)</a></td><td>per 1000 pcs</td><td class="num">{fmt(bricks['price'])}</td></tr>
    <tr><td><a href="/bajri-sand-price-in-lahore/">Bajri price in Lahore — Bajri / Crush 1/2 inch</a></td><td>per trolley</td><td class="num">{fmt(bajri['price'])}</td></tr>
    <tr><td><a href="/bajri-sand-price-in-lahore/">Sand (Ret) Ravi</a></td><td>per trolley</td><td class="num">{fmt(sand['price'])}</td></tr>
  </tbody></table>
  <p>Paint, tiles, blocks aur sanitary bhi milta hai — <a href="/shop.html">tamam products shop par dekhein</a> ya <a href="/rates.html">aaj ke tamam rates</a> aik jagah parhein. Ghar ke kharche ka andaza lagana hai to <a href="/cost-calculator.html">Cost Calculator</a> istemal karein.</p>
  <h2>Aksar Poochhe Jane Wale Sawal</h2>
  {faq_html}
  {rate_note()}
  <p style="margin-top:14px">Doosre areas: {other_links}</p>
</div></div></section>
<script type="application/ld+json">{schema}</script>"""
    return page(area["title"], area["desc"], f"/{area['slug']}/", "/shop.html", body, solid_header=True)


def build_static_pages():
    pages = {}
    pages["about.html"] = simple_page("about", "About Us", "BuildMart — Lahore mein building material ki online dukan.", "About Us", """
<p>BuildMart Lahore mein building material ki online dukan hai — cement, sarya, eent, bajri, sand, paint, tiles aur sanitary, sab aik jagah.</p>
<p>Hamara maqsad simple hai: ghar banane wale ko aaj ke rates saaf dikhein, order WhatsApp par aasani se jaye, aur delivery seedha site par ho.</p>
<p>Rates roz update hote hain aur har order se pehle rate WhatsApp par reconfirm hota hai — taake aap ko wohi rate mile jo tay hua tha.</p>
""")
    pages["contact.html"] = simple_page("contact", "Contact", "BuildMart se rabta karein — WhatsApp ya email.", "Contact", f"""
<p>Order ya rate ke liye WhatsApp par likhein — yehi sab se tez tareeqa hai.</p>
<ul>
<li><b>Shop address:</b> <a href="{MAPS_URL}" target="_blank" rel="noopener">{SHOP_ADDRESS}</a></li>
<li><b>Phone:</b> <a href="tel:{PHONE_TEL}">{PHONE_INTL}</a></li>
<li><b>Alternate:</b> <a href="tel:+923047133516">0304 7133516</a></li>
<li><b>WhatsApp:</b> <a href="{WA_URL}" target="_blank" rel="noopener">{PHONE_DISPLAY}</a></li>
<li><b>Email:</b> <a href="mailto:{EMAIL}">{EMAIL}</a></li>
<li><b>Delivery:</b> Lahore aur nearby areas</li>
</ul>
<h2>Order Karne Ka Tareeqa</h2>
<p>Order ke liye call karein ya WhatsApp par message bhejein. Message mein product ka naam, quantity aur delivery ka address likhein — maslan kitni bori cement, kitna ton sarya ya kitni trolley bajri chahiye. Hum rate aur transport confirm kar ke delivery ka waqt bata denge.</p>
<h2>Rates Ke Baare Mein</h2>
<p>Website par rates market rates hain aur rates updated {RATES_DATE} likha hota hai. Cement aur sarya ke rates haftay mein kai baar badal sakte hain, is liye har order se pehle final rate WhatsApp par reconfirm hota hai — taake aap ko wohi rate mile jo tay hua tha, koi surprise na ho.</p>
<h2>Delivery Areas</h2>
<p>Delivery DHA Phase 7, Phase 8, Phase 9 Prism sameet poore Lahore aur nearby areas mein hoti hai — Bahria Town, Gulberg, Johar Town, Model Town, Cantt aur aas paas ki societies. Transport load aur distance ke hisaab se order se pehle confirm hota hai.</p>
<h2>Payment</h2>
<p>Bulk orders par 50% advance, halki cheezon par cash on delivery (COD). Payment ka tareeqa order confirm karte waqt WhatsApp par tay ho jata hai.</p>
""")
    pages["delivery.html"] = simple_page("delivery", "Delivery Info", "BuildMart delivery — Lahore aur nearby areas.", "Delivery Info", """
<p>Delivery Lahore aur nearby areas mein hoti hai — DHA, Bahria Town, Gulberg, Johar Town, Model Town, Cantt aur aas paas ki societies.</p>
<h2>Transport charges</h2>
<p>Transport charges material ke rate mein shamil nahi hain. Transport load aur distance ke hisaab se hota hai aur order se pehle WhatsApp par confirm kiya jata hai.</p>
<h2>Payment</h2>
<p>Bulk orders par 50% advance, halki cheezon par cash on delivery (COD).</p>
<h2>Delivery time</h2>
<p>Order confirm hone ke baad delivery ka waqt WhatsApp par bataya jata hai — aam tor par 1 se 2 din.</p>
""")
    pages["privacy-policy.html"] = simple_page("privacy-policy", "Privacy Policy", "BuildMart privacy policy.", "Privacy Policy", f"""
<p>BuildMart aap ki maloomat ka ehtiram karta hai.</p>
<p>WhatsApp par aap jo naam, phone aur address dete hain, wo sirf aap ka order poora karne ke liye istemal hota hai — order WhatsApp par bheja jata hai aur kisi teesri party ko nahi becha jata.</p>
<p>Ye website koi account nahi banati aur koi password nahi mangti. Koi online cart nahi hai — order call ya WhatsApp par hota hai.</p>
<p>Sawal ho to rabta karein: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
""")
    return pages


# ---------------------------------------------------------------- build all

def main():
    files = []
    files.append(write("style.css", minify_css(CSS)))
    files.append(write("app.js", minify_js(JS)))
    files.append(write("CNAME", "buildmartlahore.company\n"))
    files.append(write("robots.txt", "User-agent: *\nAllow: /\nSitemap: https://buildmartlahore.company/sitemap.xml\n"))
    files.append(write("index.html", build_homepage()))
    files.append(write("shop.html", build_shop()))
    files.append(write("rates.html", build_rates()))
    files.append(write("cost-calculator.html", build_calculator()))
    files.append(write("blog/index.html", build_blog_index()))
    for b in BLOG_POSTS:
        files.append(write(f"blog/{b['slug']}/index.html", build_blog_post(b)))
    for cat in CATS:
        files.append(write(f"{cat_url(cat)}/index.html", build_category(cat)))
        for p in cat["products"]:
            files.append(write(f"{cat_url(cat)}/{prod_url_slug(p)}/index.html", build_product(cat, p)))
    # Old URLs -> redirect pages (keeps old indexed links working after the URL change).
    for cat in CATS:
        if cat["slug"] != cat_url(cat):
            files.append(write(f"{cat['slug']}/index.html", redirect_page(f"/{cat_url(cat)}/")))
        for p in cat["products"]:
            old = f"/{cat['slug']}/{p['slug']}/"
            new = product_url(cat_url(cat), prod_url_slug(p))
            if old != new:
                files.append(write(f"{cat['slug']}/{p['slug']}/index.html", redirect_page(new)))
    for rel, content in build_static_pages().items():
        files.append(write(rel, content))
    for area in AREAS:
        files.append(write(f"{area['slug']}/index.html", build_area(area)))
    urls = ["/", "/shop.html", "/rates.html", "/cost-calculator.html", "/blog/",
            "/about.html", "/contact.html", "/delivery.html", "/privacy-policy.html"]
    for area in AREAS:
        urls.append(f"/{area['slug']}/")
    for b in BLOG_POSTS:
        urls.append(f"/blog/{b['slug']}/")
    for cat in CATS:
        urls.append(f"/{cat_url(cat)}/")
        for p in cat["products"]:
            urls.append(product_url(cat_url(cat), prod_url_slug(p)))
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f'  <url><loc>{DOMAIN}{u}</loc></url>\n' for u in urls)
               + "</urlset>\n")
    files.append(write("sitemap.xml", sitemap))
    print(f"Built {len(files)} files, {len(urls)} URLs in sitemap, {len(ALL_PRODUCTS)} products.")


if __name__ == "__main__":
    main()
