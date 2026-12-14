/* Recommendation prices: one search, one hard deadline.
   The retry chain inside searchWeb (server proxy, direct fetch, Brave,
   each retried once) can legitimately spend over three minutes on a
   single pick, and six picks run one after another — that is why the
   cards sat on "Finding best price…" for minutes in the live test.
   A pick that has not answered within the deadline is abandoned and
   the card falls back honestly ("Check price") instead of spinning;
   the next visit retries it. The deadline is comfortably above a
   healthy search (about 5–11s measured server-side) and far below
   the worst case. The late answer, if it ever arrives, is dropped. */
var REC_PRICE_DEADLINE_MS = 15000;
function runRecPriceQueue(){
  var c = recPriceQueue.shift();
  if (!c){ recPriceRunning = false; paintRecEnrichStatus(); return; }
  /* Prices run alongside the image queue now (at most two searches in
     flight): they used to wait for every bottle image to drain first,
     so the first price could not appear for a couple of minutes even
     when the searches themselves were fast. */
  recPriceRunning = true;
  delete recEnrichQueued[recKey(c) + ":price"];
  paintRecEnrichStatus();
  if (!recStillShown(c) || !recNeedsPrice(c)){ runRecPriceQueue(); return; }
  recEnrichSessionTried[recKey(c) + ":price"] = true;
  var e = recEnrichEntry(c), identity = recIdentity(c);
  var settled = false;
  var finish = function(){
    if (settled) return;
    settled = true;
    delay(900).then(runRecPriceQueue);
  };
  var deadline = setTimeout(function(){
    /* Timed out: record the attempt so the card falls back honestly
       instead of spinning, and the pick retries on a later visit. */
    if (!num(e.price)) e.priceTriedAt = todayISO();
    e.updatedAt = Date.now();
    saveRecEnrichment(); patchRecCard(c);
    finish();
  }, REC_PRICE_DEADLINE_MS);
  searchWeb(recDisplayName(c) + " wine buy price UK").then(function(results){
    if (settled) return; /* deadline already fired; drop the late answer */
    clearTimeout(deadline);
    var best = bestPriceFromResults(results, identity);
    if (best){
      e.price = best.price;
      e.priceSource = best.source;
      e.priceUrl = best.sourceUrl;
      e.priceAt = todayISO();
      e.priceCount = best.count;
      e.priceDirect = best.direct;
      e.priceTriedAt = null;
    } else if (!num(e.price)){
      e.priceTriedAt = todayISO();
    }
    e.updatedAt = Date.now();
    saveRecEnrichment(); patchRecCard(c);
    finish();
  }).catch(function(){
    if (settled) return;
    clearTimeout(deadline);
    /* Failed search: record the attempt, as the no-price branch does,
       so the card shows the honest fallback instead of staying pending. */
    if (!num(e.price)) e.priceTriedAt = todayISO();
    e.updatedAt = Date.now();
    saveRecEnrichment(); patchRecCard(c);
    finish();
  });
}
