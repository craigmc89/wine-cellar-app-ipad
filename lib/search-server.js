/**
 * Server-side port of the dashboard's web-search and price logic.
 *
 * The functions below are the same logic as the GitHub Pages dashboard
 * (public/index.html), moved server-side so lookups run from Vercel
 * instead of from the tablet: no CORS proxies, no per-device rate limits.
 * (The phone app's daily cron can check wishlist prices while the app is
 * closed; this iPad app has no cron — price checks run when it is opened.)
 * Only the search + price-extraction subset is ported — details, tasting
 * notes and images are still extracted in the browser from these same
 * search results; the cron only needs prices.
 */
import { parse as parseHtml } from "node-html-parser";

export function fold(s) {
  return String(s || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/&/g, " and ")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

export function hasPhrase(hayFolded, phrase) {
  const p = fold(phrase);
  if (!p) return false;
  return (" " + hayFolded + " ").indexOf(" " + p + " ") !== -1;
}

export function cleanText(s) {
  return String(s || "")
    .replace(/\*\*/g, " ")
    .replace(/\\([*_`])/g, "$1")
    .replace(/\s+/g, " ")
    .trim();
}

export function safeUrl(v) {
  if (typeof v !== "string") return null;
  try {
    const u = new URL(v.trim());
    if (u.protocol !== "https:" && u.protocol !== "http:") return null;
    return u.href;
  } catch {
    return null;
  }
}

export function hostOf(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "").toLowerCase();
  } catch {
    return "";
  }
}

export function sourceName(url, fallback) {
  let host = "";
  try {
    host = new URL(url).hostname.replace(/^www\./, "");
  } catch {}
  const known = {
    "cellartracker.com": "CellarTracker",
    "vivino.com": "Vivino",
    "wine-searcher.com": "Wine-Searcher",
    "decanter.com": "Decanter",
    "wine.com": "Wine.com",
    "winespectator.com": "Wine Spectator",
    "wineenthusiast.com": "Wine Enthusiast",
    "jamessuckling.com": "James Suckling",
    "robertparker.com": "Robert Parker Wine Advocate",
    "vinous.com": "Vinous",
    "jancisrobinson.com": "Jancis Robinson",
    "timatkin.com": "Tim Atkin",
    "bbr.com": "Berry Bros. & Rudd",
    "thewinecellarinsider.com": "The Wine Cellar Insider",
    "hatchmansfield.com": "Hatch Mansfield",
    "errazuriz.com": "Errázuriz",
    "tesco.com": "Tesco",
    "majestic.co.uk": "Majestic",
    "sainsburys.co.uk": "Sainsbury's",
    "waitrosecellar.com": "Waitrose Cellar",
    "laithwaites.co.uk": "Laithwaites",
    "virginwines.co.uk": "Virgin Wines",
    "nakedwines.com": "Naked Wines",
    "thewinesociety.com": "The Wine Society",
    "winedirect.co.uk": "Wine Direct",
    "threepillarswine.co.uk": "Three Pillars Wine",
    "vinvm.co.uk": "VINVM",
    "millesima.co.uk": "Millesima",
    "laywheeler.com": "Lay & Wheeler",
  };
  if (known[host]) return known[host];
  if (fallback) return cleanText(fallback);
  return host || "Source";
}

const STOP = {
  wine: 1, wines: 1, the: 1, de: 1, del: 1, di: 1, da: 1, do: 1, la: 1,
  le: 1, les: 1, du: 1, des: 1, y: 1, e: 1, and: 1, of: 1, red: 1,
  white: 1, vina: 1, bodega: 1, bodegas: 1, winery: 1, estate: 0,
};

export function tokens(s) {
  return fold(s)
    .split(" ")
    .filter((t) => t.length > 2 && !STOP[t] && !/^(19|20)\d{2}$/.test(t));
}

export function resultYears(r) {
  return (r.title + " " + r.snippet + " " + r.url).match(/\b(19|20)\d{2}\b/g) || [];
}

export function relevance(r, identity) {
  const hay = fold(r.title + " " + r.snippet + " " + r.url);
  const producerTokens = tokens(identity.producer);
  const nameTokens = tokens(identity.name);
  if (producerTokens.length) {
    const producerHit = producerTokens.some((t) => hasPhrase(hay, t));
    if (!producerHit) return -1;
  }
  if (!nameTokens.length) return -1;
  const hits = nameTokens.filter((t) => hasPhrase(hay, t)).length;
  if (nameTokens.length === 1 && hits < 1) return -1;
  if (nameTokens.length > 1 && hits < Math.ceil(nameTokens.length / 2)) return -1;
  /* A different grape in the title is a different wine (Estate Chardonnay
     is not the Estate Malbec), as is a Gran Reserva when the label isn't. */
  const knownGrapes = grapesInText((identity.grapes || "") + " " + identity.name);
  if (knownGrapes.length) {
    const titleGrapes = grapesInText(r.title);
    const foreign = titleGrapes.filter((g) => knownGrapes.indexOf(g) === -1);
    if (foreign.length && !titleGrapes.some((g) => knownGrapes.indexOf(g) !== -1))
      return -1;
  }
  if (hasPhrase(fold(r.title), "gran reserva") && !hasPhrase(fold(identity.name), "gran"))
    return -1;
  let score = hits * 2 + (producerTokens.length ? 3 : 0);
  if (identity.vintage && resultYears(r).indexOf(String(identity.vintage)) !== -1) score += 3;
  if (/cellartracker|vivino|decanter|wine-searcher|wine\.com/.test(r.url)) score += 1;
  return score;
}

const GRAPES = [
  ["Cabernet Sauvignon", "Red"], ["Cabernet Franc", "Red"], ["Merlot", "Red"], ["Malbec", "Red"],
  ["Pinot Noir", "Red"], ["Syrah", "Red"], ["Shiraz", "Red"], ["Grenache", "Red"], ["Garnacha", "Red"],
  ["Tempranillo", "Red"], ["Sangiovese", "Red"], ["Nebbiolo", "Red"], ["Barbera", "Red"],
  ["Montepulciano", "Red"], ["Primitivo", "Red"], ["Zinfandel", "Red"], ["Petit Verdot", "Red"],
  ["Mourvèdre", "Red"], ["Monastrell", "Red"], ["Carignan", "Red"], ["Cinsault", "Red"],
  ["Pinotage", "Red"], ["Carmenère", "Red"], ["Tannat", "Red"], ["Touriga Nacional", "Red"],
  ["Nero d'Avola", "Red"], ["Aglianico", "Red"], ["Corvina", "Red"], ["Gamay", "Red"],
  ["Chardonnay", "White"], ["Sauvignon Blanc", "White"], ["Riesling", "White"],
  ["Pinot Grigio", "White"], ["Pinot Gris", "White"], ["Chenin Blanc", "White"],
  ["Viognier", "White"], ["Gewürztraminer", "White"], ["Albariño", "White"],
  ["Verdejo", "White"], ["Godello", "White"], ["Grüner Veltliner", "White"],
  ["Sémillon", "White"], ["Muscat", "White"], ["Moscato", "White"], ["Prosecco", "Sparkling"],
  ["Glera", "Sparkling"], ["Vermentino", "White"], ["Fiano", "White"], ["Greco", "White"],
  ["Cortese", "White"], ["Garganega", "White"], ["Trebbiano", "White"], ["Macabeo", "White"],
  ["Xarel·lo", "White"], ["Parellada", "White"], ["Torrontés", "White"], ["Colombard", "White"],
  ["Melon de Bourgogne", "White"], ["Aligoté", "White"], ["Marsanne", "White"], ["Roussanne", "White"],
  ["Touriga Franca", "Red"], ["Tinta Roriz", "Red"], ["Negroamaro", "Red"], ["Petite Sirah", "Red"],
  ["Graciano", "Red"], ["Mazuelo", "Red"], ["Rondinella", "Red"], ["Picpoul", "White"],
  ["Assyrtiko", "White"], ["Palomino", "Fortified"], ["Pedro Ximénez", "Fortified"],
];

export function grapesInText(text) {
  const f = fold(text);
  let found = [];
  GRAPES.forEach((g) => {
    if (hasPhrase(f, g[0])) found.push(g[0]);
  });
  /* Shiraz and Syrah are the same grape; keep the spelling the text used. */
  if (found.indexOf("Syrah") !== -1 && found.indexOf("Shiraz") !== -1)
    found = found.filter((g) => g !== "Syrah");
  return found;
}

export function delay(ms) {
  return new Promise((res) => setTimeout(res, ms));
}

/** Plain fetch with a timeout, returning text. Node 18+ has global
 * fetch. The body is streamed with a byte cap (default 5 MB) so a
 * hostile or broken upstream cannot OOM the function, and redirects
 * are followed manually (max 3) with an optional per-hop validator. */
export async function fetchText(url, timeoutMs = 20000, opts = {}) {
  const maxBytes = opts.maxBytes || 5 * 1024 * 1024;
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    let current = url;
    let r = null;
    for (let hop = 0; hop <= 3; hop++) {
      const headers = { "User-Agent": "Mozilla/5.0 (compatible; WineCellar/1.0)", Accept: "text/html,text/plain,*/*" };
      if (current.startsWith("https://r.jina.ai/") && process.env.JINA_API_KEY)
        headers.Authorization = "Bearer " + process.env.JINA_API_KEY;
      r = await fetch(current, { signal: ctl.signal, redirect: "manual", headers });
      if (r.status >= 300 && r.status < 400) {
        const loc = r.headers.get("location");
        if (!loc || hop === 3) throw new Error("Too many redirects");
        const next = new URL(loc, current).href;
        if (opts.validateUrl && !opts.validateUrl(next))
          throw new Error("Redirect refused");
        current = next;
        continue;
      }
      break;
    }
    if (!r.ok) {
      const err = new Error("HTTP " + r.status);
      err.status = r.status;
      const ra = r.headers.get("retry-after");
      if (ra && /^\d+$/.test(ra)) err.retryAfterMs = Math.min(5000, parseInt(ra, 10) * 1000);
      else if (r.status === 429) {
        try { const t = await r.text(); const m = t.match(/retryAfter"?\s*[:=]\s*"?([0-9.]+)/i);
          if (m) err.retryAfterMs = Math.min(5000, Math.ceil(parseFloat(m[1]) * 1000)); } catch {}
      }
      throw err;
    }
    if (!r.body) return await r.text();
    const chunks = [];
    let total = 0;
    const reader = r.body.getReader();
    const decoder = new TextDecoder();
    let text = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.length;
      if (total > maxBytes) {
        await reader.cancel().catch(() => {});
        throw new Error("Response too large");
      }
      text += decoder.decode(value, { stream: true });
    }
    return text + decoder.decode();
  } finally {
    clearTimeout(timer);
  }
}

function decodeDdgUrl(href) {
  try {
    const u = new URL(href, "https://duckduckgo.com");
    const target = u.searchParams.get("uddg");
    if (target) return safeUrl(target);
    return safeUrl(u.href);
  } catch {
    return null;
  }
}

export function parseDdgMarkdown(md) {
  const results = [];
  ("\n" + String(md || ""))
    .split(/\n## \[/)
    .slice(1)
    .forEach((section) => {
      const head = section.match(/^([^\]]+)\]\(([^)]+)\)/);
      if (!head) return;
      const url = decodeDdgUrl(head[2]);
      if (!url || /duckduckgo\.com/.test(url)) return;
      const links = section.match(/\[([^\]]{20,})\]\(([^)]+)\)/g) || [];
      let snippet = "";
      links.forEach((link) => {
        const m = link.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
        if (!m || m[1].indexOf("![") === 0) return;
        if (decodeDdgUrl(m[2]) === url && m[1].length > snippet.length) snippet = m[1];
      });
      results.push({ title: cleanText(head[1]), url, snippet: cleanText(snippet) });
    });
  return results;
}

export function parseBraveHtml(htmlText) {
  const results = [];
  try {
    const doc = parseHtml(htmlText);
    doc.querySelectorAll(".snippet[data-pos]").forEach((el) => {
      const titleEl = el.querySelector(".search-snippet-title");
      const citeEl = el.querySelector(".snippet-url");
      const snipEl = el.querySelector(".generic-snippet .content, .product-review, .snippet-description");
      if (!titleEl || !citeEl) return;
      const cite = cleanText(citeEl.text || "")
        .replace(/^https?:\/\/\s*/, "")
        .split("›")
        .map((p) => p.trim())
        .filter(Boolean)
        .join("/");
      const url = safeUrl("https://" + encodeURI(cite));
      if (!url) return;
      results.push({
        title: cleanText(titleEl.getAttribute("title") || titleEl.text || ""),
        url,
        snippet: snipEl ? cleanText(snipEl.text || "") : "",
      });
    });
  } catch {}
  return results;
}

/** Web search: DuckDuckGo via Jina Reader first, Brave via a CORS proxy
 *  as fallback. Both return plain text/HTML that is parsed, never executed. */
function trimResults(results) {
  return (results || []).slice(0, 12).map((r) => ({
    title: String(r.title || "").slice(0, 200),
    url: r.url,
    snippet: String(r.snippet || "").slice(0, 600),
  }));
}

/* At most 3 upstream searches at once per instance: scores (6
   sources x 2 queries) + drinkers + lookup firing together was
   rate-limiting the app against itself (429 on both engines). */
let searchInFlight = 0;
const searchQueue = [];
function acquireSearch() {
  if (searchInFlight < 3) { searchInFlight++; return Promise.resolve(); }
  return new Promise((res) => searchQueue.push(res));
}
function releaseSearch() {
  const next = searchQueue.shift();
  if (next) next(); else searchInFlight--;
}
export async function searchWeb(query) {
  await acquireSearch();
  try { return await searchWebInner(query); }
  finally { releaseSearch(); }
}
async function searchWebInner(query) {
  const ddg =
    "https://r.jina.ai/https://html.duckduckgo.com/html/?q=" + encodeURIComponent(query);
  const brave =
    "https://proxy.cors.dev/https://search.brave.com/search?q=" +
    encodeURIComponent(query) +
    "&source=web&country=gb&search_lang=en";

  /* 9s per attempt (healthy searches answer in 1-4s); a 429 or other
     4xx is never retried on the same engine — the other engine is
     tried instead. Only network/5xx failures get one short retry.
     This bounds one searchWeb at ~20s instead of the old 106s worst
     case that exceeded the 60s function limit. */
  async function attempt(url, parse, retried) {
    try {
      return parse(await fetchText(url, 9000));
    } catch (e) {
      const status = e && e.status;
      if (!retried && (!status || status >= 500)) {
        await delay(600);
        return attempt(url, parse, true);
      }
      throw e;
    }
  }
  const viaDdg = () => attempt(ddg, parseDdgMarkdown, false);
  const viaBrave = () => attempt(brave, parseBraveHtml, false);
  try {
    const results = await viaDdg();
    if (results.length >= 3) return trimResults(results);
    try {
      const b = await viaBrave();
      return trimResults(b.length ? b : results);
    } catch {
      return trimResults(results);
    }
  } catch {
    return trimResults(await viaBrave());
  }
}

export function num(v) {
  const n = parseFloat(v);
  return isFinite(n) && n > 0 ? n : 0;
}

export function todayISO() {
  const d = new Date();
  return (
    d.getFullYear() +
    "-" +
    String(d.getMonth() + 1).padStart(2, "0") +
    "-" +
    String(d.getDate()).padStart(2, "0")
  );
}

/* Every credible £ price for this exact wine in the results, cheapest
   first, with wild outliers trimmed against the median. */
export function extractPriceOffers(results, identity) {
  const found = [];
  (results || []).forEach((r) => {
    if (relevance(r, identity) < 0) return;
    if (identity.vintage) {
      const years = resultYears(r);
      if (years.length && years.indexOf(String(identity.vintage)) === -1) return;
    }
    const text = r.title + ". " + r.snippet;
    const re = /£\s?(\d{1,4}(?:\.\d{2})?)/g;
    let m;
    while ((m = re.exec(text)) !== null) {
      const price = parseFloat(m[1]);
      if (!(price >= 4 && price <= 1500)) continue;
      const around = text.slice(Math.max(0, m.index - 60), m.index + 70).toLowerCase();
      if (/case of|per case|\/case|for (a )?case|delivery|postage|was\s*£|rrp|save\s*£|37\.5\s?cl|half bottle|magnum|150\s?cl|1\.5\s?l/.test(around)) continue;
      if (/mix (six|6)|buy (6|six|12)/.test(around)) continue;
      if (/clubcard|nectar price|member price|loyalty|when you buy|buy \d+ get|multibuy|multi-buy/.test(around)) continue;
      found.push({ price, source: sourceName(r.url), sourceUrl: r.url });
    }
  });
  if (!found.length) return null;
  found.sort((a, b) => a.price - b.price);
  function median(list) {
    const mid = Math.floor(list.length / 2);
    return list.length % 2 ? list[mid].price : (list[mid - 1].price + list[mid].price) / 2;
  }
  let med = median(found);
  const kept = found.filter((f) => f.price >= med * 0.4 && f.price <= med * 2.5);
  if (kept.length) med = median(kept);
  else return { offers: found, median: med, count: found.length };
  return { offers: kept, median: med, count: kept.length };
}

export function extractPrices(results, identity) {
  const data = extractPriceOffers(results, identity);
  if (!data) return null;
  const nearest = data.offers
    .slice()
    .sort((a, b) => Math.abs(a.price - data.median) - Math.abs(b.price - data.median))[0];
  return {
    price: Math.round(data.median * 100) / 100,
    source: nearest.source,
    sourceUrl: nearest.sourceUrl,
    count: data.count,
  };
}

/* The cheapest credible offer from a shop you can buy from, linking
   straight to that shop's page for the wine. */
export function bestPriceFromResults(results, identity) {
  const data = extractPriceOffers(results, identity);
  if (!data) return null;
  const credible = data.offers.filter((o) => o.price >= data.median * 0.55);
  const pool = credible.length ? credible : data.offers;
  const aggregator = /wine-searcher\.com|vivino\.com|cellartracker\.com|google\.|bing\.com|duckduckgo/;
  const direct = pool.filter((o) => !aggregator.test(hostOf(o.sourceUrl)))[0];
  const chosen = direct || pool[0];
  return {
    price: chosen.price,
    source: chosen.source,
    sourceUrl: chosen.sourceUrl,
    count: data.count,
    direct: !!direct,
  };
}

/**
 * Price check for one wine, mirroring the dashboard's checkWinePrice().
 * Returns { ok, price?, dropped?, belowTarget?, count?, offline? } and
 * mutates the passed wine's price fields + priceHistory the same way.
 */
export async function checkWinePrice(w) {
  const identity = {
    name: w.name,
    producer: w.producer,
    vintage: w.vintage,
    grapes: w.grapes,
    region: w.region,
    country: w.country,
  };
  const query =
    [w.producer, w.name, w.vintage].filter(Boolean).join(" ") + " wine buy price UK";
  try {
    const results = await searchWeb(query);
    const hit = extractPrices(results, identity);
    w.priceCheckedAt = todayISO();
    if (!hit) return { ok: false };
    const prev = num(w.marketPrice);
    w.marketPrice = String(hit.price);
    w.marketPriceAt = todayISO();
    w.marketPriceSource = hit.source;
    w.marketPriceUrl = hit.sourceUrl;
    w.priceHistory = w.priceHistory || [];
    const last = w.priceHistory[w.priceHistory.length - 1];
    if (!last || last.price !== hit.price || last.date !== todayISO()) {
      w.priceHistory.push({ date: todayISO(), price: hit.price, source: hit.source, sourceUrl: hit.sourceUrl });
      w.priceHistory = w.priceHistory.slice(-24);
    }
    return {
      ok: true,
      price: hit.price,
      prev,
      count: hit.count,
      dropped: prev && hit.price < prev ? prev - hit.price : 0,
      belowTarget: num(w.targetPrice) && hit.price <= num(w.targetPrice),
    };
  } catch {
    w.priceCheckedAt = todayISO();
    return { ok: false, offline: true };
  }
}

/* ------------------------------------------------------------------ */
/* Scores from trusted sources                                         */
/*                                                                     */
/* One entry per source, always in the same order, so the wine page    */
/* can show them side by side. A source with no published score for    */
/* the wine gets score: null — "No score published" — never a guess    */
/* and never another wine's score. Only sources with a public search   */
/* presence and a stable score format are queried. Deliberately NOT    */
/* included: Vivino and other login-walled / heavily guarded sources,  */
/* which have no reliable public route.                                */
/*                                                                     */
/* How a score is accepted: the search result (or the fetched page)    */
/* must name the producer and the wine, must match the vintage when    */
/* one is given, and the number must sit next to "points" (or the      */
/* source's own score wording). A bare number on its own is never      */
/* taken — prices, bottle counts and case sizes all look like one.     */
/* ------------------------------------------------------------------ */

export const SCORE_SOURCES = [
  { key: "cellartracker", name: "CellarTracker", host: "cellartracker.com", scale: "/100", kind: "community" },
  { key: "decanter", name: "Decanter", host: "decanter.com", scale: "/100", kind: "critic" },
  { key: "winespectator", name: "Wine Spectator", host: "winespectator.com", scale: "/100", kind: "critic" },
  { key: "wineenthusiast", name: "Wine Enthusiast", host: "wineenthusiast.com", scale: "/100", kind: "critic" },
  { key: "jamessuckling", name: "James Suckling", host: "jamessuckling.com", scale: "/100", kind: "critic" },
  { key: "winesearcher", name: "Wine-Searcher", host: "wine-searcher.com", scale: "/100", kind: "aggregate" },
];

/* A score is only credible on its own scale: critic scores run 70–100,
   a community average can dip lower but not below 60. Anything outside
   is a price, a count, or another wine — never a score. */
function validScore(n, kind) {
  if (!isFinite(n)) return false;
  return kind === "community" ? n >= 60 && n <= 100 : n >= 70 && n <= 100;
}

/* Does this text name the exact wine? Producer tokens and at least half
   the name tokens must appear, and a different grape in the text is a
   different wine. */
function namesWine(text, identity) {
  const hay = fold(text);
  const producerTokens = tokens(identity.producer);
  if (producerTokens.length && !producerTokens.some((t) => hasPhrase(hay, t))) return false;
  const nameTokens = tokens(identity.name);
  if (!nameTokens.length) return false;
  const hits = nameTokens.filter((t) => hasPhrase(hay, t)).length;
  if (hits < Math.ceil(nameTokens.length / 2)) return false;
  const knownGrapes = grapesInText((identity.grapes || "") + " " + identity.name);
  if (knownGrapes.length) {
    const textGrapes = grapesInText(text);
    const foreign = textGrapes.filter((g) => knownGrapes.indexOf(g) === -1);
    if (foreign.length && !textGrapes.some((g) => knownGrapes.indexOf(g) !== -1)) return false;
  }
  return true;
}

/* Pull a score out of a chunk of text for one source. Returns
   { score, text } or null. The score must sit next to the source's own
   score wording, and the chunk must name the wine. */
export function extractScoreFromText(text, identity, sourceKey) {
  const clean = cleanText(text || "");
  if (!clean || !namesWine(clean.slice(0, 6000), identity)) return null;
  const vintage = identity.vintage ? String(identity.vintage) : "";
  const years = clean.match(/\b(19|20)\d{2}\b/g) || [];
  if (vintage && years.length && years.indexOf(vintage) === -1) return null;

  /* The score must sit near a mention of the wine: on a list page the
     number on its own could belong to the neighbouring wine. The
     score's own sentence must name the wine; failing that, the text
     just before it may — but only when the score's sentence names no
     other grape and no other vintage, so "Château Margaux 2015, 98
     points" never becomes our wine's score. */
  const nearWine = (idx) => {
    const before = clean.slice(0, idx);
    const after = clean.slice(idx);
    const start = Math.max(before.search(/[^.!?\n]*$/), 0);
    const endRel = after.search(/[.!?\n]/);
    const sentence = clean.slice(start, endRel === -1 ? clean.length : idx + endRel);
    if (namesWine(sentence, identity)) return true;
    const knownGrapes = grapesInText((identity.grapes || "") + " " + identity.name);
    const sentenceGrapes = grapesInText(sentence);
    const foreignGrape = sentenceGrapes.some((g) => knownGrapes.indexOf(g) === -1)
      && !sentenceGrapes.some((g) => knownGrapes.indexOf(g) !== -1);
    if (foreignGrape) return false;
    if (identity.vintage) {
      const years = sentence.match(/\b(19|20)\d{2}\b/g) || [];
      if (years.length && years.indexOf(String(identity.vintage)) === -1) return false;
    }
    return namesWine(clean.slice(Math.max(0, idx - 400), idx), identity);
  };

  if (sourceKey === "cellartracker") {
    /* "average of 91.2 points in 214 community reviews" is the
       community score, printed on the wine's own page and in snippets. */
    let m = clean.match(/average of\s+(\d{2,3}(?:\.\d)?)\s+points in\s+(\d+)\s+community/i);
    if (m) {
      const n = parseFloat(m[1]);
      if (validScore(n, "community") && nearWine(m.index))
        return { score: String(m[1]), text: m[2] + " community reviews" };
    }
    m = clean.match(/community average[:\s]+(\d{2,3}(?:\.\d)?)/i);
    if (m) {
      const n = parseFloat(m[1]);
      if (validScore(n, "community") && nearWine(m.index))
        return { score: String(m[1]), text: "Community average" };
    }
  }
  if (sourceKey === "winesearcher") {
    /* Wine-Searcher aggregates the critics: "Critic Score 92/100". */
    const m = clean.match(/critic score[:\s]+(\d{2,3}(?:\.\d)?)\s*(?:\/\s*100)?/i)
      || clean.match(/(\d{2,3}(?:\.\d)?)\s*\/\s*100\s*(?:critic score|points)?/i);
    if (m) {
      const n = parseFloat(m[1]);
      if (validScore(n, "critic") && nearWine(m.index))
        return { score: String(n), text: "Critic score" };
    }
  }
  /* Critic sources: the number must sit next to "points" / "pts", and
     within a short window of the wine's name or the critic's name, so a
     score for a neighbouring wine on the same page is not taken. */
  const pointRe = /(\d{2,3}(?:\.\d)?)\s*(?:points|pts)\b/gi;
  let pm;
  while ((pm = pointRe.exec(clean)) !== null) {
    const n = parseFloat(pm[1]);
    if (!validScore(n, "critic")) continue;
    if (nearWine(pm.index)) return { score: String(pm[1]), text: null };
  }
  const ratingRe = /(?:rating|score)[:\s]+(\d{2,3}(?:\.\d)?)\b/gi;
  while ((pm = ratingRe.exec(clean)) !== null) {
    const n = parseFloat(pm[1]);
    if (!validScore(n, "critic")) continue;
    if (nearWine(pm.index)) return { score: String(pm[1]), text: null };
  }
  return null;
}

/* One source, one score. Search scoped to the source's own site, then
   take the score from the snippet when it is there; otherwise fetch the
   source's wine page (via the Jina Reader) and read the score off it.
   Two queries per source: the site-scoped one first, then — only if
   it produced no score — the quoted wine name plus the source's name.
   The second query matters: for CellarTracker the community average
   ("Average of 97.3 points in 31 community wine reviews") is printed
   in the quoted query's snippets but not in the site query's. */
async function lookupSourceScore(source, identity) {
  const base = { source: source.name, score: null, scale: source.scale, sourceUrl: null, text: null, checkedAt: todayISO() };
  const q = [identity.producer, identity.name, identity.vintage].filter(Boolean).join(" ");
  const secondWineRe = /pavillon rouge|second wine|third wine|3rd wine|petit mouton|carruades|alter ego|les forts de latour|du chateau margaux/i;
  const secondWineIdentity = secondWineRe.test(identity.name);
  function rank(results) {
    return (results || [])
      .filter((r) => hostOf(r.url) === source.host)
      .map((r) => {
        let rel = relevance(r, identity);
        /* A second / third wine from the same estate is a different
           wine: keep it only as a last resort, below the wine itself. */
        if (rel >= 0 && !secondWineIdentity && secondWineRe.test(r.title + " " + r.snippet)) rel -= 5;
        return { r, rel };
      })
      .filter((x) => x.rel >= 0)
      .sort((a, b) => b.rel - a.rel);
  }
  function snippetScore(ranked) {
    for (const { r } of ranked.slice(0, 3)) {
      const hit = extractScoreFromText(r.title + ". " + r.snippet, identity, source.key);
      if (hit) return { ...base, score: hit.score, sourceUrl: r.url, text: hit.text };
    }
    return null;
  }
  let ranked = [];
  try {
    ranked = rank(await searchWeb("site:" + source.host + " " + q + " wine"));
  } catch {}
  let hit = snippetScore(ranked);
  if (hit) return hit;
  /* Second try: the quoted wine name plus the source name — run whenever
     the site query produced no score, not just when it found nothing.
     The quoted query's snippets often print the score where the site
     query's do not (CellarTracker's community average is the clearest
     case). Still host-filtered, so only the source's own pages qualify. */
  let quoted = [];
  try {
    quoted = rank(await searchWeb('"' + q + '" ' + source.name + " points"));
  } catch {}
  hit = snippetScore(quoted);
  if (hit) return hit;
  ranked = quoted.length ? quoted : ranked;
  if (!ranked.length) return base;
  /* Otherwise read the source's own page. Only the best-matching result
     is fetched, and the page must still name the exact wine and vintage. */
  const top = ranked[0].r;
  try {
    const page = await fetchText("https://r.jina.ai/" + top.url, 8000);
    const pageHit = extractScoreFromText(page, identity, source.key);
    if (pageHit) return { ...base, score: pageHit.score, sourceUrl: top.url, text: pageHit.text };
  } catch {}
  /* A matching page exists but publishes no score: keep its link so the
     wine page can say "No score published" with somewhere to check —
     but only when the page's own title names the exact wine, and only
     when the URL is a real wine page, not a section index or a search
     page (decanter.com/wine, a /find/ URL). */
  if (namesWine(top.title, identity) && looksLikeWinePage(top.url)) return { ...base, sourceUrl: top.url };
  return base;
}

/* Is this URL a single wine's page, rather than a section index, a
   search page or a listing? */
function looksLikeWinePage(url) {
  let path = "";
  try {
    const u = new URL(url);
    path = u.pathname.toLowerCase();
    if (u.search && /[?&](q|s|query|search)=/.test(u.search)) return false;
  } catch {
    return false;
  }
  if (/^\/(find|search|wines?|tastings?|reviews?|articles?|wine)\/?$/.test(path)) return false;
  if (/\/find\//.test(path)) return false;
  /* News, features and blog pages may mention the wine but are not its
     score page (e.g. decanter.com/home/wine news). */
  if (/\/(home|news|features?|blog|journal|stories|videos?|wine-news|wine%20news)\//.test(path + "/")) return false;
  return path.length > 1;
}

/**
 * Score lookup for one wine across all trusted sources.
 * Returns an array with one entry per source, in SCORE_SOURCES order:
 * { source, score (string|null), scale, sourceUrl (string|null),
 *   text (string|null), checkedAt }.
 * Sources are queried in parallel with a small stagger so the search
 * routes are not hit with six requests in the same instant.
 */
export async function lookupWineScores(identity) {
  const id = {
    name: identity.name || "",
    producer: identity.producer || "",
    vintage: identity.vintage || "",
    grapes: identity.grapes || "",
    region: identity.region || "",
    country: identity.country || "",
  };
  if (!id.name) return SCORE_SOURCES.map((s) => ({
    source: s.name, score: null, scale: s.scale, sourceUrl: null, text: null, checkedAt: todayISO(),
  }));
  const jobs = SCORE_SOURCES.map((source, i) =>
    delay(i * 300).then(() =>
      Promise.race([
        lookupSourceScore(source, id),
        delay(22000).then(() => ({
          source: source.name, score: null, scale: source.scale,
          sourceUrl: null, text: null, checkedAt: todayISO(),
        })),
      ])
    )
  );
  const settled = await Promise.allSettled(jobs);
  return SCORE_SOURCES.map((s, i) => {
    const v = settled[i];
    if (v && v.status === "fulfilled" && v.value) return v.value;
    return { source: s.name, score: null, scale: s.scale, sourceUrl: null, text: null, checkedAt: todayISO() };
  });
}

/* ------------------------------------------------------------------ */
/* What drinkers say (community & customer reviews)                   */
/*                                                                     */
/* Shown on a wine's page only when every trusted critic score came   */
/* back "No score published": a blank scores section is a poor answer */
/* when drinkers have reviewed the bottle. Sources are retailer       */
/* customer reviews (UK shops that publish them), CellarTracker       */
/* community tasting notes, and — best-effort only — Vivino ratings   */
/* picked up from search snippets. Vivino is never fetched directly   */
/* (no API, guarded pages) and is never forced: if the snippet does   */
/* not print the rating, there is no Vivino entry.                    */
/*                                                                     */
/* Acceptance is the same discipline as scores: the result (or page)  */
/* must name the exact wine (producer + name, vintage matched when    */
/* given), a star rating must sit next to "out of 5", "/5" or         */
/* "stars" wording, and a review snippet must read like a review      */
/* (rating words or sensory language) — never a product description   */
/* dressed up as a review, never another wine's review, never an      */
/* invented rating or quote.                                           */
/* ------------------------------------------------------------------ */

export const DRINKER_SOURCES = [
  { key: "majestic", name: "Majestic", host: "majestic.co.uk", kind: "retailer" },
  { key: "waitrose", name: "Waitrose Cellar", host: "waitrosecellar.com", kind: "retailer" },
  { key: "winesociety", name: "The Wine Society", host: "thewinesociety.com", kind: "retailer" },
  { key: "laithwaites", name: "Laithwaites", host: "laithwaites.co.uk", kind: "retailer" },
  { key: "cellartracker", name: "CellarTracker community", host: "cellartracker.com", kind: "community" },
  { key: "vivino", name: "Vivino community", host: "vivino.com", kind: "community", bestEffort: true },
];

/* Other UK retailers whose customer reviews may surface in the
   general queries; one entry per host at most. */
const RETAILER_HOSTS = {
  "majestic.co.uk": "Majestic",
  "waitrosecellar.com": "Waitrose Cellar",
  "thewinesociety.com": "The Wine Society",
  "laithwaites.co.uk": "Laithwaites",
  "virginwines.co.uk": "Virgin Wines",
  "nakedwines.com": "Naked Wines",
  "tesco.com": "Tesco",
  "sainsburys.co.uk": "Sainsbury's",
  "winedirect.co.uk": "Wine Direct",
};

const SENSORY_RE = /\b(aromas?|nose|palate|tannins?|finish|fruit|cherry|plum|blackberry|raspberry|citrus|oak|spice|floral|violet|cedar|tobacco|vanilla|minerals?|acidity|balanced|elegant|ripe|fresh|silky|velvety|notes of)\b/i;
const REVIEW_WORD_RE = /\b(review|reviews|customer|rated|rating|drank|tasting|tasted)\b/i;
const JUNK_NOTE_RE = /sign in|create a free account|add to (cart|basket)|in stock|delivery|cookie|subscribe|newsletter/i;

/* A star rating out of 5, only when it sits next to rating wording —
   "4.5 out of 5 stars", "Rated 4 out of 5", "4.5/5 (12 reviews)".
   A bare number on its own is never taken (bottle counts, case sizes). */
function extractStarRating(text) {
  const clean = cleanText(text || "");
  if (!clean) return null;
  const pats = [
    /(\d(?:\.\d)?)\s*(?:out of|\/)\s*5\s*(?:stars?)?/i,
    /rated\s+(\d(?:\.\d)?)\s*(?:\/\s*5|out of 5)?/i,
    /(\d(?:\.\d)?)\s*stars?\b/i,
  ];
  for (const re of pats) {
    const m = clean.match(re);
    if (!m) continue;
    const n = parseFloat(m[1]);
    if (!(n >= 1 && n <= 5)) continue;
    const around = clean.slice(Math.max(0, m.index - 50), m.index + 80).toLowerCase();
    if (/star|rated|rating|review|customer/.test(around)) return String(m[1]);
  }
  return null;
}

/* Trim a snippet into a short review quote: it must read like a
   review, be long enough to say something, and not be shop
   furniture. Retailer snippets must carry review wording ("review",
   "customer", "rated") — sensory language alone is usually the
   shop's own product description, not a drinker's words.
   CellarTracker snippets are tasting notes by construction, so they
   must carry sensory language — review wording alone is usually the
   site's own page blurb ("Community wine reviews and ratings on…"),
   not a note. */
function extractReviewText(snippet, title, mode) {
  let note = cleanText(snippet || "");
  if (!note || note.length < 60) return null;
  if (JUNK_NOTE_RE.test(note)) return null;
  if (mode === "review" && !REVIEW_WORD_RE.test(note)) return null;
  if (mode === "sensory" && !SENSORY_RE.test(note)) return null;
  const titleFold = fold(title || "");
  if (titleFold && fold(note).indexOf(titleFold) === 0)
    note = note.slice((title || "").length).replace(/^[\s\-–—:]+/, "");
  note = cleanText(note);
  if (note.length < 60) return null;
  if (mode === "sensory" && !SENSORY_RE.test(note)) return null;
  if (note.length > 220) note = note.slice(0, 217).replace(/\s+\S*$/, "") + "…";
  return note;
}

/* A source link must point at the wine, not at a bare listing page.
   Brave's search results rebuild URLs from cite text, which drops
   query strings — a CellarTracker hit then arrives as the bare
   /wine.asp with no wine id, which links nowhere useful. Drop such
   links rather than mislinking; the review itself is still shown. */
function cleanDrinkersUrl(url, host) {
  const u = safeUrl(url);
  if (!u) return null;
  try {
    const parsed = new URL(u);
    if (parsed.pathname === "/" || parsed.pathname === "") return null;
    if (host === "cellartracker.com" && !parsed.search && parsed.pathname === "/wine.asp") return null;
  } catch {
    return null;
  }
  return u;
}

/* Vivino, best-effort only: the rating must be printed in the search
   snippet itself, next to a ratings count — exactly the pattern the
   dashboard's own findings extractor uses. No page is ever fetched. */
function extractVivinoRating(text) {
  const m = cleanText(text || "").match(
    /(\d(?:\.\d)?)\s*(?:\/|out of)\s*5\b[^.]{0,60}?(\d[\d,]*)\s*(?:ratings|reviews)/i
  );
  if (!m || !/vivino/i.test(text || "")) return null;
  const n = parseFloat(m[1]);
  if (!(n >= 1 && n <= 5)) return null;
  return { rating: String(m[1]), text: m[2] + " ratings" };
}

/* One search result, turned into a drinker entry or null. */
function drinkerEntryFromResult(r, identity) {
  if (relevance(r, identity) < 0) return null;
  if (identity.vintage) {
    const years = resultYears(r);
    if (years.length && years.indexOf(String(identity.vintage)) === -1) return null;
    /* A title that names the wine as NV is a different (non-vintage)
       bottling, not this vintage. */
    if (/\bNV\b/.test(r.title || "")) return null;
  }
  const host = hostOf(r.url);
  const text = r.title + ". " + r.snippet;
  if (host === "vivino.com") {
    const v = extractVivinoRating(text);
    if (!v) return null;
    return { source: "Vivino community", rating: v.rating, scale: "/5", text: v.text, sourceUrl: cleanDrinkersUrl(r.url, host), checkedAt: todayISO() };
  }
  const retailerName = RETAILER_HOSTS[host];
  if (retailerName) {
    const rating = extractStarRating(text);
    const note = extractReviewText(r.snippet, r.title, "review");
    if (!rating && !note) return null;
    return { source: retailerName, rating, scale: rating ? "/5" : null, text: note, sourceUrl: cleanDrinkersUrl(r.url, host), checkedAt: todayISO() };
  }
  if (host === "cellartracker.com") {
    /* Community tasting notes only — the community average belongs to
       the scores section, not here. */
    if (/average of\s+\d/i.test(r.snippet) && !SENSORY_RE.test(r.snippet)) return null;
    const note = extractReviewText(r.snippet, r.title, "sensory");
    if (!note) return null;
    return { source: "CellarTracker community", rating: null, scale: null, text: note, sourceUrl: cleanDrinkersUrl(r.url, host), checkedAt: todayISO() };
  }
  return null;
}

/* Read the star rating off a retailer's own wine page, for the cases
   where the search snippet printed none. Rating only: a review quote
   is taken from search snippets, never guessed from a product
   description on the page. The page must still name the exact wine
   and vintage. */
async function drinkerEntryFromPage(r, identity) {
  const host = hostOf(r.url);
  const retailerName = RETAILER_HOSTS[host];
  if (!retailerName) return null;
  let page;
  try {
    page = await fetchText("https://r.jina.ai/" + r.url, 8000);
  } catch {
    return null;
  }
  const clean = cleanText(page || "");
  if (!clean || !namesWine(clean.slice(0, 6000), identity)) return null;
  if (identity.vintage) {
    const years = clean.match(/\b(19|20)\d{2}\b/g) || [];
    if (years.length && years.indexOf(String(identity.vintage)) === -1) return null;
  }
  const rating = extractStarRating(clean.slice(0, 20000));
  if (!rating) return null;
  return { source: retailerName, rating, scale: "/5", text: null, sourceUrl: cleanDrinkersUrl(r.url, host), checkedAt: todayISO() };
}

/**
 * Drinker-review lookup for one wine.
 * Returns an array of { source, rating (string|null), scale, text,
 * sourceUrl, checkedAt } — at most one entry per source, at most six
 * entries, in DRINKER_SOURCES order with other retailers after.
 * An empty array means nothing was found, never a guess.
 */
export async function lookupDrinkerReviews(identity) {
  const id = {
    name: identity.name || "",
    producer: identity.producer || "",
    vintage: identity.vintage || "",
    grapes: identity.grapes || "",
    region: identity.region || "",
    country: identity.country || "",
  };
  if (!id.name) return [];
  const q = [id.producer, id.name, id.vintage].filter(Boolean).join(" ");
  const queries = [
    '"' + q + '" wine customer reviews',
    'site:cellartracker.com "' + q + '" tasting notes',
    'site:vivino.com "' + q + '"',
  ];
  const jobs = queries.map((query, i) =>
    delay(i * 300).then(() =>
      Promise.race([searchWeb(query).catch(() => []), delay(16000).then(() => [])]))
  );
  const settled = await Promise.allSettled(jobs);
  const results = [];
  settled.forEach((v) => {
    if (v && v.status === "fulfilled" && Array.isArray(v.value)) results.push(...v.value);
  });

  const bySource = new Map();
  function keep(entry) {
    if (!entry) return;
    const prev = bySource.get(entry.source);
    /* Prefer an entry with a rating; otherwise keep the longer note. */
    if (!prev) { bySource.set(entry.source, entry); return; }
    if (!prev.rating && entry.rating) { bySource.set(entry.source, entry); return; }
    if (!!prev.rating === !!entry.rating && (entry.text || "").length > (prev.text || "").length)
      bySource.set(entry.source, entry);
  }
  results.forEach((r) => keep(drinkerEntryFromResult(r, id)));

  /* Snippets rarely print a retailer's stars: read the best-matching
     retailer pages (at most two) when their snippet gave us nothing. */
  const retailerCandidates = results
    .filter((r) => RETAILER_HOSTS[hostOf(r.url)] && relevance(r, id) >= 0 && !bySource.has(RETAILER_HOSTS[hostOf(r.url)]))
    .sort((a, b) => relevance(b, id) - relevance(a, id))
    .slice(0, 2);
  const pageEntries = await Promise.all(
    retailerCandidates.map((r) => drinkerEntryFromPage(r, id).catch(() => null))
  );
  pageEntries.forEach(keep);

  const ordered = [];
  DRINKER_SOURCES.forEach((s) => {
    const e = bySource.get(s.name);
    if (e) { ordered.push(e); bySource.delete(s.name); }
  });
  bySource.forEach((e) => ordered.push(e));
  return ordered.slice(0, 6);
}
