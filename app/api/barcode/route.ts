import { NextResponse } from "next/server";
import { searchWeb } from "../../../lib/search-server";
import { cacheKey, getCached, setCached, TTL } from "../../../lib/search-cache";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

/** POST { code } -> the wine that barcode belongs to, or an honest miss.
 *
 * Resolves a bottle barcode (EAN-8 / UPC-A / EAN-13) to a wine identity
 * the add form can be prefilled with: { name, producer, vintage,
 * region, country, grapes, style, source, sourceUrl }.
 *
 * Sources, in order:
 *  1. Open Food Facts (free, no key) — product name, brands, quantity,
 *     categories and origins. Only accepted when the product is
 *     actually a wine (categories say so); anything else comes back as
 *     reason "not-wine" with the product's real name, so the app can
 *     say so instead of guessing.
 *  2. Web search (the server's own searchWeb) for the barcode number
 *     as a fallback — only a result that clearly names a wine is
 *     accepted, and the name comes from the result title, cleaned up.
 * UPCitemdb's trial endpoint was tried and is rate-limited to the
 * point of uselessness, so it is deliberately not used.
 *
 * Auth is the same password cookie as the rest of the app (enforced
 * by the middleware); this route only adds the lookup itself. */

const GRAPES = [
  "cabernet sauvignon", "cabernet franc", "sauvignon blanc", "pinot noir",
  "pinot grigio", "pinot gris", "pinot blanc", "chenin blanc", "malbec",
  "merlot", "syrah", "shiraz", "tempranillo", "sangiovese", "nebbiolo",
  "riesling", "viognier", "grenache", "garnacha", "albariño", "albarino",
  "verdejo", "godello", "glera", "moscato", "zinfandel", "primitivo",
  "barbera", "cinsault", "carmenere", "tannat", "montepulciano",
  "nero d'avola", "cortese", "vermentino", "picpoul", "gewurztraminer",
  "gewürztraminer", "torrontes", "semillon", "marsanne", "roussanne",
  "petit verdot", "mourvedre", "mourvèdre", "carignan", "gamay",
  "lambrusco", "aglianico", "corvina", "rondinella", "trebbiano",
  "silvaner", "prosecco", "chardonnay",
];

function fold(s: string): string {
  return String(s || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();
}

function validBarcode(code: string): boolean {
  if (!/^\d{8}$|^\d{12}$|^\d{13}$/.test(code)) return false;
  const digits = code.split("").map(Number);
  const check = digits.pop() as number;
  let sum = 0;
  for (let i = digits.length - 1, pos = 1; i >= 0; i--, pos++) {
    sum += digits[i] * (pos % 2 === 1 ? 3 : 1);
  }
  return (10 - (sum % 10)) % 10 === check;
}

function titleCase(s: string): string {
  return s.replace(/\b\w/g, (c) => c.toUpperCase());
}

function cleanQuantity(s: string): string {
  return s
    .replace(/\b\d+(?:\.\d+)?\s?(?:ml|cl|l|litres?|fl\s?oz)\b/gi, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function findVintage(s: string): string {
  const m = String(s || "").match(/\b(19\d{2}|20[0-3]\d)\b/);
  return m ? m[1] : "";
}

function findGrapes(s: string): string {
  const f = " " + fold(s) + " ";
  const found: string[] = [];
  for (const g of GRAPES) {
    if (f.indexOf(" " + g + " ") !== -1 || f.indexOf(" " + g + ",") !== -1) {
      const t = titleCase(g);
      if (found.indexOf(t) === -1) found.push(t);
    }
  }
  return found.join(", ");
}

function styleFromCategories(cats: string): string {
  const f = fold(cats);
  if (/sparkling|champagne|prosecco|cava/.test(f)) return "Sparkling";
  if (/ros[eé]/.test(f)) return "Rosé";
  if (/red wine/.test(f)) return "Red";
  if (/white wine/.test(f)) return "White";
  if (/fortified|port wine|sherry/.test(f)) return "Fortified";
  if (/wine/.test(f)) return "";
  return "";
}

function countryFromCategories(cats: string, origins: string): string {
  const m = String(cats || "").match(/wines?\s+from\s+([A-Za-z][A-Za-z ]+?)(?:,|$)/i);
  if (m) return m[1].trim();
  const o = String(origins || "").split(",").map((x) => x.trim()).filter(Boolean);
  return o.length ? o[o.length - 1] : "";
}

function regionFromOrigins(origins: string, country: string): string {
  const o = String(origins || "").split(",").map((x) => x.trim()).filter(Boolean);
  if (o.length > 1) return o.slice(0, -1).join(", ");
  if (o.length === 1 && country && fold(o[0]) !== fold(country)) return o[0];
  return "";
}

type WineHit = {
  name: string;
  producer: string;
  vintage: string;
  region: string;
  country: string;
  grapes: string;
  style: string;
  source: string;
  sourceUrl: string;
};

async function fetchJson(url: string, timeoutMs: number): Promise<unknown> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(url, {
      signal: ctl.signal,
      headers: { "User-Agent": "WineCellar/1.0 (personal cellar app)", Accept: "application/json" },
    });
    if (!r.ok) { const e = new Error("HTTP " + r.status) as Error & { status?: number }; e.status = r.status; throw e; }
    return await r.json();
  } finally {
    clearTimeout(timer);
  }
}

async function lookupOpenFoodFacts(code: string): Promise<
  | { status: "wine"; hit: WineHit }
  | { status: "not-wine"; name: string }
  | { status: "missing" }
  | { status: "error" }
> {
  let data: {
    status?: number;
    product?: Record<string, unknown>;
  };
  try {
    data = (await fetchJson(
      "https://world.openfoodfacts.org/api/v2/product/" + code +
        ".json?fields=product_name,brands,categories,origins",
      8000
    )) as typeof data;
  } catch (e) {
    /* OFF 404 is a definitive not-found, not an error. */
    if ((e as { status?: number })?.status === 404) return { status: "missing" };
    return { status: "error" };
  }
  const p = (data && data.product) || {};
  const productName = typeof p.product_name === "string" ? p.product_name.trim() : "";
  const brands = typeof p.brands === "string" ? p.brands.trim() : "";
  const categories = typeof p.categories === "string" ? p.categories : "";
  const origins = typeof p.origins === "string" ? p.origins : "";
  if (!productName && !brands) return { status: "missing" };

  const catsFolded = fold(categories);
  const isWine =
    catsFolded.indexOf("wine") !== -1 || catsFolded.indexOf("vino") !== -1;
  if (!isWine) {
    return { status: "not-wine", name: productName || brands };
  }

  // Producer: the longest brand — for a supermarket range ("Tesco,
  // Tesco Finest, Mendoza") that is the range itself, not the store.
  const brandList = brands.split(",").map((b) => b.trim()).filter((b) => b.length > 1);
  let producer = "";
  for (const b of brandList) {
    if (b.length > producer.length && b.length <= 40) producer = b;
  }
  if (!producer && brandList.length) producer = brandList[0];

  const vintage = findVintage(productName);
  let name = cleanQuantity(productName);
  if (vintage) name = name.replace(new RegExp("\\b" + vintage + "\\b"), " ");
  if (producer) {
    const re = new RegExp(producer.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "i");
    name = name.replace(re, " ");
  }
  name = name.replace(/\s+/g, " ").replace(/^[-–—,.:\s]+|[-–—,.:\s]+$/g, "").trim();
  if (!name) name = cleanQuantity(productName);

  const country = countryFromCategories(categories, origins);
  const hit: WineHit = {
    name,
    producer,
    vintage,
    region: regionFromOrigins(origins, country),
    country,
    grapes: findGrapes(productName + " " + categories),
    style: styleFromCategories(categories),
    source: "Open Food Facts",
    sourceUrl: "https://world.openfoodfacts.org/product/" + code,
  };
  return { status: "wine", hit };
}

function cleanSearchTitle(title: string): string {
  return String(title || "")
    .replace(/\s*[-–—|]\s*(Buy|Shop|Order|Price|Review|Reviews|Tasting|Wine-Searcher|Vivino|Majestic|Tesco|Waitrose|Sainsbury's|Asda|Morrisons).*$/i, "")
    .replace(/\s*[-–—|]\s*[A-Za-z .&']+$/g, (m) => (m.length > 28 ? "" : m))
    .replace(/\b(buy|shop|order)\b.*$/i, "")
    .replace(/\s+/g, " ")
    .trim();
}

async function lookupWebSearch(code: string): Promise<WineHit | null> {
  let results: { title?: string; url?: string; snippet?: string }[];
  try {
    results = await searchWeb('"' + code + '" wine');
  } catch {
    return null;
  }
  for (const r of results || []) {
    const title = String(r.title || "");
    const snippet = String(r.snippet || "");
    const text = fold(title + " " + snippet);
    /* The result must actually mention this barcode — otherwise an
       invented code "resolves" to whatever wine page ranks first
       (measured false positive: a retailer homepage). */
    if ((title + " " + snippet).indexOf(code) === -1) continue;
    try {
      const u = new URL(String(r.url || ""));
      if (u.pathname.replace(/\//g, "").length < 3) continue; /* homepage */
    } catch { continue; }
    if (!/wine/.test(text) && !GRAPES.some((g) => text.indexOf(g) !== -1)) continue;
    const name = cleanSearchTitle(title).replace(/[\s·\-–—|,.:]+$/g, "").trim();
    if (name.length < 8 || name.length > 90) continue;
    if (/search|results|barcode|upc|ean/i.test(name)) continue;
    return {
      name,
      producer: "",
      vintage: findVintage(title),
      region: "",
      country: "",
      grapes: findGrapes(title),
      style: "",
      source: "Web search",
      sourceUrl: typeof r.url === "string" ? r.url : "",
    };
  }
  return null;
}

export async function POST(req: Request) {
  let body: { code?: unknown } = {};
  try {
    const parsed = await req.json();
    if (parsed && typeof parsed === "object") body = parsed;
  } catch {
    return NextResponse.json({ error: "Bad request" }, { status: 400 });
  }
  const code = String(body.code || "").replace(/\D/g, "");
  if (!validBarcode(code)) {
    return NextResponse.json(
      { ok: false, code, reason: "invalid", message: "That is not a valid EAN or UPC barcode number." },
      { status: 400 }
    );
  }

  const key = cacheKey("barcode", [code]);
  const cached = await getCached<Record<string, unknown>>(key);
  if (cached) return NextResponse.json({ ...cached, cached: true });

  const off = await lookupOpenFoodFacts(code);
  if (off.status === "wine") {
    const payload = { ok: true, code, ...off.hit };
    void setCached(key, payload, TTL.barcodeSeconds);
    return NextResponse.json(payload);
  }
  if (off.status === "not-wine") {
    const payload = {
      ok: false,
      code,
      reason: "not-wine",
      name: off.name,
      message: "That barcode is " + (off.name || "a product") + " — not a wine.",
    };
    void setCached(key, payload, TTL.barcodeSeconds);
    return NextResponse.json(payload);
  }

  const web = await lookupWebSearch(code);
  if (web) {
    const payload = { ok: true, code, ...web };
    void setCached(key, payload, TTL.barcodeWebSeconds);
    return NextResponse.json(payload);
  }
  const miss = {
    ok: false,
    code,
    reason: "not-found",
    message: "No wine found for barcode " + code + " — try scanning the label instead.",
  };
  // Only cache the miss when Open Food Facts actually answered;
  // a network failure there is not evidence the barcode is unknown.
  if (off.status !== "error") {
    void setCached(key, miss, TTL.barcodeMissSeconds);
  }
  return NextResponse.json(miss);
}
