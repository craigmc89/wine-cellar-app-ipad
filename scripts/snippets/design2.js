/* ---------- design improvements, round 2 ----------
   Bottle-page hero helpers, filled-glass ratings, stats visuals,
   card quick actions, sort control. No data or feature changes;
   every helper below reuses the existing functions. */

/* 6. Filled-glass rating: ten small wine glasses, filled to the
   rounded rating. The number is kept alongside by the caller —
   the glasses never replace it. */
function glassesHTML(rating){
  var r = Math.round(num(rating) || 0);
  if (r < 0) r = 0; if (r > 10) r = 10;
  var out = '<span class="glasses" aria-hidden="true">';
  for (var i = 1; i <= 10; i++){
    var full = i <= r;
    out += '<svg viewBox="0 0 12 16" class="' + (full ? "g-full" : "g-empty") + '">'
      + '<path d="M2 1h8v3.2a4 4 0 0 1-8 0V1z" fill="' + (full ? "currentColor" : "none") + '"'
      + (full ? "" : ' stroke="currentColor" stroke-width="1.1"') + '/>'
      + '<path d="M6 8.5V13M3.2 14.5h5.6" fill="none" stroke="currentColor" stroke-width="1.1" stroke-linecap="round"/></svg>';
  }
  return out + '</span>';
}

/* 3. Stats visuals: bottles in the cellar by style as small bars,
   and the average rating as a gauge. Honest with one bottle (a
   single bar) and hidden entirely with an empty cellar. Called
   from render(), next to the four stat numbers. */
function renderStatVisuals(){
  var el = document.getElementById("stat-visuals");
  if (!el) return;
  var cellar = wines.filter(function(w){ return w.list === "cellar" && (+w.qty || 0) > 0; });
  if (!cellar.length){ el.style.display = "none"; el.innerHTML = ""; return; }
  el.style.display = "";
  var styles = ["Red", "White", "Rosé", "Orange", "Sparkling"];
  var counts = {};
  cellar.forEach(function(w){
    var s = styles.indexOf(w.style) !== -1 ? w.style : "Other";
    counts[s] = (counts[s] || 0) + 1;
  });
  if (counts.Other) styles.push("Other");
  var max = 0;
  styles.forEach(function(s){ if ((counts[s] || 0) > max) max = counts[s] || 0; });
  var bars = styles.map(function(s){
    var c = counts[s] || 0;
    var pct = max ? Math.round(c / max * 100) : 0;
    return '<div class="sv-row"><span class="sv-label">' + esc(s) + '</span>'
      + '<span class="sv-track"><span class="sv-fill" style="width:' + pct + '%"></span></span>'
      + '<span class="sv-count">' + c + '</span></div>';
  }).join("");
  var ratings = [];
  wines.forEach(function(w){ (w.drinks || []).forEach(function(d){ if (d.rating > 0) ratings.push(d.rating); }); });
  var gauge;
  if (ratings.length){
    var avg = ratings.reduce(function(a, b){ return a + b; }, 0) / ratings.length;
    gauge = '<div class="sv-gauge"><span class="sv-gauge-label">Average rating</span>'
      + '<span class="sv-track"><span class="sv-fill" style="width:' + Math.round(avg / 10 * 100) + '%"></span></span>'
      + '<span class="sv-count">' + avg.toFixed(1) + '/10 · ' + ratings.length + ' tasting' + (ratings.length === 1 ? "" : "s") + '</span></div>';
  } else {
    gauge = '<div class="sv-gauge"><span class="sv-gauge-label">Average rating</span>'
      + '<span class="sv-note">No ratings yet — log a drink to start your average.</span></div>';
  }
  el.innerHTML = '<div class="sv-title">Cellar by style</div>' + bars + gauge;
}

/* 4. Wishlist toggle, shared by the detail sheet and the card quick
   action so the logic lives in exactly one place. */
function toggleWineList(w){
  w.list = w.list === "wishlist" ? "cellar" : "wishlist";
  if (w.list === "cellar" && (+w.qty || 0) === 0) w.qty = 1;
  save(); render();
  toast(w.list === "cellar" ? "Moved to your cellar." : "Moved to your wishlist.");
}

/* 7. Sort control: session-only, default keeps the current order
   (cellar first, then finished, then wishlist; newest added first
   inside each group). Works with the search and filter chips
   because render() applies all three to the same list. */
var sortBy = "default";
function sortWines(a, b){
  var rank = function(w){ return w.list === "wishlist" ? 2 : (isFinished(w) ? 1 : 0); };
  var byAddedDesc = function(x, y){ return String(y.addedAt || "").localeCompare(String(x.addedAt || "")); };
  var ratingOf = function(w){ var r = wineRating(w); return r == null ? -1 : r; };
  var priceOf = function(w){ var p = num(w.marketPrice) || num(w.price); return p ? p : -1; };
  var vintOf = function(w){ var v = parseInt(w.vintage, 10); return isNaN(v) ? -1 : v; };
  switch (sortBy){
    case "rating": return (ratingOf(b) - ratingOf(a)) || byAddedDesc(a, b);
    case "vintage-desc": return (vintOf(b) - vintOf(a)) || byAddedDesc(a, b);
    case "vintage-asc": return (vintOf(a) - vintOf(b)) || byAddedDesc(a, b);
    case "price-desc": return (priceOf(b) - priceOf(a)) || byAddedDesc(a, b);
    case "price-asc": return (priceOf(a) - priceOf(b)) || byAddedDesc(a, b);
    case "added-desc": return byAddedDesc(a, b);
    case "added-asc": return byAddedDesc(b, a);
    default: return rank(a) - rank(b) || byAddedDesc(a, b);
  }
}

(function design2Init(){
  var sortSel = document.getElementById("sort-by");
  if (sortSel) sortSel.addEventListener("change", function(){
    sortBy = sortSel.value; render();
  });
})();
