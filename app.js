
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
