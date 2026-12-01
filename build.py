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
RATES_DATE = DATA["rates_date"]          # "30 Nov 2026"
CITY = DATA["city"]                      # "Lahore"
WA = DATA["whatsapp"]                    # "923047133516"
WA_URL = f"https://wa.me/{WA}"
DOMAIN = "https://buildmartlahore.company"
EMAIL = "soultech.aggency@gmail.com"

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


def cart_price(p, pack=None):
    """Numeric price used when adding to cart (min price; ranges start from min)."""
    if p["price"] is None:
        return None
    if pack == "drummy" and p.get("price2") is not None:
        return p["price2"]
    return p["price"]


def product_url(cat_slug, prod_slug):
    return f"/{cat_slug}/{prod_slug}/"


def asset_url(key):
    return f"/assets/{MANIFEST[key]}"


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
.site-header{position:fixed;top:0;left:0;right:0;z-index:100;transition:background .3s,box-shadow .3s}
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
.cart-btn{font-family:var(--serif);background:var(--blue);color:#fff;border:0;border-radius:8px;
  padding:10px 18px;font-size:16px;cursor:pointer;letter-spacing:.03em;position:relative}
.cart-btn:hover{background:var(--blue-dark)}
.cart-count{background:var(--gold);color:#fff;border-radius:999px;min-width:22px;height:22px;
  display:inline-flex;align-items:center;justify-content:center;font-size:13px;padding:0 6px;margin-left:6px}
/* mobile bottom nav */
.bottom-nav{display:none;position:fixed;left:0;right:0;bottom:0;z-index:100;background:#fff;
  border-top:1px solid var(--line);box-shadow:0 -2px 10px rgba(18,23,92,.08)}
.bottom-nav .bn-inner{max-width:640px;margin:0 auto;display:flex}
.bottom-nav a{flex:1;text-align:center;padding:9px 2px 8px;font-family:var(--serif);font-size:12.5px;
  color:var(--ink);letter-spacing:.02em}
.bottom-nav a:hover,.bottom-nav a.active{color:var(--blue);text-decoration:none}
.bottom-nav .bn-cart{position:relative}
.bottom-nav .cart-count{position:absolute;top:2px;right:calc(50% - 26px);margin:0}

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

/* ---------- cart drawer ---------- */
.drawer-overlay{position:fixed;inset:0;background:rgba(10,14,60,.5);z-index:150;display:none}
.drawer-overlay.open{display:block}
.cart-drawer{position:fixed;top:0;right:0;bottom:0;width:min(420px,92vw);background:#fff;z-index:160;
  transform:translateX(105%);transition:transform .3s;box-shadow:-4px 0 20px rgba(0,0,0,.2);
  display:flex;flex-direction:column}
.cart-drawer.open{transform:none}
.cart-drawer header{display:flex;justify-content:space-between;align-items:center;padding:16px;border-bottom:1px solid var(--line)}
.cart-drawer header h3{font-size:19px}
.cart-drawer .close-x{background:none;border:0;font-size:24px;cursor:pointer;color:var(--muted)}
.cart-items{flex:1;overflow:auto;padding:12px 16px}
.cart-line{display:flex;gap:10px;align-items:center;border-bottom:1px solid var(--line);padding:10px 0}
.cart-line .cl-info{flex:1}
.cart-line .cl-name{font-weight:600;font-size:14.5px}
.cart-line .cl-price{font-size:13.5px;color:var(--muted)}
.qty-ctl{display:flex;align-items:center;gap:6px}
.qty-ctl button{width:28px;height:28px;border:1px solid var(--line);background:#fff;border-radius:6px;
  cursor:pointer;font-size:16px}
.cart-foot{border-top:1px solid var(--line);padding:16px}
.cart-foot .row{display:flex;justify-content:space-between;font-size:16px;margin-bottom:12px}
.cart-foot .row b{color:var(--blue)}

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
.page-head h1{font-size:32px}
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
  .cart-btn{padding:8px 12px;font-size:14px}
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
  var WA = "923047133516";
  var RATES_DATE = "30 Nov 2026";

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

  /* ---------- cart (localStorage) ---------- */
  var KEY = "buildmart_cart_v1";
  function loadCart() {
    try { return JSON.parse(localStorage.getItem(KEY)) || []; }
    catch (e) { return []; }
  }
  function saveCart(cart) { localStorage.setItem(KEY, JSON.stringify(cart)); }
  function cartTotal(cart) {
    return cart.reduce(function (s, it) { return s + it.price * it.qty; }, 0);
  }
  function cartCount(cart) {
    return cart.reduce(function (s, it) { return s + it.qty; }, 0);
  }
  function syncCount() {
    var n = cartCount(loadCart());
    document.querySelectorAll("#cartCount, .cart-count").forEach(function (el) {
      el.textContent = n;
    });
  }
  function addToCart(btn) {
    var id = btn.getAttribute("data-id");
    var name = btn.getAttribute("data-name");
    var price = Number(btn.getAttribute("data-price"));
    var unit = btn.getAttribute("data-unit") || "";
    var pack = btn.getAttribute("data-pack") || "";
    var note = btn.getAttribute("data-note") || "";
    if (!id || !price) return;
    var cart = loadCart();
    var found = null;
    cart.forEach(function (it) { if (it.id === id && it.pack === pack) found = it; });
    if (found) found.qty += 1;
    else cart.push({ id: id, name: name, price: price, unit: unit, pack: pack, note: note, qty: 1 });
    saveCart(cart);
    syncCount();
    renderDrawer();
    openDrawer();
  }
  document.querySelectorAll("[data-add-to-cart]").forEach(function (btn) {
    btn.addEventListener("click", function () { addToCart(btn); });
  });

  /* ---------- cart drawer ---------- */
  var drawer = document.getElementById("cartDrawer");
  var overlay = document.getElementById("drawerOverlay");
  function openDrawer() {
    if (!drawer) return;
    renderDrawer();
    drawer.classList.add("open");
    if (overlay) overlay.classList.add("open");
  }
  function closeDrawer() {
    if (!drawer) return;
    drawer.classList.remove("open");
    if (overlay) overlay.classList.remove("open");
  }
  document.querySelectorAll("[data-open-cart]").forEach(function (el) {
    el.addEventListener("click", openDrawer);
  });
  document.querySelectorAll("[data-close-cart]").forEach(function (el) {
    el.addEventListener("click", closeDrawer);
  });
  if (overlay) overlay.addEventListener("click", closeDrawer);

  function renderDrawer() {
    var box = document.getElementById("cartItems");
    if (!box) return;
    var cart = loadCart();
    if (!cart.length) {
      box.innerHTML = '<p class="muted" style="padding:18px 4px">Cart khaali hai. Products se Add to Cart dabayein.</p>';
    } else {
      box.innerHTML = cart.map(function (it, i) {
        var line = fmt(it.price * it.qty);
        var per = it.pack ? " (" + it.pack + ")" : "";
        return '<div class="cart-line">' +
          '<div class="cl-info"><div class="cl-name">' + it.name + per + '</div>' +
          '<div class="cl-price">' + fmt(it.price) + ' / ' + it.unit + (it.note ? ' &middot; ' + it.note : '') + '</div></div>' +
          '<div class="qty-ctl">' +
          '<button type="button" data-qty="-1" data-idx="' + i + '" aria-label="Kam karein">&minus;</button>' +
          '<span>' + it.qty + '</span>' +
          '<button type="button" data-qty="1" data-idx="' + i + '" aria-label="Zyada karein">+</button>' +
          '</div>' +
          '<div style="min-width:86px;text-align:right;font-weight:700">' + line + '</div>' +
          '</div>';
      }).join("");
      box.querySelectorAll("[data-qty]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var cart2 = loadCart();
          var idx = Number(btn.getAttribute("data-idx"));
          cart2[idx].qty += Number(btn.getAttribute("data-qty"));
          if (cart2[idx].qty <= 0) cart2.splice(idx, 1);
          saveCart(cart2); syncCount(); renderDrawer(); renderCartPage();
        });
      });
    }
    var totalEl = document.getElementById("cartTotal");
    if (totalEl) totalEl.textContent = fmt(cartTotal(cart));
  }

  /* ---------- cart page + WhatsApp checkout ---------- */
  function renderCartPage() {
    var box = document.getElementById("cartPageItems");
    if (!box) return;
    var cart = loadCart();
    if (!cart.length) {
      box.innerHTML = '<p class="muted">Cart khaali hai. <a href="/shop.html">Shop</a> se products add karein.</p>';
    } else {
      box.innerHTML = cart.map(function (it, i) {
        var per = it.pack ? " (" + it.pack + ")" : "";
        return '<div class="cart-line">' +
          '<div class="cl-info"><div class="cl-name">' + it.name + per + '</div>' +
          '<div class="cl-price">' + fmt(it.price) + ' / ' + it.unit + (it.note ? ' &middot; ' + it.note : '') + '</div></div>' +
          '<div class="qty-ctl">' +
          '<button type="button" data-qty="-1" data-idx="' + i + '">&minus;</button>' +
          '<span>' + it.qty + '</span>' +
          '<button type="button" data-qty="1" data-idx="' + i + '">+</button>' +
          '</div>' +
          '<div style="min-width:86px;text-align:right;font-weight:700">' + fmt(it.price * it.qty) + '</div>' +
          '</div>';
      }).join("");
      box.querySelectorAll("[data-qty]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var cart2 = loadCart();
          var idx = Number(btn.getAttribute("data-idx"));
          cart2[idx].qty += Number(btn.getAttribute("data-qty"));
          if (cart2[idx].qty <= 0) cart2.splice(idx, 1);
          saveCart(cart2); syncCount(); renderDrawer(); renderCartPage();
        });
      });
    }
    var totalEl = document.getElementById("cartPageTotal");
    if (totalEl) totalEl.textContent = fmt(cartTotal(cart));
  }
  var checkoutForm = document.getElementById("checkoutForm");
  if (checkoutForm) {
    checkoutForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var cart = loadCart();
      if (!cart.length) { alert("Cart khaali hai — pehle products add karein."); return; }
      var name = document.getElementById("coName").value.trim();
      var phone = document.getElementById("coPhone").value.trim();
      var addr = document.getElementById("coAddress").value.trim();
      if (!name || !phone || !addr) { alert("Naam, phone aur delivery address zaroori hain."); return; }
      var lines = ["Assalam-o-Alaikum BuildMart,", "", "Order:"];
      cart.forEach(function (it) {
        var per = it.pack ? " (" + it.pack + ")" : "";
        lines.push("- " + it.qty + " x " + it.name + per + " — " + fmt(it.price * it.qty));
      });
      lines.push("", "Total: " + fmt(cartTotal(cart)), "");
      lines.push("Name: " + name, "Phone: " + phone, "Address: " + addr, "");
      lines.push("Rates updated " + RATES_DATE + " — please reconfirm before delivery.");
      window.open("https://wa.me/" + WA + "?text=" + encodeURIComponent(lines.join("\n")), "_blank");
    });
  }
  var clearBtn = document.getElementById("clearCartBtn");
  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      saveCart([]); syncCount(); renderDrawer(); renderCartPage();
    });
  }

  /* ---------- product page: paint pack selector ---------- */
  document.querySelectorAll('input[name="pack"]').forEach(function (radio) {
    radio.addEventListener("change", function () {
      var priceEl = document.getElementById("prodPrice");
      var addBtn = document.getElementById("prodAddBtn");
      if (!priceEl || !addBtn) return;
      var price = Number(radio.getAttribute("data-price"));
      var unit = radio.getAttribute("data-unit");
      var pack = radio.getAttribute("data-pack");
      priceEl.innerHTML = '<span class="price">' + fmt(price) + '</span> <span class="per">/ ' + unit + '</span>';
      addBtn.setAttribute("data-price", price);
      addBtn.setAttribute("data-unit", unit);
      addBtn.setAttribute("data-pack", pack);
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

  renderDrawer();
  renderCartPage();
  syncCount();
})();
"""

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
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{DOMAIN}{canonical}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{DOMAIN}{canonical}">
<meta property="og:image" content="{DOMAIN}{og}">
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
    return f"""<header id="siteHeader" class="site-header">
  <div class="header-inner">
    <a class="brand" href="/"><img src="/assets/logo.webp" alt="BuildMart — building material Lahore" class="brand-logo"><span class="brand-name">BuildMart</span></a>
    <nav class="main-nav" aria-label="Main menu">{links}</nav>
    <button class="cart-btn" type="button" data-open-cart aria-label="Open cart">Cart<span class="cart-count" id="cartCount">0</span></button>
  </div>
</header>
"""


def cart_drawer():
    return """<div class="drawer-overlay" id="drawerOverlay" data-close-cart></div>
<aside class="cart-drawer" id="cartDrawer" aria-label="Shopping cart">
  <header><h3>Your Cart</h3><button class="close-x" type="button" data-close-cart aria-label="Close cart">&times;</button></header>
  <div class="cart-items" id="cartItems"></div>
  <div class="cart-foot">
    <div class="row"><span>Total</span><b id="cartTotal">Rs 0</b></div>
    <a class="btn btn-blue" href="/cart.html" style="width:100%">Checkout — WhatsApp par order karein</a>
    <p class="small muted" style="margin-top:8px">Rates updated 30 Nov 2026 — order se pehle rate WhatsApp par reconfirm hoga.</p>
  </div>
</aside>
"""


def bottom_nav(active):
    def cls(href):
        return ' class="active"' if href == active else ""
    return f"""<nav class="bottom-nav" aria-label="Mobile menu"><div class="bn-inner">
  <a href="/"{cls("/")}>Home</a>
  <a href="/shop.html"{cls("/shop.html")}>Shop</a>
  <a href="/rates.html"{cls("/rates.html")}>Rates</a>
  <a href="/cost-calculator.html"{cls("/cost-calculator.html")}>Calculator</a>
  <a href="/cart.html" class="bn-cart"{cls("/cart.html")}>Cart <span class="cart-count">0</span></a>
</div></nav>
"""


def site_footer():
    cat_links = "".join(
        f'<li><a href="/{c["slug"]}/">{esc(c["name"])}</a></li>' for c in CATS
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
          <li><a href="/delivery.html">Delivery Info</a></li>
          <li><a href="/about.html">About Us</a></li>
          <li><a href="/contact.html">Contact</a></li>
          <li><a href="/privacy-policy.html">Privacy Policy</a></li>
        </ul>
      </div>
      <div>
        <h4>Contact</h4>
        <ul>
          <li>WhatsApp: <a href="{WA_URL}" target="_blank" rel="noopener">0304 7133516</a></li>
          <li>Email: <a href="mailto:{EMAIL}">{EMAIL}</a></li>
          <li>{CITY}, Pakistan</li>
          <li>Delivery: Lahore aur nearby areas</li>
        </ul>
      </div>
    </div>
    <div class="foot-bottom">&copy; 2026 BuildMart — buildmartlahore.company &middot; Rates updated {RATES_DATE} &middot; Market rates, WhatsApp par reconfirm karein.</div>
  </div>
</footer>
<script src="/app.js"></script>
</body>
</html>
"""


def page(title, desc, canonical, active, body, og_image=None, solid_header=False):
    h = head(title, desc, canonical, og_image)
    header_html = site_header(active)
    if solid_header:
        header_html = header_html.replace('class="site-header"', 'class="site-header solid"')
    return h + header_html + body + cart_drawer() + bottom_nav(active) + site_footer()


def rate_note():
    return (f'<div class="rate-note"><b>Rates updated {RATES_DATE} ({CITY}).</b> '
            "Ye market rates hain — cement aur sarya ke rates haftay mein kai baar badal sakte hain. "
            "Har order se pehle rate WhatsApp par reconfirm hota hai.</div>")


def add_to_cart_btn(cat_slug, p, pack=None, label="Add to Cart"):
    """data-* button for priced products; returns '' for null-price products."""
    price = cart_price(p, pack)
    if price is None:
        return ""
    unit = p["unit2"] if (pack == "drummy" and p.get("unit2")) else p["unit"]
    pk = p["pack"] if pack is None else (pack if pack == "gallon" else p["unit2"])
    if p.get("price_max") is not None:
        note = "starting price"
    elif p.get("price2") is not None and pack is None:
        note = "gallon price"
    else:
        note = ""
    return (f'<button type="button" class="btn" data-add-to-cart data-id="{cat_slug}/{p["slug"]}" '
            f'data-name="{esc(p["name"])}" data-price="{price}" data-unit="{esc(unit)}" '
            f'data-pack="{esc(pk)}" data-note="{note}">{label}</button>')


def wa_order_btn(p, label="WhatsApp par Order Karein"):
    msg = f"Assalam-o-Alaikum BuildMart, mujhe {p['name']} ({p['pack']}) chahiye. Rate confirm karein please."
    return f'<a class="btn btn-blue" href="{wa_text(msg)}" target="_blank" rel="noopener">{label}</a>'


def product_card(cat, p):
    img = asset_url(CAT_IMAGE[cat["slug"]])
    url = product_url(cat["slug"], p["slug"])
    search = f"{p['name']} {p['brand']} {cat['name']} {p['pack']}"
    actions = add_to_cart_btn(cat["slug"], p)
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
    return f"""<a class="cat-tile" href="/{cat['slug']}/">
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


def page_head(title, sub, breadcrumb=None):
    crumb = f'<div class="breadcrumb">{breadcrumb}</div>' if breadcrumb else ""
    return f'<div class="page-head"><div class="wrap">{crumb}<h1>{esc(title)}</h1><p>{sub}</p></div></div>'


def hero_section():
    slides = "".join(
        f'<div class="hero-slide"><img src="{asset_url(f"hero-{i+1}")}" alt="House under construction in Lahore"></div>'
        for i in range(5)
    )
    return f"""<section class="hero">
  <div class="hero-slides">{slides}</div>
  <div class="hero-content">
    <h1>Lahore mein building material — aaj ke rates, site par delivery</h1>
    <p>Cement, sarya, eent, bajri, sand, paint aur tiles — market rates ke saath order karein. Rate WhatsApp par reconfirm hota hai, delivery seedha aap ki site par.</p>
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
    return """<section class="search-bar"><div class="wrap">
  <div class="search-box">
    <input id="productSearch" type="search" placeholder="Cement, sarya, paint... dhoondein" aria-label="Search products">
    <button id="searchBtn" type="button">Search</button>
  </div>
  <p class="search-hint">Rates updated 30 Nov 2026 — neeche tamam products hain, naam ya brand likh kar filter karein.</p>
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


BLOG_POSTS = [
    {
        "slug": "cement-rate-today-lahore",
        "title": "Cement Rate Today in Lahore — 30 Nov 2026",
        "desc": "Lahore mein 50 kg cement bag ke aaj ke rates — Maple Leaf, DG Khan, Bestway, Lucky aur Fauji.",
        "img": "cat-cement",
        "body": f"""
<p>Lahore mein aaj 30 Nov 2026 ko 50 kg OPC cement bag ka rate brand ke hisaab se <b>Rs 1,530 se Rs 1,650</b> ke darmiyan hai. Neeche tamam brands ke rates hain — ye Lahore market rates hain.</p>
<table class="rate-table"><thead><tr><th>Brand</th><th>Pack</th><th>Rate</th></tr></thead><tbody>{cement_rows()}</tbody></table>
<h2>Cement ke rates kyun badalte hain?</h2>
<p>Cement ka rate fuel, transport aur demand ke saath badalta hai. Aik haftay mein rate kai baar upar neeche ho sakta hai — is liye bulk order se pehle hamesha aaj ka rate confirm karein. BuildMart par order se pehle rate WhatsApp par reconfirm hota hai.</p>
<h2>Kaunsa cement lein?</h2>
<p>Ghar ki tameer ke liye OPC 43 ya 53 grade aam tor par istemal hota hai. Maple Leaf, DG Khan aur Bestway Lahore mein sab se zyada bikte hain. Sulphate Resistant (SRC) cement un jagah ke liye hai jahan zameen mein namak ya seepage ka masla ho.</p>
<p><a class="btn btn-blue" href="/cement/">Cement shop karein</a></p>
""",
    },
    {
        "slug": "sarya-rate-per-ton-lahore",
        "title": "Sarya Rate Per Ton in Lahore — Grade 60, 30 Nov 2026",
        "desc": "Grade 60 sarya ka aaj ka rate Lahore mein — per ton aur per kg, 3/8, 1/2 aur 5/8 inch.",
        "img": "cat-sarya",
        "body": f"""
<p>Lahore mein aaj 30 Nov 2026 ko Grade 60 sarya ka rate size ke hisaab se <b>Rs 260,000 se Rs 263,000 per ton</b> hai. Sarya wazan ke hisaab se bikta hai — aik ton 1,000 kg hota hai.</p>
<table class="rate-table"><thead><tr><th>Size</th><th>Per Ton</th><th>Per Kg</th></tr></thead><tbody>{sarya_rows()}</tbody></table>
<h2>Grade 60 kyun?</h2>
<p>Grade 60 deformed steel bar columns, beams aur slabs ke liye standard hai. Grade 40 sasta hota hai lekin columns aur beams ke liye Grade 60 hi lein. Sarya khareedte waqt mill test certificate aur bar par brand ki embossing zaroor check karein.</p>
<h2>Kitna sarya chahiye?</h2>
<p>Grey structure ke liye aam andaza 3.2 kg per sq ft covered area hai. Apne ghar ka andaza lagane ke liye <a href="/cost-calculator.html">Cost Calculator</a> istemal karein.</p>
<p><a class="btn btn-blue" href="/sarya/">Sarya shop karein</a></p>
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
<p><a class="btn btn-blue" href="/tiles/">Tiles shop karein</a></p>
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
    body = hero_section() + search_section() + f"""
<section class="section"><div class="wrap">
  <h2>Categories</h2>
  <p class="sub">Har category ka apna page — rates ke saath.</p>
  <div class="cat-grid">{cats_html}</div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap">
  <h2>Best Sellers</h2>
  <p class="sub">Lahore mein sab se zyada mangwaya jaane wala material — aaj ke rates.</p>
  <div class="prod-grid">{best}</div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap">
  <h2>Order kaise karein — 3 steps</h2>
  <div class="steps">
    <div class="step"><div class="num">1</div><h3>Material chunein</h3><p>Product chunein aur cart mein daalein, ya seedha WhatsApp par likhein.</p></div>
    <div class="step"><div class="num">2</div><h3>WhatsApp par order bhejein</h3><p>Checkout par naam, phone aur delivery address likhein — order ek WhatsApp message mein jayega.</p></div>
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
    return page("BuildMart — Building Material Lahore | Cement, Sarya, Paint, Tiles",
                "Lahore mein building material — cement, sarya, eent, bajri, sand, paint aur tiles. Aaj ke rates, site par delivery, WhatsApp par order.",
                "/", "/", body)


def build_shop():
    sections = ""
    for c in CATS:
        cards = "".join(product_card(c, p) for p in c["products"])
        sections += f"""<section class="section" style="padding-top:0"><div class="wrap">
  <h2><a href="/{c['slug']}/">{esc(c['name'])}</a></h2>
  <p class="sub">{esc(c['unit_note'])}</p>
  <div class="prod-grid">{cards}</div>
</div></section>"""
    body = page_head("Shop — All Building Materials", "Tamam products aik jagah — rates ke saath. Cart mein daalein aur WhatsApp par order karein.", '<a href="/">Home</a> &rsaquo; Shop') + sections + f'<div class="wrap">{rate_note()}</div>'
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
            rows += (f'<tr><td><a href="{product_url(c["slug"], p["slug"])}">{esc(p["name"])}</a></td>'
                     f'<td>{esc(p["brand"])}</td><td>{esc(p["pack"])}</td><td class="num">{price}</td></tr>')
        sections += f"""<h2 style="margin-top:28px">{esc(c['name'])}</h2>
<table class="rate-table"><thead><tr><th>Product</th><th>Brand</th><th>Pack</th><th>Rate</th></tr></thead><tbody>{rows}</tbody></table>"""
    body = page_head(f"Today's Rates — {RATES_DATE}", "Lahore market rates — tamam products aik jagah.", '<a href="/">Home</a> &rsaquo; Rates') + f'<div class="wrap">{rate_note()}{sections}<p style="margin-top:18px"><a class="btn btn-blue" href="/shop.html">Shop karein</a></p></div>'
    return page(f"Today's Rates Lahore — {RATES_DATE} | BuildMart",
                f"Building material rates Lahore {RATES_DATE} — cement, sarya, bricks, bajri, sand, paint aur tiles.",
                "/rates.html", "/rates.html", body, solid_header=True)


def build_category(cat):
    cards = "".join(product_card(cat, p) for p in cat["products"])
    body = page_head(cat["name"], f"{len(cat['products'])} products &middot; {esc(cat['unit_note'])} — rates updated {RATES_DATE}.",
                    f'<a href="/">Home</a> &rsaquo; <a href="/shop.html">Shop</a> &rsaquo; {esc(cat["name"])}') + f"""
<section class="section"><div class="wrap">
  <div class="prod-grid">{cards}</div>
  {rate_note()}
</div></section>"""
    return page(f"{cat['name']} — Rates {RATES_DATE} | BuildMart",
                f"{cat['name']} Lahore — rates {RATES_DATE}. {len(cat['products'])} products, WhatsApp par order karein.",
                f"/{cat['slug']}/", "/shop.html", body, solid_header=True)


def build_product(cat, p):
    img = asset_url(CAT_IMAGE[cat["slug"]])
    url = product_url(cat["slug"], p["slug"])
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
        btn = add_to_cart_btn(cat["slug"], p)
        actions = btn.replace('class="btn"', 'class="btn" id="prodAddBtn"', 1)
    else:
        price_html = f'<div id="prodPrice">{price_display(p)}</div>'
        pack_html = ""
        actions = add_to_cart_btn(cat["slug"], p)
    others = [q for q in cat["products"] if q["slug"] != p["slug"]]
    related = "".join(product_card(cat, q) for q in others[:4])
    related_html = (f'<section class="section" style="padding-top:0"><div class="wrap"><h2>Isi category mein aur</h2>'
                    f'<div class="prod-grid">{related}</div></div></section>') if related else ""
    body = page_head(p["name"], f'{esc(p["brand"])} &middot; {esc(p["pack"])}',
                     f'<a href="/">Home</a> &rsaquo; <a href="/shop.html">Shop</a> &rsaquo; <a href="/{cat["slug"]}/">{esc(cat["name"])}</a> &rsaquo; {esc(p["name"])}') + f"""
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
{related_html}"""
    return page(f"{p['name']} — {fmt(p['price']) if p['price'] is not None else 'Rate on WhatsApp'} | BuildMart",
                f"{p['name']} ({p['pack']}) Lahore — rate {RATES_DATE}. WhatsApp par order karein.",
                url, "/shop.html", body, solid_header=True)

def build_cart():
    body = page_head("Cart — Checkout", "Apna order check karein, phir WhatsApp par bhejein.", '<a href="/">Home</a> &rsaquo; Cart') + """
<section class="section"><div class="wrap">
  <div class="calc-grid">
    <div>
      <h2 style="margin-bottom:12px">Aap ke items</h2>
      <div id="cartPageItems"></div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:14px">
        <b style="font-size:18px">Total: <span id="cartPageTotal">Rs 0</span></b>
        <button class="btn btn-ghost" type="button" id="clearCartBtn">Cart khaali karein</button>
      </div>
    </div>
    <div class="calc-box">
      <h2 style="margin-bottom:6px">Delivery details</h2>
      <p class="muted" style="margin-bottom:8px">Order WhatsApp par jayega — rate aur transport wahan reconfirm hoga.</p>
      <form class="form" id="checkoutForm">
        <label for="coName">Naam</label>
        <input id="coName" type="text" placeholder="Aap ka naam" required>
        <label for="coPhone">Phone / WhatsApp number</label>
        <input id="coPhone" type="tel" placeholder="03xx xxxxxxx" required>
        <label for="coAddress">Delivery address (site ka pata)</label>
        <textarea id="coAddress" rows="3" placeholder="House / street / area, Lahore" required></textarea>
        <button class="btn btn-blue" type="submit" style="width:100%;margin-top:18px">WhatsApp par Order Bhejein</button>
      </form>
      <p class="muted small" style="margin-top:12px">Bulk par 50% advance, halki cheezon par COD. Transport charges alag se hain.</p>
    </div>
  </div>
  """ + rate_note() + """
</div></section>"""
    return page("Cart — Checkout | BuildMart",
                "BuildMart cart — order WhatsApp par bhejein. Rates updated 30 Nov 2026.",
                "/cart.html", "/cart.html", body, solid_header=True)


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
    return page(f"{b['title']} | BuildMart", b["desc"], f"/blog/{b['slug']}/", "/blog/", body, solid_header=True)


def simple_page(slug, title, desc, heading, html_body):
    body = page_head(heading, desc, f'<a href="/">Home</a> &rsaquo; {esc(heading)}') + f"""
<section class="section"><div class="wrap"><div class="post">{html_body}</div></div></section>"""
    return page(f"{title} | BuildMart", desc, f"/{slug}.html", f"/{slug}.html", body, solid_header=True)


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
<li><b>WhatsApp:</b> <a href="{WA_URL}" target="_blank" rel="noopener">0304 7133516</a></li>
<li><b>Email:</b> <a href="mailto:{EMAIL}">{EMAIL}</a></li>
<li><b>City:</b> Lahore, Pakistan</li>
<li><b>Delivery:</b> Lahore aur nearby areas</li>
</ul>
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
<p>Checkout par aap jo naam, phone aur address dete hain, wo sirf aap ka order poora karne ke liye istemal hota hai — order WhatsApp par bheja jata hai aur kisi teesri party ko nahi becha jata.</p>
<p>Ye website koi account nahi banati aur koi password nahi mangti. Cart sirf aap ke apne browser mein save hota hai.</p>
<p>Sawal ho to rabta karein: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
""")
    return pages


# ---------------------------------------------------------------- build all

def main():
    files = []
    files.append(write("style.css", CSS))
    files.append(write("app.js", JS))
    files.append(write("CNAME", "buildmartlahore.company\n"))
    files.append(write("robots.txt", "User-agent: *\nAllow: /\nSitemap: https://buildmartlahore.company/sitemap.xml\n"))
    files.append(write("index.html", build_homepage()))
    files.append(write("shop.html", build_shop()))
    files.append(write("rates.html", build_rates()))
    files.append(write("cart.html", build_cart()))
    files.append(write("cost-calculator.html", build_calculator()))
    files.append(write("blog/index.html", build_blog_index()))
    for b in BLOG_POSTS:
        files.append(write(f"blog/{b['slug']}/index.html", build_blog_post(b)))
    for cat in CATS:
        files.append(write(f"{cat['slug']}/index.html", build_category(cat)))
        for p in cat["products"]:
            files.append(write(f"{cat['slug']}/{p['slug']}/index.html", build_product(cat, p)))
    for rel, content in build_static_pages().items():
        files.append(write(rel, content))
    urls = ["/", "/shop.html", "/rates.html", "/cart.html", "/cost-calculator.html", "/blog/",
            "/about.html", "/contact.html", "/delivery.html", "/privacy-policy.html"]
    for b in BLOG_POSTS:
        urls.append(f"/blog/{b['slug']}/")
    for cat in CATS:
        urls.append(f"/{cat['slug']}/")
        for p in cat["products"]:
            urls.append(product_url(cat["slug"], p["slug"]))
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f'  <url><loc>{DOMAIN}{u}</loc></url>\n' for u in urls)
               + "</urlset>\n")
    files.append(write("sitemap.xml", sitemap))
    print(f"Built {len(files)} files, {len(urls)} URLs in sitemap, {len(ALL_PRODUCTS)} products.")


if __name__ == "__main__":
    main()
