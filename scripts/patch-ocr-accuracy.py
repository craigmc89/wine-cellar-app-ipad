#!/usr/bin/env python3
"""Label OCR accuracy fixes (14 Dec 2026).

Craig scanned Estevez Pinot Noir Reserva, Valle de Casablanca 2025 and
got producer "Frees", name "Pinot Nor Reserva Valle de Cas". Causes:
whole-photo passes downscaled by the 2.2MP cap lose small label text,
and the parse-based early stop accepted the garbled-but-plausible
first pass (a vintage was found) so the band-crop pass — which reads
small-in-frame bottles far better — never ran. Also relevance()
rejected every search result when the garbled producer was absent.

Fixes: 4.6MP prep cap; band pass second, band-Otsu fourth; early stop
only on a clean parse (no corrections/suspicious tokens); OCR token
post-correction against grape/region/label vocabulary (NOR->NOIR,
CAS->CASABLANCA); merged-lines parse candidate; region alias stripped
from name; producer miss no longer fatal in relevance(); extra
producer-free candidate/lookup queries.
Idempotent: fails loudly on missing anchor, no-op if already applied.
"""
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "public/index.html"
s = open(path).read()
if "correctLabelText" in s:
    print("already applied"); sys.exit(0)

def rep(old, new, count=1):
    global s
    assert s.count(old) == count, f"anchor x{s.count(old)}: {old[:80]!r}"
    s = s.replace(old, new)

# 1. Prep cap 2.2MP -> 4.6MP (downscaling a 12MP phone photo 2.4x
#    shrank small label text below OCR legibility).
rep("""    /* Aim for ~1400px wide, but cap total pixels: a tall screenshot
       upscaled width-only became a 4.3MP interpolated PNG with no
       extra information, just slower OCR. */
    var scale = Math.max(1, 1400 / sw);
    scale = Math.min(scale, Math.sqrt(2200000 / (sw * sh)));""",
"""    /* Aim for ~1400px wide, but cap total pixels: a tall screenshot
       upscaled width-only became a huge interpolated PNG with no
       extra information, just slower OCR. The cap is 4.6MP, not
       2.2MP: at 2.2MP a 12MP phone photo was downscaled 2.4x and
       small label print (producer line, region line) fell below
       OCR legibility — ESTEVEZ read as "Frees", CASABLANCA as "Cas"
       (14 Dec 2026). */
    var scale = Math.max(1, 1400 / sw);
    scale = Math.min(scale, Math.sqrt(4600000 / (sw * sh)));""")
rep('    ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, c.width, c.height);',
    '    ctx.imageSmoothingEnabled = true;\n'
    '    ctx.imageSmoothingQuality = "high";\n'
    '    ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, c.width, c.height);')

# 2. regionInText returns the matched alias too.
rep("  return best ? { region: best[0], country: best[1] } : null;",
    "  return best ? { region: best[0], country: best[1], alias: best[2] || best[0] } : null;")

# 3. Token post-correction, inserted before parseLabelText.
correction = r'''
/* OCR post-correction against the wine vocabulary Craig's labels
   actually use. Tesseract on a dark, curved label drops/merges
   letters: NOIR -> NOR, CASABLANCA -> CAS (label wrap truncation).
   A token is corrected only when it is not already vocabulary and
   exactly one vocabulary word is within edit distance 1 (2 for
   long words), or it is a unique long prefix of a grape/region word
   in a valley context ("VALLE DE CAS"). Producer names survive:
   "Baron", "Prima", "Catena", "Estevez" have no near vocabulary
   neighbour. Returns {text, corrections}. */
var LABEL_WORDS = ("reserva reserve gran crianza estate valle valley specially selected " +
  "old vines single vineyard barrel oak cuvee prestige brut sec doux blanc blanco " +
  "bianco rouge tinto rosso rose rosado vieilles vignes chateau domaine bodega bodegas " +
  "vina quinta tenuta cantina weingut clos castello fattoria podere mas superiore " +
  "classico riserva vendemmia annata cosecha crianza roble joven semiseco dulce").split(" ");
var labelVocabCache = null;
function labelVocab(){
  if (labelVocabCache) return labelVocabCache;
  var all = {}, grapeRegion = {};
  function add(words, target){
    String(words).split(/[^A-Za-zÀ-ÿ]+/).forEach(function(w){
      var f = fold(w); if (f.length >= 3) target[f] = w;
    });
  }
  GRAPES.forEach(function(g){ add(g[0], all); add(g[0], grapeRegion); });
  REGIONS.forEach(function(r){ add(r[0], all); add(r[0], grapeRegion);
    if (r[2]){ add(r[2], all); add(r[2], grapeRegion); } });
  COUNTRIES.forEach(function(c){ add(c[0], all); });
  LABEL_WORDS.forEach(function(w){ all[fold(w)] = w; });
  labelVocabCache = { all: all, grapeRegion: grapeRegion };
  return labelVocabCache;
}
function correctLabelText(text){
  var vocab = labelVocab(), corrections = 0;
  var out = String(text || "").split("\n").map(function(line){
    var toks = line.split(/(\s+)/);
    var words = toks.filter(function(t){ return /\S/.test(t); });
    var wi = -1;
    return toks.map(function(tok){
      if (!/\S/.test(tok)) return tok;
      wi++;
      var m = tok.match(/^([^A-Za-zÀ-ÿ]*)([A-Za-zÀ-ÿ]+)([^A-Za-zÀ-ÿ]*)$/);
      if (!m) return tok;
      var core = m[2], f = fold(core);
      if (f.length < 3 || vocab.all[f]) return tok;
      var fixed = null;
      /* Truncation: unique long grape/region word this token starts,
         in a valley line or when the token itself is long. */
      if (/\b(valle|valley)\b/i.test(line) || f.length >= 5){
        var pref = Object.keys(vocab.grapeRegion).filter(function(w){
          return w.length >= f.length + 3 && w.length >= 8 &&
            w.indexOf(f) === 0;
        });
        if (pref.length === 1) fixed = vocab.grapeRegion[pref[0]];
      }
      if (!fixed){
        var allowed = f.length >= 7 ? 2 : 1, bestD = 99, bestW = null, tie = false;
        Object.keys(vocab.all).forEach(function(w){
          if (Math.abs(w.length - f.length) > allowed) return;
          var d = editDistance(f, w);
          if (d < bestD){ bestD = d; bestW = w; tie = false; }
          else if (d === bestD) tie = true;
        });
        if (bestW && bestD <= allowed && !tie) fixed = vocab.all[bestW];
      }
      if (!fixed) return tok;
      corrections++;
      var letters = core.replace(/[^A-Za-zÀ-ÿ]/g, "");
      var upper = letters.replace(/[^A-ZÀ-Þ]/g, "").length;
      var styled = (letters.length && upper / letters.length > 0.8)
        ? fixed.toUpperCase() : fixed;
      return m[1] + styled + m[3];
    }).join("");
  }).join("\n");
  return { text: out, corrections: corrections };
}
'''
rep("function parseLabelText(text, meta){\n  var raw = String(text||\"\");",
    correction + "function parseLabelText(text, meta){\n"
    "  var corrected = correctLabelText(String(text||\"\"));\n"
    "  var raw = corrected.text;")

# 4. Strip region alias forms ("VALLE DE CASABLANCA") from name lines.
rep("""    if (regionHit && idx > 0 && fold(out) !== fold(regionHit.region)){
      var stripped = out.replace(
        new RegExp(regionHit.region.replace(/[.*+?^${}()|[\\]\\\\]/g,"\\\\$&"), "i"), " ");
      if (cleanText(stripped).split(" ").length >= 2) out = stripped;
    }""",
"""    if (regionHit && idx > 0 && fold(out) !== fold(regionHit.region)){
      var forms = [regionHit.region, regionHit.alias,
        "valle de " + (regionHit.alias || ""), "valley of " + (regionHit.alias || ""),
        (regionHit.alias || "") + " valley"];
      var stripped = out;
      forms.forEach(function(form){
        if (form && fold(form).length > 3)
          stripped = stripped.replace(new RegExp(
            form.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\$&"), "i"), " ");
      });
      if (cleanText(stripped).split(" ").length >= 2) out = stripped;
    }""")
rep("""    var nameObjs = nameLines.filter(function(o){
      if (regionHit && fold(o.line) === fold(regionHit.region)) return false;""",
"""    var nameObjs = nameLines.filter(function(o){
      if (regionHit && (fold(o.line) === fold(regionHit.region) ||
          fold(o.line) === fold(regionHit.alias || "") ||
          fold(o.line) === fold("valle de " + (regionHit.alias || "")) ||
          fold(o.line) === fold((regionHit.alias || "") + " valley")))
        return false;""")

# 5. Parse returns corrections + suspicious (extra passes needed).
rep("""  return {
    name: name, producer: producer, vintage: vintage,
    region: regionHit ? regionHit.region : "", country: country || "",
    grapes: grapes.join(", "), style: style || "", nameScore: nameScore,
    lines: scored.map(function(o){ return o.line; })
  };""",
"""  /* Suspicious = the read needed vocabulary correction, or the
     producer token was read with low confidence. A suspicious parse
     may still be shown, but it must not stop the extra OCR passes:
     the garbled Estevez read was "plausible" and stopped the scan
     before the band pass that would have read it cleanly. */
  var suspicious = corrected.corrections > 0;
  if (!suspicious && producer && wordConf){
    var pToks = fold(producer).split(" ").filter(Boolean);
    if (pToks.length && pToks.every(function(t){
      return wordConf[t] != null && wordConf[t] < 60; })) suspicious = true;
  }
  return {
    name: name, producer: producer, vintage: vintage,
    region: regionHit ? regionHit.region : "", country: country || "",
    grapes: grapes.join(", "), style: style || "", nameScore: nameScore,
    corrections: corrected.corrections, suspicious: suspicious,
    lines: scored.map(function(o){ return o.line; })
  };""")

# 5b. Strip trailing region phrase fragments from the joined name
#     ("Pinot Noir Reserva Valle de" -> "Pinot Noir Reserva").
rep("""  /* A one-word generic line ("WINE", "VIN") never belongs in the name. */""",
"""  if (regionHit){
    var nameForms = ["valle de " + (regionHit.alias || ""),
      "valley of " + (regionHit.alias || ""),
      (regionHit.alias || "") + " valley", "valle de", "valley of"];
    /* Multi-word region names only: bare "Frascati"/"Chianti"/"Rioja"
       are part of the wine's name, never stripped. */
    if (regionHit.region.indexOf(" ") !== -1) nameForms.push(regionHit.region);
    nameForms.forEach(function(form){
      if (form && fold(form).length > 3)
        name = name.replace(new RegExp("\\\\b" +
          form.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\$&") + "\\\\b", "i"), " ");
    });
    name = cleanText(name);
  }
  /* A one-word generic line ("WINE", "VIN") never belongs in the name. */""")

# 6. Multi-pass: band second, clean-only early stop, merged candidate.
old_mp_start = s.index("function readLabelMultiPass(img, photo){")
old_mp_end = s.index("function readLabelText(photo, opts){")
new_mp = r'''function readLabelMultiPass(img, photo){
  var best = null, allPasses = [];
  function consider(res){
    if (!res) return null;
    allPasses.push(res);
    var s = scoreOcrPass(res);
    if (!best || s.score > best.score.score) best = { res: res, score: s };
    return s;
  }
  var readerFailed = false;
  function pass(prep, psm){
    if (!prep || readerFailed) return Promise.resolve(null);
    return ocrWithTesseractDetailed(prep, psm).then(consider).catch(function(e){
      /* A reader that cannot load will not load on pass 2 or 3:
         fail fast with the real error instead of retrying the CDN
         three times and blaming the label. */
      if (e && /reader|timed out/i.test(e.message || "")) { readerFailed = true; throw e; }
      return null;
    });
  }
  /* Early stop only on a CLEAN parse: plausible, with vintage/grape/
     region, and no vocabulary corrections or low-confidence producer.
     The old bar (plausible + vintage) accepted "Frees / Pinot Nor
     Reserva Valle de Cas 2025" and never ran the band pass. */
  function parseCleanEnough(){
    if (!best) return null;
    try {
      var meta = { confidence: best.score.avgConf, highConfWords: best.score.highConfWords, words: best.res.words };
      var parsed = parseLabelText(best.res.text, meta);
      return (labelReadPlausible(parsed, meta) && !parsed.suspicious &&
        !!(parsed.vintage || parsed.grapes || parsed.region)) ? parsed : null;
    } catch(e){ return null; }
  }
  function parseQuality(parsed, meta){
    if (!parsed || !parsed.name) return -1;
    var q = (labelReadPlausible(parsed, meta) ? 100 : 0) +
      (parsed.nameScore || 0) +
      (parsed.grapes ? 10 : 0) + (parsed.region ? 10 : 0) +
      (parsed.vintage ? 5 : 0) + (parsed.producer ? 5 : 0) -
      (parsed.corrections || 0) * 8 - (parsed.suspicious ? 15 : 0);
    return q;
  }
  function finish(){
    var res = best ? best.res : { text: "", words: [] };
    var s = best ? best.score : { score: 0, realWords: 0, highConfWords: 0, vocab: 0, avgConf: 0 };
    /* Merged candidate: unique lines from every pass. One pass may
       read the producer, another the name/region; the union parse
       wins only when it is measurably better than the best pass. */
    if (allPasses.length > 1){
      try {
        var seenLine = {}, mergedLines = [], mergedWords = [];
        allPasses.forEach(function(p){
          String(p.text || "").split("\n").forEach(function(l){
            var k = fold(l);
            if (k && !seenLine[k]){ seenLine[k] = 1; mergedLines.push(l); }
          });
          (p.words || []).forEach(function(w){ mergedWords.push(w); });
        });
        var meta = { confidence: s.avgConf, highConfWords: s.highConfWords, words: res.words };
        var mergedMeta = { confidence: s.avgConf, highConfWords: s.highConfWords, words: mergedWords };
        var bestQ = parseQuality(parseLabelText(res.text, meta), meta);
        var mergedText = mergedLines.join("\n");
        var mergedQ = parseQuality(parseLabelText(mergedText, mergedMeta), mergedMeta);
        if (mergedQ > bestQ) res = { text: mergedText, words: mergedWords };
      } catch(e){}
    }
    var real = (res.words || []).filter(function(w){
      return (+w.confidence || 0) >= 30 && ocrWordIsReal(w.text);
    });
    var avg = real.length
      ? Math.round(real.reduce(function(a, w){ return a + (+w.confidence || 0); }, 0) / real.length)
      : 0;
    return { text: res.text, confidence: avg,
      highConfWords: s.highConfWords, realWords: s.realWords, words: res.words || [] };
  }
  function isStrong(s){
    if (!s || s.avgConf < 75) return false;
    var parsed = parseCleanEnough();
    if (!parsed) return false;
    /* A clean, complete parse stops early even with few words
       (Prima Luna/Frascati is three); a thin parse (grape only, no
       producer) never does, however confident. */
    return (s.realWords >= 5 && s.vocab >= 2) ||
      (s.realWords >= 4 && s.vocab >= 3 && !!parsed.producer) ||
      (s.realWords >= 3 && s.vocab >= 2 && !!parsed.producer && !!parsed.region);
  }
  /* Pass order: whole photo, then the bottle band (x 0.15-0.85,
     y 0.20-0.95, PSM 11) — the band reads small-in-frame bottles
     far better because the label fills more of the frame — then
     Otsu variants of each. A clean read stops early; anything
     suspicious earns all four passes. */
  var std = prepOcrImage(img, null) || photo;
  return pass(std, 6).then(function(){
    if (isStrong(best ? best.score : null)) return null;
    var band = prepOcrImage(img, [0.15, 0.85, 0.20, 0.95]) || photo;
    return pass(band, 11);
  }).then(function(){
    if (isStrong(best ? best.score : null)) return null;
    var otsu = prepOcrImage(img, null, "otsu") || photo;
    return pass(otsu, 6);
  }).then(function(){
    if (isStrong(best ? best.score : null)) return null;
    var bandOtsu = prepOcrImage(img, [0.15, 0.85, 0.20, 0.95], "otsu") || photo;
    return pass(bandOtsu, 11);
  }).then(finish);
}
'''
s = s[:old_mp_start] + new_mp + s[old_mp_end:]

# 7. relevance(): garbled producer must not reject every result.
rep("""  if (producerTokens.length){
    var producerHit = producerTokens.some(function(t){
      return hasPhrase(hay, t) || fuzzyWordIn(hay, t);
    });
    if (!producerHit) return -1;
  }""",
"""  var producerHit = !producerTokens.length || producerTokens.some(function(t){
    return hasPhrase(hay, t) || fuzzyWordIn(hay, t);
  });""")
rep("""  var score = hits * 2 + (producerTokens.length ? 3 : 0);""",
"""  /* A producer miss is a penalty, not a rejection, when the name
     itself matches well: a garbled scanned producer ("Frees" for
     Estevez) used to reject every result including the right wine.
     With a weak name match the producer is still required. */
  if (!producerHit && hits < Math.max(2, Math.ceil(nameTokens.length * 0.6)))
    return -1;
  var score = hits * 2 + (producerHit && producerTokens.length ? 3 : 0);""")

# 8. Producer-free queries: candidate + lookup.
rep("""  var queries = [base + " wine"];
  if (identity.region)
    queries.push([identity.name, identity.region, "wine"]
      .filter(Boolean).join(" "));""",
"""  var queries = [base + " wine"];
  if (identity.region)
    queries.push([identity.name, identity.region, "wine"]
      .filter(Boolean).join(" "));
  /* Producer-free phrasings: a garbled scanned producer must not
     poison every query. */
  queries.push([identity.name, identity.vintage, "wine"]
    .filter(Boolean).join(" "));
  if (identity.grapes)
    queries.push([identity.grapes, identity.region, identity.vintage, "wine"]
      .filter(Boolean).join(" "));""")
rep("""  return Promise.all(queries.slice(0, 2).map(runQuery)).then(function(){
    /* A third phrasing only when the first two found little. */
    if (queries.length > 2 && rankCandidates(identity, collected).length < 3)
      return runQuery(queries[2]);
    return null;
  })""",
"""  return Promise.all(queries.slice(0, 3).map(runQuery)).then(function(){
    /* A fourth phrasing only when the first three found little. */
    if (queries.length > 3 && rankCandidates(identity, collected).length < 3)
      return runQuery(queries[3]);
    return null;
  })""")
rep("""    baseNoVintage + (identity.region ? " " + identity.region : "")
      + " grapes blend region alcohol serving temperature decant\"""",
"""    [identity.name, identity.vintage, identity.region]
      .filter(Boolean).join(" ")
      + " grapes blend region alcohol serving temperature decant\"""")

open(path, "w").write(s)
print("patched", path)
