
/* ---------- premium: price history chart ----------
   A clean line chart of the wine's real recorded prices (w.priceHistory,
   as saved by price checks and the daily cron). No invented points: with
   fewer than two recorded prices there is no chart, just an honest note. */
function priceChartHTML(w){
  var hist = (w.priceHistory || []).slice().sort(function(a,b){
    return String(a.date).localeCompare(String(b.date));
  });
  if (!hist.length) return "";
  if (hist.length === 1){
    return '<p class="muted" style="margin:10px 0 0">Only one price recorded so far ('
      + esc(fmtMoney(hist[0].price)) + ' on ' + esc(fmtDate(hist[0].date))
      + '). Check the price again later and a chart will build up here.</p>';
  }
  var W = 320, H = 118, PL = 40, PR = 10, PT = 16, PB = 20;
  var prices = hist.map(function(h){ return h.price; });
  var min = Math.min.apply(null, prices), max = Math.max.apply(null, prices);
  if (max === min){ max = min * 1.1 + 0.5; min = Math.max(0, min * 0.9 - 0.5); }
  var pad = (max - min) * 0.15; min = Math.max(0, min - pad); max = max + pad;
  function X(i){ return PL + (W - PL - PR) * (hist.length === 1 ? 0.5 : i / (hist.length - 1)); }
  function Y(p){ return PT + (H - PT - PB) * (1 - (p - min) / (max - min)); }
  var pts = hist.map(function(h, i){ return [X(i), Y(h.price)]; });
  var line = pts.map(function(p, i){ return (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); }).join(" ");
  var area = line + " L" + pts[pts.length - 1][0].toFixed(1) + " " + (H - PB)
    + " L" + pts[0][0].toFixed(1) + " " + (H - PB) + " Z";
  var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Price history: from '
    + esc(fmtMoney(hist[0].price)) + ' on ' + esc(fmtDate(hist[0].date)) + ' to '
    + esc(fmtMoney(hist[hist.length - 1].price)) + ' on ' + esc(fmtDate(hist[hist.length - 1].date))
    + ', ' + hist.length + ' checks.">';
  [min, (min + max) / 2, max].forEach(function(v){
    svg += '<line class="grid-line" x1="' + PL + '" y1="' + Y(v).toFixed(1) + '" x2="' + (W - PR)
      + '" y2="' + Y(v).toFixed(1) + '"/>'
      + '<text class="axis" x="' + (PL - 4) + '" y="' + (Y(v) + 3).toFixed(1)
      + '" text-anchor="end">' + esc(fmtMoney(Math.round(v * 100) / 100)) + '</text>';
  });
  var paid = num(w.price);
  if (paid){
    svg += '<line class="ref ref-paid" x1="' + PL + '" y1="' + Y(paid).toFixed(1) + '" x2="' + (W - PR)
      + '" y2="' + Y(paid).toFixed(1) + '"/>'
      + '<text class="axis ref-label" x="' + (W - PR) + '" y="' + Math.max(10, Y(paid) - 4).toFixed(1)
      + '" text-anchor="end" fill="#b3a08e">Paid ' + esc(fmtMoney(paid)) + '</text>';
  }
  var tp = num(w.targetPrice);
  if (w.list === "wishlist" && tp){
    svg += '<line class="ref ref-target" x1="' + PL + '" y1="' + Y(tp).toFixed(1) + '" x2="' + (W - PR)
      + '" y2="' + Y(tp).toFixed(1) + '"/>'
      + '<text class="axis ref-label" x="' + (W - PR) + '" y="' + Math.max(10, Y(tp) - 4).toFixed(1)
      + '" text-anchor="end" fill="#c14b68">Target ' + esc(fmtMoney(tp)) + '</text>';
  }
  svg += '<path class="area" d="' + area + '"/>'
    + '<path class="line" d="' + line + '"/>';
  pts.forEach(function(p, i){
    var last = i === pts.length - 1;
    svg += '<circle class="dot' + (last ? ' dot-last' : '') + '" cx="' + p[0].toFixed(1)
      + '" cy="' + p[1].toFixed(1) + '" r="' + (last ? 4.5 : 3) + '">'
      + '<title>' + esc(fmtMoney(hist[i].price)) + ' on ' + esc(fmtDate(hist[i].date)) + '</title></circle>';
  });
  svg += '<text class="axis" x="' + PL + '" y="' + (H - 6) + '">' + esc(fmtDate(hist[0].date)) + '</text>'
    + '<text class="axis" x="' + (W - PR) + '" y="' + (H - 6) + '" text-anchor="end">'
    + esc(fmtDate(hist[hist.length - 1].date)) + '</text></svg>';
  var legend = '<p class="chart-legend"><span><span class="sw"></span>Price checked</span>'
    + (paid ? '<span><span class="sw paid"></span>Paid ' + esc(fmtMoney(paid)) + '</span>' : '')
    + ((w.list === "wishlist" && tp) ? '<span><span class="sw target"></span>Target ' + esc(fmtMoney(tp)) + '</span>' : '')
    + '<span><span class="sw best"></span>Latest ' + esc(fmtMoney(hist[hist.length - 1].price)) + '</span></p>';
  return '<div class="price-chart">' + svg + '</div>' + legend;
}
