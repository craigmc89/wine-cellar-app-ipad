/* ---------- tasting notebook: monogram, style dots, tasting inputs ----------
   Warm notebook restyle additions. Wine-level tasting fields live flat on
   the wine (w.rating 1–10, w.flavours [], w.acidity/tannin/body 1–5);
   drink-level fields live flat on each drink entry (d.flavours,
   d.acidity/tannin/body). Old entries without them load fine. */
var FLAVOURS = ["Cherry","Raspberry","Strawberry","Plum","Blackberry","Blackcurrant",
  "Citrus","Apple","Pear","Peach","Floral","Rose","Herbal","Mint",
  "Spice","Pepper","Vanilla","Oak","Chocolate","Coffee","Leather","Earthy","Mineral","Honey"];
var STYLE_DOT = {Red:"#6E2133",White:"#C9A24B","Rosé":"#D89A9A",Sparkling:"#7A9B8A",Orange:"#C47A3A",Fortified:"#6E3A5A",Other:"#756E68"};
function styleDotHTML(style){
  var c = STYLE_DOT[style] || STYLE_DOT.Other;
  return '<span class="style-dot" style="background:'+c+'" title="'+esc(style||"Other")+'"></span>';
}
function monogramHTML(w){
  var letters = "";
  var p = String(w.producer||"").trim(), n = String(w.name||"").trim();
  if (p) letters += p.charAt(0);
  if (n) letters += n.charAt(0);
  if (!letters) letters = "W";
  return '<span class="monogram" aria-hidden="true">'+esc(letters.toUpperCase())+'</span>';
}
/* Row rating: average of drink ratings, else the wine's own rating. */
function wineRating(w){
  var a = avgRating(w);
  if (a) return a;
  var r = num(w.rating);
  return (r >= 1 && r <= 10) ? r : null;
}
function sanitizeStep(v){ var n = parseInt(v, 10); return (n >= 1 && n <= 5) ? n : 0; }
function sanitizeFlavours(v){
  if (!Array.isArray(v)) return [];
  return v.filter(function(f){ return typeof f === "string" && FLAVOURS.indexOf(f) !== -1; }).slice(0, 8);
}
function sanitizeRating10(v){ var n = num(v); return (n >= 1 && n <= 10) ? Math.round(n) : null; }
function sanitizeTastingFlat(o){
  if (!o || typeof o !== "object") return;
  o.flavours = sanitizeFlavours(o.flavours);
  o.acidity = sanitizeStep(o.acidity);
  o.tannin = sanitizeStep(o.tannin);
  o.body = sanitizeStep(o.body);
}
function sanitizeWineTasting(w){
  sanitizeTastingFlat(w);
  w.rating = sanitizeRating10(w.rating);
}
function sanitizeDrinks(w){
  if (!Array.isArray(w.drinks)){ w.drinks = []; return; }
  w.drinks = w.drinks.filter(function(d){ return d && typeof d === "object"; }).map(function(d){
    d.date = typeof d.date === "string" ? d.date.slice(0, 10) : "";
    d.rating = (num(d.rating) >= 0 && num(d.rating) <= 10) ? Math.round(num(d.rating)) : 0;
    d.notes = typeof d.notes === "string" ? d.notes.slice(0, 1000) : "";
    sanitizeTastingFlat(d);
    return d;
  });
}
/* Flavour tags + stepper summary for a wine or a drink entry. "" when
   nothing was recorded, so old entries render exactly as before. */
function tastingLineHTML(t){
  if (!t) return "";
  var parts = [];
  var fl = sanitizeFlavours(t.flavours);
  if (fl.length) parts.push('<span class="taste-tags">' + fl.map(function(f){
    return '<span class="taste-tag">'+esc(f)+'</span>';
  }).join("") + '</span>');
  var steps = [["Acidity", t.acidity], ["Tannin", t.tannin], ["Body", t.body]]
    .filter(function(s){ return sanitizeStep(s[1]) > 0; })
    .map(function(s){ return esc(s[0]) + " " + sanitizeStep(s[1]) + "/5"; });
  if (steps.length) parts.push('<span class="taste-steps">' + steps.join(" · ") + '</span>');
  if (!parts.length) return "";
  return '<div class="tasting">' + parts.join("") + '</div>';
}

/* Tasting inputs: flavour chips + 1–5 steppers, on the add/edit form
   (wine-level first taste) and the log-a-drink form (per tasting). */
var formTastingRating = 0, formFlavours = [], formTasting = { acidity: 0, tannin: 0, body: 0 };
var drinkFlavours = [], drinkTasting = { acidity: 0, tannin: 0, body: 0 };
function buildFlavourChips(id, getList, setList){
  var wrap = document.getElementById(id);
  if (!wrap) return;
  wrap.innerHTML = "";
  FLAVOURS.forEach(function(f){
    var b = document.createElement("button");
    b.type = "button"; b.className = "flavour-chip"; b.textContent = f;
    b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", function(){
      var list = getList();
      var i = list.indexOf(f);
      if (i === -1){ if (list.length < 8) list.push(f); }
      else list.splice(i, 1);
      setList(list);
      paintFlavourChips();
    });
    wrap.appendChild(b);
  });
}
function paintFlavourChips(){
  [["form-flavours", formFlavours], ["drink-flavours", drinkFlavours]].forEach(function(pair){
    var wrap = document.getElementById(pair[0]);
    if (!wrap) return;
    Array.prototype.forEach.call(wrap.children, function(b){
      b.setAttribute("aria-pressed", pair[1].indexOf(b.textContent) !== -1 ? "true" : "false");
    });
  });
}
function paintSteppers(){
  $$(".stepper").forEach(function(s){
    var scope = s.getAttribute("data-scope"), key = s.getAttribute("data-key");
    var v = scope === "form" ? formTasting[key] : drinkTasting[key];
    var out = s.querySelector("output");
    if (out) out.textContent = v ? String(v) : "–";
  });
}
function paintFormRating(){
  $$("#form-rating-pick button").forEach(function(x, idx){
    x.setAttribute("aria-pressed", idx + 1 === formTastingRating ? "true" : "false");
  });
}
function paintFormTasting(){ paintFormRating(); paintFlavourChips(); paintSteppers(); }
function resetFormTasting(){
  formTastingRating = 0; formFlavours = []; formTasting = { acidity: 0, tannin: 0, body: 0 };
  paintFormTasting();
}
function resetDrinkTasting(){
  drinkFlavours = []; drinkTasting = { acidity: 0, tannin: 0, body: 0 };
  paintFlavourChips(); paintSteppers();
}
(function buildTastingInputs(){
  var wrap = $("#form-rating-pick");
  if (wrap){
    for (var i = 1; i <= 10; i++){
      (function(n){
        var b = document.createElement("button");
        b.type = "button"; b.textContent = n; b.setAttribute("aria-pressed", "false");
        b.setAttribute("aria-label", n + " out of 10");
        b.addEventListener("click", function(){
          formTastingRating = formTastingRating === n ? 0 : n;
          paintFormRating();
        });
        wrap.appendChild(b);
      })(i);
    }
  }
  buildFlavourChips("form-flavours", function(){ return formFlavours; }, function(l){ formFlavours = l; });
  buildFlavourChips("drink-flavours", function(){ return drinkFlavours; }, function(l){ drinkFlavours = l; });
  $$(".stepper button").forEach(function(btn){
    btn.addEventListener("click", function(){
      var s = btn.closest(".stepper");
      var scope = s.getAttribute("data-scope"), key = s.getAttribute("data-key");
      var st = scope === "form" ? formTasting : drinkTasting;
      var v = (st[key] || 0) + parseInt(btn.getAttribute("data-step"), 10);
      st[key] = Math.max(0, Math.min(5, v));
      paintSteppers();
    });
  });
})();
