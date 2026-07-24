// ---------------- Tabs ----------------
const tabs = document.querySelectorAll(".tab");
const views = {
  search: document.getElementById("view-search"),
  nearby: document.getElementById("view-nearby"),
  manifest: document.getElementById("view-manifest"),
};

tabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    tabs.forEach((t) => {
      t.classList.remove("active");
      t.setAttribute("aria-selected", "false");
    });
    tab.classList.add("active");
    tab.setAttribute("aria-selected", "true");

    Object.values(views).forEach((v) => v.classList.remove("active"));
    views[tab.dataset.tab].classList.add("active");

    if (tab.dataset.tab === "manifest") loadManifest();
    if (tab.dataset.tab === "nearby") loadNearby();
  });
});

// ---------------- Geolocation ----------------
let userCoords = null; // { lat, lng }

const locateBtn = document.getElementById("locate-btn");
const radiusSelect = document.getElementById("radius-select");
const locationStatus = document.getElementById("location-status");

locateBtn.addEventListener("click", () => {
  if (!navigator.geolocation) {
    locationStatus.textContent = "Geolocation isn't supported by this browser.";
    return;
  }
  locateBtn.disabled = true;
  locationStatus.textContent = "Finding your location…";
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      userCoords = { lat: pos.coords.latitude, lng: pos.coords.longitude };
      locationStatus.textContent = `Location set (±${Math.round(pos.coords.accuracy)}m) — ranking by distance`;
      locationStatus.classList.add("active");
      locateBtn.disabled = false;
      if (input.value.trim()) runSearch(input.value.trim());
      if (views.nearby.classList.contains("active")) loadNearby();
    },
    (err) => {
      locationStatus.textContent = "Couldn't get your location: " + err.message;
      locateBtn.disabled = false;
    },
    { enableHighAccuracy: true, timeout: 10000 }
  );
});

radiusSelect.addEventListener("change", () => {
  if (userCoords && input.value.trim()) runSearch(input.value.trim());
  if (userCoords && views.nearby.classList.contains("active")) loadNearby();
});

// ---------------- Search ----------------
const form = document.getElementById("search-form");
const input = document.getElementById("search-input");
const resultsEl = document.getElementById("results");

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const q = input.value.trim();
  if (q) runSearch(q);
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    input.value = chip.dataset.query;
    runSearch(chip.dataset.query);
  });
});

async function runSearch(query) {
  resultsEl.innerHTML = `<div class="state-msg">Searching…</div>`;
  try {
    let url = `/api/search?q=${encodeURIComponent(query)}`;
    if (userCoords) {
      url += `&lat=${userCoords.lat}&lng=${userCoords.lng}&radius_km=${radiusSelect.value}`;
    }
    const res = await fetch(url);
    const data = await res.json();
    renderResults(data);
  } catch (err) {
    resultsEl.innerHTML = `<div class="state-msg">Something went wrong reaching the server. Is app.py running?</div>`;
    console.error(err);
  }
}

function renderResults(data) {
  if (!data.found) {
    resultsEl.innerHTML = `<div class="state-msg">No matching medicine found for "${escapeHtml(data.query)}". Try a different spelling.</div>`;
    return;
  }

  const best = data.best_match;
  const inStock = data.in_stock || [];
  const outStock = data.out_of_stock || [];

  let html = `<div class="label-card">
    <div class="label-top">
      <div>
        <p class="label-name">${escapeHtml(best.name)}</p>
        <p class="label-meta">${escapeHtml(best.generic_name || "")} · ${escapeHtml(best.category || "")}</p>
      </div>
      <div class="confidence">
        match confidence<br><strong>${best.confidence}%</strong>
        <div class="stamp ${inStock.length ? "in-stock" : "out-of-stock"}">
          ${inStock.length ? "In Stock" : "Out of Stock"}
        </div>
      </div>
    </div>`;

  if (data.location_used) {
    html += `<p class="section-label">Ranked by distance from you${data.radius_km ? ` · within ${data.radius_km} km` : ""}</p>`;
  }

  if (inStock.length) {
    html += `<p class="section-label">Available at ${inStock.length} pharmacy${inStock.length > 1 ? "ies" : ""}</p>`;
    inStock.forEach((a) => { html += pharmacyRow(a, true); });
  }

  if (outStock.length) {
    html += `<p class="section-label">Out of stock</p>`;
    outStock.forEach((a) => { html += pharmacyRow(a, false); });
  }

  if (!inStock.length && data.substitutes && data.substitutes.length) {
    html += `<div class="substitute-block">
      <p class="section-label">AI suggested substitutes</p>`;
    data.substitutes.forEach((s) => {
      const has = s.available_at && s.available_at.length;
      html += `<div class="sub-row">
        <span class="sub-name">${escapeHtml(s.name)}</span>
        <span class="sub-status ${has ? "ok" : "no"}">
          ${has ? `available at ${s.available_at.length} pharmacy${s.available_at.length > 1 ? "ies" : ""}` : "not stocked nearby"}
        </span>
      </div>`;
    });
    html += `</div>`;
  }

  html += `</div>`;

  if (data.other_matches && data.other_matches.length) {
    html += `<div class="other-matches">Other possible matches: ${data.other_matches
      .map((m) => `${escapeHtml(m.name)} (${m.confidence}%)`)
      .join(", ")}</div>`;
  }

  resultsEl.innerHTML = html;
}

function pharmacyRow(a, available) {
  const distance = a.distance_km !== undefined
    ? `<div class="ph-distance">${a.distance_km} km away</div>` : "";
  return `<div class="pharmacy-row ${available ? "" : "unavailable"}">
    <div>
      <div class="ph-name">${escapeHtml(a.pharmacy)}</div>
      <div class="ph-area">${escapeHtml(a.area)}</div>
      ${distance}
    </div>
    <div class="ph-stat">
      ${available ? `${a.stock} units · ₹${a.price.toFixed(2)}` : "0 units"}
    </div>
  </div>`;
}

// ---------------- Nearby pharmacies ----------------
const nearbyList = document.getElementById("nearby-list");

async function loadNearby() {
  if (!userCoords) {
    nearbyList.innerHTML = `<div class="state-msg">Tap "Use my location" on the Search tab to see nearby pharmacies.</div>`;
    return;
  }
  nearbyList.innerHTML = `<div class="state-msg">Finding nearby pharmacies…</div>`;
  try {
    const res = await fetch(`/api/pharmacies?lat=${userCoords.lat}&lng=${userCoords.lng}&radius_km=${radiusSelect.value}`);
    const data = await res.json();
    renderNearby(data.pharmacies);
  } catch (err) {
    nearbyList.innerHTML = `<div class="state-msg">Could not load nearby pharmacies.</div>`;
    console.error(err);
  }
}

function renderNearby(pharmacies) {
  if (!pharmacies || !pharmacies.length) {
    nearbyList.innerHTML = `<div class="state-msg">No pharmacies found in that radius. Try a wider radius.</div>`;
    return;
  }
  nearbyList.innerHTML = pharmacies.map((p) => `
    <div class="manifest-row">
      <span class="urgency-dot low"></span>
      <div class="m-main">
        <div class="m-med">${escapeHtml(p.pharmacy)}</div>
        <div class="m-ph">${escapeHtml(p.area)}</div>
      </div>
      <div class="m-days"><strong>${p.distance_km}</strong> km away</div>
    </div>
  `).join("");
}

// ---------------- Manifest / alerts ----------------
const manifestList = document.getElementById("manifest-list");
const thresholdSelect = document.getElementById("threshold-select");

thresholdSelect.addEventListener("change", loadManifest);

async function loadManifest() {
  manifestList.innerHTML = `<div class="state-msg">Loading manifest…</div>`;
  try {
    const threshold = thresholdSelect.value;
    const res = await fetch(`/api/alerts?threshold_days=${threshold}`);
    const data = await res.json();
    renderManifest(data.alerts);
  } catch (err) {
    manifestList.innerHTML = `<div class="state-msg">Could not load the manifest.</div>`;
    console.error(err);
  }
}

function renderManifest(alerts) {
  if (!alerts || !alerts.length) {
    manifestList.innerHTML = `<div class="state-msg">No urgent restocks — every pharmacy is holding healthy stock.</div>`;
    return;
  }
  manifestList.innerHTML = alerts
    .map((a) => {
      const urgent = a.stock === 0;
      return `<div class="manifest-row">
        <span class="urgency-dot ${urgent ? "urgent" : "low"}"></span>
        <div class="m-main">
          <div class="m-med">${escapeHtml(a.medicine)}</div>
          <div class="m-ph">${escapeHtml(a.pharmacy)}</div>
        </div>
        <div class="m-days">
          <strong>${a.stock}</strong> units left<br>
          ~${a.predicted_days_remaining}d remaining
        </div>
      </div>`;
    })
    .join("");
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

// initial empty state
resultsEl.innerHTML = `<div class="state-msg">Search above to see live pharmacy stock.</div>`;
