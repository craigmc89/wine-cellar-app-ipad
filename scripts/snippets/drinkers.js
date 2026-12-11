/* ---------- what drinkers say (community & customer reviews) ----------
   Shown on a wine's page only when every trusted critic score came
   back "No score published" — a blank scores section is a poor answer
   when drinkers have reviewed the bottle. Entries come from the
   server (/api/drinkers): retailer customer reviews, CellarTracker
   community tasting notes and, best-effort only, Vivino ratings
   picked up from search results. Never a guess: a review is only
   shown when its page names the exact wine. */
function sanitizeDrinkerReviews(reviews){
  if (!Array.isArray(reviews)) return [];
  return reviews.filter(function(r){
    return r && typeof r.source === "string" && r.source.length > 0;
  }).slice(0, 8).map(function(r){
    return { source: r.source.slice(0, 80),
      rating: r.rating == null ? null : String(r.rating).slice(0, 8),
      scale: r.scale == null ? null : String(r.scale).slice(0, 8),
      text: r.text == null ? null : String(r.text).slice(0, 600),
      sourceUrl: safeUrl(r.sourceUrl),
      checkedAt: typeof r.checkedAt === "string" ? r.checkedAt.slice(0, 10) : null };
  });
}
function fetchServerDrinkers(identity){
  /* Never throws: a failed lookup means "no reviews this time", not a
     broken save. The existing scores lookup still runs either way. */
  return fetch("/api/drinkers", { method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: identity.name || "", producer: identity.producer || "",
      vintage: identity.vintage || "", grapes: identity.grapes || "",
      region: identity.region || "", country: identity.country || "" })
  }).then(function(r){
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }).then(function(j){
    if (!j || !Array.isArray(j.reviews)) return null;
    return sanitizeDrinkerReviews(j.reviews);
  }).catch(function(){ return null; });
}
function scoresAllEmpty(scores){
  var list = sanitizeScores(scores);
  return list.length > 0 && list.every(function(s){ return !s.score; });
}
function drinkersSectionHTML(w){
  if (!scoresAllEmpty(w.scores)) return "";
  var list = sanitizeDrinkerReviews(w.drinkerReviews);
  var html = '<h3 class="sec">What drinkers say</h3>'
    + '<p class="muted" style="margin:0 0 10px">Community &amp; customer reviews — not critic scores.</p>';
  if (!list.length)
    return html + '<div id="detail-drinkers"><p class="muted" style="margin:0">No drinker reviews found yet — tap Refresh scores below to check again.</p></div>';
  html += '<div class="drinkers" id="detail-drinkers">' + list.map(function(r){
    var url = safeUrl(r.sourceUrl);
    return '<div class="finding"><div class="top"><span class="source">' + esc(r.source) + "</span>"
      + (r.rating ? '<span class="score">★ ' + esc(r.rating) + esc(r.scale || "/5") + "</span>" : "")
      + "</div>"
      + (r.text ? "<p>" + esc(r.text) + "</p>" : "")
      + (url ? '<a class="source-link" target="_blank" rel="noopener" href="' + esc(url) + '">Read at '
          + esc(sourceName(url)) + " ↗</a>" : "")
      + "</div>";
  }).join("") + "</div>";
  if (w.drinkerReviewsAt)
    html += '<p class="checked">Reviews checked ' + esc(fmtDate(w.drinkerReviewsAt)) + ".</p>";
  return html;
}
