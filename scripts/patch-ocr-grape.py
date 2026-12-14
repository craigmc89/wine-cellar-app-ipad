#!/usr/bin/env python3
"""Grape-context OCR correction (14 Dec 2026, Estevez re-scan 3).

Craig re-scanned the Estevez Pinot Noir Reserva 2025 after the
fragment fix and got producer "Ping", name "Noir Reserva": PINOT was
OCR'd as "Ping" (edit distance 2 from Pinot, so the distance-1
vocabulary corrector left it), the grape split across lines, and the
parser took the first line as the producer. Fixes, both apps:

- correctLabelText gains a grape-context pre-pass over the whole
  text (line breaks included): a token next to Noir/Blanc/Grigio/
  Sauvignon/Franc etc. that is within edit distance 2 of the grape's
  first word with a shared 3-letter prefix is corrected ("Ping Noir"
  -> "Pinot Noir", "Sauvignom Blanc", "Cabernrt Sauvignon"), and a
  single-word grape garbled by one edit next to Reserva/Crianza/etc.
  is corrected ("Malbce Reserva" -> Malbec). Producer names are
  protected: Pingus (a real producer) is never corrected, nor are
  Baron/Prima/Catena/Marzano/Estevez/Errazuriz.
- parseLabelText merges a grape split across candidate lines
  ("Pinot" / "Noir Reserva"), treats a grape-led first line as the
  name (never the producer), and promotes a later single-token line
  (a producer read in a later OCR pass, e.g. ESTEVEZ in the merged
  candidate) to producer. A short all-caps line is no longer dropped
  purely for low word confidence.
- Merged-pass candidate: producer presence is worth more in parse
  quality and the merged read needs a smaller margin to win, so a
  producer only one pass read (ESTEVEZ) is not discarded.
- candidateQueries puts a corrected-grape query ("Pinot Noir
  Reserva 2025 wine", with region when read) in the first queries
  run, so a dubious producer cannot poison the match picker.
"""
import pathlib
import sys

HELPER = r'''
/* Grape-context correction, run before the per-token vocabulary
   pass. A garbled grape first word is only recognisable from its
   partner: "Ping" alone could be anything, but "Ping Noir Reserva"
   can only be Pinot Noir — and PINOT -> Ping is edit distance 2,
   beyond the generic corrector's distance-1 limit for short words.
   The partner word (Noir/Blanc/Grigio/Sauvignon/Franc...) must be
   present (exact, or one edit away), the garbled token must share a
   3-letter prefix with the grape word, and the match must be
   unique. Single-word grapes are corrected on one edit only with
   label context beside them (Reserva/Crianza/Estate...). Producer
   names are protected outright — Pingus is a real producer and
   must never become Pinot. Works across line breaks, because the
   grape split across lines ("Ping" / "Noir Reserva") is exactly
   how this failure arrived. */
var LABEL_PROTECTED = { pingus:1, catena:1, baron:1, prima:1, luna:1,
  marzano:1, estevez:1, errazuriz:1, bouchard:1, antinori:1,
  torres:1, penfolds:1, guigal:1, chapoutier:1, drouhin:1 };
function grapeContextCorrect(text){
  var vocab = labelVocab(), corrections = 0;
  var parts = String(text || "").split(/(\s+)/);
  var words = [];
  parts.forEach(function(part, idx){
    var m = part.match(/^([^A-Za-zÀ-ÿ]*)([A-Za-zÀ-ÿ]+)([^A-Za-zÀ-ÿ]*)$/);
    if (m) words.push({ idx: idx, pre: m[1], core: m[2], post: m[3],
      f: fold(m[2]), done: false });
  });
  function styled(core, fixed){
    var letters = core.replace(/[^A-Za-zÀ-ÿ]/g, "");
    var upper = letters.replace(/[^A-ZÀ-Þ]/g, "").length;
    return (letters.length && upper / letters.length > 0.8)
      ? fixed.toUpperCase() : fixed;
  }
  function replaceWord(w, fixed){
    if (fold(fixed) === w.f) return;
    parts[w.idx] = w.pre + styled(w.core, fixed) + w.post;
    w.core = fixed; w.f = fold(fixed); w.done = true;
    corrections++;
  }
  function commonPrefix(a, b){
    var n = 0;
    while (n < a.length && n < b.length && a[n] === b[n]) n++;
    return n;
  }
  var multi = [], single = [];
  GRAPES.forEach(function(g){
    var gw = fold(g[0]).split(" ");
    if (gw.length === 2) multi.push({ name: g[0], words: g[0].split(" "), f: gw });
    else if (gw.length === 1) single.push({ name: g[0], f: gw[0] });
  });
  /* Two-word grapes: partner word present, first word garbled. */
  for (var i = 0; i + 1 < words.length; i++){
    var a = words[i], b = words[i + 1];
    if (a.done || LABEL_PROTECTED[a.f]) continue;
    var cands = [];
    multi.forEach(function(g){
      var bExact = b.f === g.f[1];
      var bFuzzy = !bExact && g.f[1].length >= 4 && !vocab.all[b.f] &&
        editDistance(b.f, g.f[1]) <= 1;
      if (!bExact && !bFuzzy) return;
      if (a.f === g.f[0]){
        if (!bExact) cands.push({ g: g, d: 0 });
        return;
      }
      if (vocab.all[a.f]) return; /* a real vocabulary word, not a garble */
      var d = editDistance(a.f, g.f[0]);
      if (d <= 2 && (commonPrefix(a.f, g.f[0]) >= 3 ||
          (a.f.length >= 3 && g.f[0].indexOf(a.f) === 0)))
        cands.push({ g: g, d: d });
    });
    if (!cands.length) continue;
    cands.sort(function(x, y){ return x.d - y.d; });
    if (cands.length > 1 && cands[1].d === cands[0].d &&
        cands[1].g.name !== cands[0].g.name) continue; /* ambiguous */
    replaceWord(a, cands[0].g.words[0]);
    replaceWord(b, cands[0].g.words[1]);
    a.done = true; b.done = true;
  }
  /* Single-word grapes: one edit (two for long names), label context
     beside the token, unique match. Length at least 6 so a producer
     surname like Merlo is never "corrected" to Merlot. */
  var context = { reserva:1, riserva:1, gran:1, crianza:1, estate:1,
    classico:1, superiore:1, valle:1, valley:1, vineyard:1, old:1 };
  words.forEach(function(w, wi){
    if (w.done || LABEL_PROTECTED[w.f] || vocab.all[w.f]) return;
    if (w.f.length < 6) return;
    var near = [words[wi - 1], words[wi + 1]].some(function(n){
      return n && context[n.f];
    });
    if (!near) return;
    var cands = [];
    single.forEach(function(g){
      var allowed = g.f.length >= 9 ? 2 : 1;
      var d = editDistance(w.f, g.f);
      if (d <= allowed && commonPrefix(w.f, g.f) >= 3)
        cands.push({ g: g, d: d });
    });
    if (!cands.length) return;
    cands.sort(function(x, y){ return x.d - y.d; });
    if (cands.length > 1 && cands[1].d === cands[0].d) return;
    replaceWord(w, cands[0].g.name);
  });
  return { text: parts.join(""), corrections: corrections };
}
/* Is this line led by a grape (the wine's name, not its producer)?
   "Pinot Noir Reserva", "Chardonnay", "Malbec Mendoza" — yes.
   Anything after the grape must be label furniture (reserva, estate,
   region words), so "Malbec House" style producer lines survive. */
function labelLineGrapeLed(line){
  var f = fold(line);
  if (!f) return null;
  var best = null;
  GRAPES.forEach(function(g){
    var gf = fold(g[0]);
    if ((f === gf || f.indexOf(gf + " ") === 0) &&
        (!best || gf.length > fold(best).length)) best = g[0];
  });
  if (!best) return null;
  var rest = f.slice(fold(best).length).trim().split(" ").filter(Boolean);
  var furniture = { reserva:1, riserva:1, gran:1, crianza:1, estate:1,
    classico:1, superiore:1, old:1, vines:1, single:1, vineyard:1,
    valle:1, valley:1, de:1, del:1, di:1, of:1, the:1, selected:1,
    specially:1 };
  var regionWords = {};
  REGIONS.forEach(function(r){
    fold(r[0]).split(" ").forEach(function(w){ regionWords[w] = 1; });
    if (r[2]) fold(r[2]).split(" ").forEach(function(w){ regionWords[w] = 1; });
  });
  var ok = rest.every(function(w){ return furniture[w] || regionWords[w]; });
  return ok ? best : null;
}
'''

REPLACEMENTS = [
    # 1. helper + hook into correctLabelText
    ("""function correctLabelText(text){
  var vocab = labelVocab(), corrections = 0;
  var out = String(text || "").split("\\n").map(function(line){""",
     HELPER + """function correctLabelText(text){
  var vocab = labelVocab();
  var grapePass = grapeContextCorrect(String(text || ""));
  var corrections = grapePass.corrections;
  var out = grapePass.text.split("\\n").map(function(line){"""),
    # 2. low-confidence caps producer line survives
    ("""    return matched.some(function(t){ return wordConf[t] >= 50; });""",
     """    if (matched.some(function(t){ return wordConf[t] >= 50; })) return true;
    /* A short all-caps line (the small producer print, ESTEVEZ) is
       read with low confidence precisely because it is small; keep
       it as a producer candidate — the suspicious flag still earns
       the extra OCR passes. */
    var toks2 = o.line.split(/\\s+/);
    return toks2.length === 1 &&
      /^[A-ZÀ-Þ]{4,}$/.test(toks2[0].replace(/[^A-Za-zÀ-ÿ]/g, "")) &&
      matched.some(function(t){ return wordConf[t] >= 30; });"""),
    # 3. merge split grape lines + grape-led assignment
    ("""  var producer = "", name = "", nameLines = [];
  var estateWords = /^(chateau|domaine|bodegas?|vina|quinta|tenuta|cantina|weingut|mas|clos|castello|fattoria|podere)\\b/;
  if (cands.length){
    if (estateWords.test(fold(cands[0].line))){""",
     """  /* A grape split across lines ("Pinot" / "Noir Reserva") is one
     name line, never a producer plus a name starting "Noir". */
  for (var mi = 0; mi + 1 < cands.length; mi++){
    var lastTok = fold(cands[mi].line).split(" ").pop();
    var firstTok = fold(cands[mi + 1].line).split(" ")[0];
    var joined = lastTok + " " + firstTok;
    var isGrape = GRAPES.some(function(g){ return fold(g[0]) === joined; });
    if (isGrape){
      cands.splice(mi, 2, { line: cands[mi].line + " " + cands[mi + 1].line,
        raw: cands[mi].raw, score: cands[mi].score + cands[mi + 1].score });
      mi = -1;
    }
  }
  var producer = "", name = "", nameLines = [];
  var estateWords = /^(chateau|domaine|bodegas?|vina|quinta|tenuta|cantina|weingut|mas|clos|castello|fattoria|podere)\\b/;
  if (cands.length){
    if (labelLineGrapeLed(cands[0].line)){
      /* Grape-led first line is the name. The producer, if any pass
         read it, is a later single-token line (the merged candidate
         appends lines in pass order, so ESTEVEZ can land after the
         grape lines); promote it instead of naming the wine after
         it. */
      var rest = cands.slice(1), prodIdx = -1;
      for (var ri = 0; ri < rest.length; ri++){
        var rt = rest[ri].line.split(/\\s+/);
        if (rt.length === 1 && rt[0].replace(/[^A-Za-zÀ-ÿ]/g, "").length >= 4 &&
            ocrWordIsReal(rt[0]) && !labelVocab().all[fold(rt[0])] &&
            !(regionHit && fold(rt[0]) === fold(regionHit.alias || "")) &&
            !(country && fold(rt[0]) === fold(country))){
          prodIdx = ri; break;
        }
      }
      if (prodIdx >= 0){ producer = rest[prodIdx].line; rest.splice(prodIdx, 1); }
      var restForName = rest.filter(function(o){
        return labelLineGrapeLed(o.line) ||
          /^(reserva|riserva|gran reserva|crianza|estate|classico)$/i.test(fold(o.line)) ||
          (regionHit && fold(o.line).indexOf(fold(regionHit.alias || "###")) !== -1);
      });
      nameLines = [cands[0]].concat(restForName.slice(0, 2));
    } else if (estateWords.test(fold(cands[0].line))){"""),
    # 4. belt-and-braces producer/name reassembly before titleCase
    ("""  var nameScore = 0;
  nameLines.forEach(function(o){ nameScore += o.score; });
  name = titleCase(name); producer = titleCase(producer);""",
     """  var nameScore = 0;
  nameLines.forEach(function(o){ nameScore += o.score; });
  /* Never leave a grape split across producer and name, however it
     got there: producer "Pinot" (or a garble of it, "Ping") with a
     name starting "Noir" is Pinot Noir with no producer read. */
  if (producer && name){
    var pToks = fold(producer).split(" "), nToks = fold(name).split(" ");
    var pair = pToks[pToks.length - 1] + " " + nToks[0];
    var pairIsGrape = GRAPES.some(function(g){ return fold(g[0]) === pair; });
    var garbledPair = pToks.length === 1 && nToks[0] === "noir" &&
      editDistance(pToks[0], "pinot") <= 2 &&
      pToks[0].slice(0, 3) === "pin" && !LABEL_PROTECTED[pToks[0]];
    if (pairIsGrape || garbledPair){
      name = (garbledPair ? "Pinot" : producer) + " " + name;
      producer = "";
    } else if (labelLineGrapeLed(producer)){
      name = producer + " " + name;
      producer = "";
    }
  }
  name = titleCase(name); producer = titleCase(producer);"""),
    # 5. parse quality: producer worth more
    ("""      (parsed.vintage ? 5 : 0) + (parsed.producer ? 5 : 0) -""",
     """      (parsed.vintage ? 5 : 0) + (parsed.producer ? 12 : 0) -"""),
    # 6. merged candidate: keep caps producer lines, smaller margin
    ("""            var clean = cleanLabelLine(l);
            if (!clean || labelLineScore(clean) < 4) return;""",
     """            var clean = cleanLabelLine(l);
            var singleCaps = clean.split(/\\s+/).length === 1 &&
              /^[A-ZÀ-Þ]{4,}$/.test(clean.replace(/[^A-Za-zÀ-ÿ]/g, ""));
            if (!clean || (labelLineScore(clean) < 4 && !singleCaps)) return;"""),
    ("""        if (mergedQ > bestQ + 5) res = { text: mergedText, words: mergedWords };""",
     """        if (mergedQ > bestQ + 2) res = { text: mergedText, words: mergedWords };"""),
    # 7. candidate queries: corrected grape early
    ("""  var queries = (identity.fragmentQueries || []).slice();
  queries.push(base + " wine");""",
     """  var queries = (identity.fragmentQueries || []).slice();
  queries.push(base + " wine");
  /* Corrected-grape phrasings run early (the picker runs the first
     three queries): "Pinot Noir Reserva 2025 wine" finds the wine
     even when the scanned producer is garbled or missing. */
  var grape0 = (identity.grapes || "").split(",")[0].trim();
  if (grape0){
    var reservaWord = /\\breserva\\b/i.test(identity.name || "") ? "Reserva" : "";
    queries.splice(1, 0, [grape0, reservaWord, identity.region,
      identity.vintage, "wine"].filter(Boolean).join(" "));
    if (reservaWord)
      queries.splice(2, 0, [grape0, reservaWord, identity.vintage, "wine"]
        .filter(Boolean).join(" "));
  }
  if (/^noir\\b/i.test(identity.name || ""))
    queries.splice(1, 0, ["Pinot", identity.name, identity.vintage, "wine"]
      .filter(Boolean).join(" "));"""),
    # 8. editDistance transposition actually needs row i-2; the old
    # code used prev[j-2] (row i-1), so "malbce"->"malbec" cost 2
    # and single-grape correction never fired for transpositions.
    ("""  var prev = [], cur = [], i, j;
  for (j = 0; j <= b.length; j++) prev[j] = j;
  for (i = 1; i <= a.length; i++){
    cur[0] = i;
    for (j = 1; j <= b.length; j++){
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1,
        prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      /* Adjacent transposition ("malbce") is one typo, not two. */
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1])
        cur[j] = Math.min(cur[j], prev[j - 2] != null ? prev[j - 2] + 1 : cur[j]);
    }
    var tmp = prev; prev = cur; cur = tmp;
  }""",
     """  var prev2 = null, prev = [], cur = [], i, j;
  for (j = 0; j <= b.length; j++) prev[j] = j;
  for (i = 1; i <= a.length; i++){
    cur[0] = i;
    for (j = 1; j <= b.length; j++){
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1,
        prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      /* Adjacent transposition ("malbce") is one typo, not two. */
      if (prev2 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1])
        cur[j] = Math.min(cur[j], prev2[j - 2] + 1);
    }
    prev2 = prev; prev = cur; cur = [];
  }"""),
    # 9. fragment region phrase: "Valle de" only for valley regions
    # with a short alias (Casablanca), not "Valle de Ribera del Duero".
    ("""  var regionPhrase = parsed.regionAlias
    ? "Valle de " + parsed.regionAlias : (parsed.region || "");""",
     """  var regionPhrase = (parsed.regionAlias &&
      parsed.regionAlias !== parsed.region && /valley/i.test(parsed.region || ""))
    ? "Valle de " + parsed.regionAlias : (parsed.region || "");"""),
    # 10. no "Rioja Reserva Rioja" region query when name has region
    ("""  if (identity.region)
    queries.push([identity.name, identity.region, "wine"]
      .filter(Boolean).join(" "));""",
     """  if (identity.region && !hasPhrase(fold(identity.name), identity.region))
    queries.push([identity.name, identity.region, "wine"]
      .filter(Boolean).join(" "));"""),

]


def apply(base):
    path = pathlib.Path(base) / "public" / "index.html"
    src = path.read_text()
    for old, new in REPLACEMENTS:
        if new in src:
            continue
        n = src.count(old)
        assert n == 1, (base, n, old[:80])
        src = src.replace(old, new)
    path.write_text(src)
    print(base, "patched")


if __name__ == "__main__":
    for base in sys.argv[1:]:
        apply(base)
