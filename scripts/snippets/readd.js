/* ---------- re-add a favourite ---------- */
function lastFinishedDate(w){
  var best = "";
  (w.drinks || []).forEach(function(d){ if (d.date && d.date > best) best = d.date; });
  return best;
}
/* The rating of the most recent tasting that gave one; else the wine's
   own rating. Null when nobody rated it. */
function lastRating(w){
  var ds = w.drinks || [];
  for (var i = ds.length - 1; i >= 0; i--){
    var r = num(ds[i].rating);
    if (r >= 1 && r <= 10) return Math.round(r);
  }
  var r2 = num(w.rating);
  return (r2 >= 1 && r2 <= 10) ? Math.round(r2) : null;
}
/* Finished bottles, most recently finished first (last drink date,
   then newest added). */
function finishedWines(){
  return wines.filter(isFinished).sort(function(a, b){
    return String(lastFinishedDate(b) || b.addedAt || "").localeCompare(String(lastFinishedDate(a) || a.addedAt || ""));
  });
}
function readdRowHTML(w){
  var r = lastRating(w);
  var d = lastFinishedDate(w);
  return '<button type="button" class="readd-row" data-readd="'+esc(w.id)+'">'
    + '<span class="thumb">'+thumbHTML(w)+'</span>'
    + '<span class="readd-body"><h3>'+esc([w.vintage, w.name].filter(Boolean).join(" "))+'</h3>'
    + '<span class="readd-meta">'+esc([w.producer, [w.region, w.country].filter(Boolean).join(", ")].filter(Boolean).join(" · "))+'</span>'
    + ((r || d) ? '<span class="readd-rating">'
      + (r ? glassesHTML(r)+'<span class="glasses-num">'+r+'/10</span>' : '')
      + (d ? '<span>Last drunk '+esc(fmtDate(d))+'</span>' : '')
      + '</span>' : '')
    + '</span><span class="readd-add">Re-add</span></button>';
}
function renderReaddList(){
  var list = finishedWines();
  var el = $("#readd-list"); if (!el) return;
  el.innerHTML = list.length ? list.map(readdRowHTML).join("")
    : '<p class="readd-empty">Nothing finished yet — log a bottle as drunk and it will wait here, ready to re-add.</p>';
}
function openReadd(){ renderReaddList(); openOv("ov-readd"); }
function readdWine(id){
  var w = byId(id); if (!w) return;
  w.qty = (+w.qty || 0) + 1;
  w.list = "cellar";
  save(); render(); closeOv("ov-readd");
  toast("Added back to your cellar — " + [w.vintage, w.name].filter(Boolean).join(" ") + ".");
}
(function readdInit(){
  var b = document.getElementById("btn-readd");
  if (b) b.addEventListener("click", openReadd);
  var list = document.getElementById("readd-list");
  if (list) list.addEventListener("click", function(e){
    var row = e.target.closest ? e.target.closest("[data-readd]") : null;
    if (row) readdWine(row.getAttribute("data-readd"));
  });
})();
