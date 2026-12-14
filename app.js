
(function () {
  "use strict";
  var WA = "923055166504";
  var RATES_DATE = "11 Dec 2026";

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
