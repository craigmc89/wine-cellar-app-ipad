#!/usr/bin/env python3
"""Label OCR fragments fix (14 Dec 2026, Estevez re-scan).

After the accuracy fix Craig re-scanned Estevez Pinot Noir Reserva,
Valle de Casablanca 2025 and got a hard failure: "I could make out:
ail RESER - VALLE DE CASABLANCA" and the app gave up. Causes found:
the photo was shrunk to 900px before OCR (the stored-photo size), so
a small-in-frame dark label had almost no pixels to read; the
whole-photo PSM6 pass floods the parse with background junk lines;
passes were chosen by raw word score, not parse quality, and the
merged-lines candidate let junk lines poison the name/producer; and
an implausible parse discarded usable fragments (Reserva + region)
instead of searching with them.

Fixes: OCR reads a separate 1800px copy (stored photo stays 900px);
band pass first, then band inverted+sharpened (light-on-dark labels),
whole, band-Otsu; passes chosen by parse quality; merged candidate
only from strong lines and only when measurably better; RESER ->
RESERVA prefix correction and 3-letter fragment lines dropped;
fragment fallback: grape/region/reserva/vintage fragments pre-fill
the form and run the match picker with fragment queries instead of
giving up. Shop scan gets the same fallback.
Idempotent: fails loudly on missing anchor, no-op if already applied.
"""
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "public/index.html"
s = open(path).read()
if "labelFragmentIdentity" in s:
    print("already applied"); sys.exit(0)

def rep(old, new, count=1):
    global s
    assert s.count(old) == count, f"anchor x{s.count(old)}: {old[:90]!r}"
    s = s.replace(old, new)

# --- 1. High-res OCR copy: stored photo stays 900px, OCR gets 1800px.
rep("""  function succeed(dataUrl){
    if (done) return;
    var photo = safePhoto(dataUrl);
    if (!photo){ fail(); return; }
    done = true; cb(photo);
  }""",
"""  function succeed(dataUrl, ocrUrl){
    if (done) return;
    var photo = safePhoto(dataUrl);
    if (!photo){ fail(); return; }
    done = true; cb(photo, safePhoto(ocrUrl) || photo);
  }""")
rep("""  function fromSource(src, w, h){
    try { succeed(shrinkImage(src, w, h, maxDim, quality)); }
    catch(err){
      /* Canvas trouble (very large photos can do this): retry smaller. */
      try { succeed(shrinkImage(src, w, h, Math.max(560, Math.round(maxDim * 0.66)), 0.65)); }
      catch(err2){ originalFile(); }
    }
  }""",
"""  function fromSource(src, w, h){
    try {
      var photo = shrinkImage(src, w, h, maxDim, quality);
      /* OCR gets its own bigger copy: the stored 900px photo starved
         the label reader when the bottle was small in frame — the
         Estevez re-scan read only "ail RESER / VALLE DE CASABLANCA"
         (14 Dec 2026). The big copy is never saved, so storage and
         sync payloads are unchanged. */
      var ocr = photo;
      if (maxDim < 1800){
        try { ocr = shrinkImage(src, w, h, 1800, 0.85); } catch(e){}
      }
      succeed(photo, ocr);
    }
    catch(err){
      /* Canvas trouble (very large photos can do this): retry smaller. */
      try { succeed(shrinkImage(src, w, h, Math.max(560, Math.round(maxDim * 0.66)), 0.65)); }
      catch(err2){ originalFile(); }
    }
  }""")
rep("""    reader.onload = function(){ succeed(reader.result); };""",
"""    reader.onload = function(){ succeed(reader.result, reader.result); };""")

# --- 2. prepOcrImage: inverted / sharpened modes for light-on-dark.
rep("""    if (mode === "otsu"){
      var thr = otsuThreshold(grey, grey.length);
      for (var k = 0; k < grey.length; k++) grey[k] = grey[k] > thr ? 255 : 0;
    } else {
      /* Contrast stretch around mid-grey: darkens print, whitens paper. */
      for (var k2 = 0; k2 < grey.length; k2++)
        grey[k2] = Math.max(0, Math.min(255, (grey[k2] - 128) * 1.6 + 128));
    }""",
"""    if (mode && mode.indexOf("otsu") !== -1){
      var thr = otsuThreshold(grey, grey.length);
      for (var k = 0; k < grey.length; k++) grey[k] = grey[k] > thr ? 255 : 0;
    } else {
      /* Contrast stretch around mid-grey: darkens print, whitens paper. */
      for (var k2 = 0; k2 < grey.length; k2++)
        grey[k2] = Math.max(0, Math.min(255, (grey[k2] - 128) * 1.6 + 128));
    }
    /* Light print on a dark label (Estevez: gold/white on black) is
       the opposite of what Tesseract expects; inverting gives it
       dark-on-light. Sharpening (3x3 unsharp) rescues small print
       softened by the phone's JPEG + downscale. */
    if (mode && mode.indexOf("inv") === 0){
      for (var k3 = 0; k3 < grey.length; k3++) grey[k3] = 255 - grey[k3];
    }
    if (mode && mode.indexOf("sharp") !== -1){
      var srcGrey = grey, W = c.width, H = c.height;
      grey = new Uint8Array(srcGrey.length);
      for (var y = 0; y < H; y++){
        for (var x = 0; x < W; x++){
          var idx = y * W + x;
          var up = srcGrey[Math.max(0, y - 1) * W + x];
          var dn = srcGrey[Math.min(H - 1, y + 1) * W + x];
          var lf = srcGrey[y * W + Math.max(0, x - 1)];
          var rt = srcGrey[y * W + Math.min(W - 1, x + 1)];
          var v = srcGrey[idx] * 2.2 - (up + dn + lf + rt) * 0.3;
          grey[idx] = Math.max(0, Math.min(255, v));
        }
      }
    }""")

# --- 3. RESER -> RESERVA: prefix expansion across label vocabulary.
rep("""      if (!fixed){
        var allowed = f.length >= 7 ? 2 : 1, bestD = 99, bestW = null, tie = false;""",
"""      if (!fixed && f.length >= 5){
        /* Truncated label word: RESER -> RESERVA, SELEC -> SELECTED.
           Unique prefix in the whole vocabulary, at least 2 letters
           missing, so real producer names are not expanded. */
        var prefAll = Object.keys(vocab.all).filter(function(w){
          return w.length >= f.length + 2 && w.indexOf(f) === 0;
        });
        if (prefAll.length === 1) fixed = vocab.all[prefAll[0]];
        else if (prefAll.length > 1 && prefAll.every(function(w){
          return /^(reserva|reserve|riserva)$/.test(w); }))
          fixed = "Reserva"; /* RESER prefixes both reserva and reserve */
      }
      if (!fixed){
        var allowed = f.length >= 7 ? 2 : 1, bestD = 99, bestW = null, tie = false;""")

# --- 4. Drop 3-letter fragment lines ("ail") from the parse.
rep("""  }).filter(function(o){ return o.score >= 2; })""",
"""  }).filter(function(o){ return o.score >= 2; })
  .filter(function(o){
    /* A lone 3-letter token that is not wine vocabulary ("ail" from
       a curved dark label) is a fragment, not a name or producer. */
    var toks = o.line.split(/\\s+/);
    if (toks.length !== 1) return true;
    var letters = toks[0].replace(/[^A-Za-zÀ-ÿ]/g, "");
    if (letters.length > 3) return true;
    return !!labelVocab().all[fold(letters)] ||
      LABEL_SMALL_OK.test(letters);
  })""")

# --- 5. Parse returns region alias (for fragment queries).
rep("""    region: regionHit ? regionHit.region : "", country: country || "",""",
"""    region: regionHit ? regionHit.region : "",
    regionAlias: regionHit ? (regionHit.alias || "") : "",
    country: country || "",""")

# --- 6. Multi-pass: band first, invsharp second, parse-quality choice.
old_start = s.index("function readLabelMultiPass(img, photo){")
old_end = s.index("function readLabelText(photo, opts){")
new_mp = r'''function readLabelMultiPass(img, photo){
  var best = null, allPasses = [];
  function parseQuality(parsed, meta){
    if (!parsed || !parsed.name) return -1;
    var q = (labelReadPlausible(parsed, meta) ? 100 : 0) +
      (parsed.nameScore || 0) +
      (parsed.grapes ? 10 : 0) + (parsed.region ? 10 : 0) +
      (parsed.vintage ? 5 : 0) + (parsed.producer ? 5 : 0) -
      (parsed.corrections || 0) * 8 - (parsed.suspicious ? 15 : 0) -
      Math.max(0, (parsed.lines || []).length - 6) * 3;
    return q;
  }
  function consider(res){
    if (!res) return null;
    allPasses.push(res);
    var sc = scoreOcrPass(res);
    var meta = { confidence: sc.avgConf, highConfWords: sc.highConfWords,
      words: res.words };
    var quality = -1;
    try { quality = parseQuality(parseLabelText(res.text, meta), meta); }
    catch(e){}
    /* Choose by parse quality, not raw word score: the whole-photo
       PSM6 pass floods in background junk words that outscore a
       clean band read while parsing to nonsense. */
    if (!best || quality > best.quality ||
        (quality === best.quality && sc.score > best.score.score))
      best = { res: res, score: sc, quality: quality };
    return sc;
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
  function finish(){
    var res = best ? best.res : { text: "", words: [] };
    var sc = best ? best.score : { score: 0, realWords: 0, highConfWords: 0, vocab: 0, avgConf: 0 };
    /* Merged candidate: strong lines only (score >= 4 or wine
       vocabulary) from every pass. One pass may read the producer,
       another the name/region; junk lines from the whole-photo pass
       must not poison the union. Wins only when measurably better. */
    if (allPasses.length > 1){
      try {
        var seenLine = {}, mergedLines = [], mergedWords = [];
        allPasses.forEach(function(p){
          String(p.text || "").split("\n").forEach(function(l){
            var clean = cleanLabelLine(l);
            if (!clean || labelLineScore(clean) < 4) return;
            var k = fold(clean);
            if (k && !seenLine[k]){ seenLine[k] = 1; mergedLines.push(clean); }
          });
          (p.words || []).forEach(function(w){ mergedWords.push(w); });
        });
        var meta = { confidence: sc.avgConf, highConfWords: sc.highConfWords, words: res.words };
        var mergedMeta = { confidence: sc.avgConf, highConfWords: sc.highConfWords, words: mergedWords };
        var bestQ = parseQuality(parseLabelText(res.text, meta), meta);
        var mergedText = mergedLines.join("\n");
        var mergedQ = parseQuality(parseLabelText(mergedText, mergedMeta), mergedMeta);
        if (mergedQ > bestQ + 5) res = { text: mergedText, words: mergedWords };
      } catch(e){}
    }
    var real = (res.words || []).filter(function(w){
      return (+w.confidence || 0) >= 30 && ocrWordIsReal(w.text);
    });
    var avg = real.length
      ? Math.round(real.reduce(function(a, w){ return a + (+w.confidence || 0); }, 0) / real.length)
      : 0;
    return { text: res.text, confidence: avg,
      highConfWords: sc.highConfWords, realWords: sc.realWords, words: res.words || [] };
  }
  function isStrong(sc){
    if (!sc || sc.avgConf < 75) return false;
    var parsed = parseCleanEnough();
    if (!parsed) return false;
    /* A clean, complete parse stops early even with few words
       (Prima Luna/Frascati is three); a thin parse (grape only, no
       producer) never does, however confident. */
    return (sc.realWords >= 5 && sc.vocab >= 2) ||
      (sc.realWords >= 4 && sc.vocab >= 3 && !!parsed.producer) ||
      (sc.realWords >= 3 && sc.vocab >= 2 && !!parsed.producer && !!parsed.region);
  }
  /* Pass order: bottle band first (x 0.15-0.85, y 0.20-0.95, PSM 11
     — the label fills more of the frame and phone/browser chrome is
     cut out), then the band inverted+sharpened (light print on a
     dark label), then the whole photo, then band-Otsu. A clean read
     stops early; anything suspicious earns all four passes. */
  var band = prepOcrImage(img, [0.15, 0.85, 0.20, 0.95]) || photo;
  return pass(band, 11).then(function(){
    if (isStrong(best ? best.score : null)) return null;
    var bandInv = prepOcrImage(img, [0.15, 0.85, 0.20, 0.95], "invsharp") || photo;
    return pass(bandInv, 11);
  }).then(function(){
    if (isStrong(best ? best.score : null)) return null;
    var std = prepOcrImage(img, null) || photo;
    return pass(std, 6);
  }).then(function(){
    if (isStrong(best ? best.score : null)) return null;
    var bandOtsu = prepOcrImage(img, [0.15, 0.85, 0.20, 0.95], "otsu") || photo;
    return pass(bandOtsu, 11);
  }).then(finish);
}
'''
s = s[:old_start] + new_mp + s[old_end:]

# --- 7. Fragment identity + queries (after parseLabelText).
frag = r'''
/* Partial-read fallback. A scan that only makes out fragments —
   "RESERVA / VALLE DE CASABLANCA" with no producer or grape — used
   to give up and blank the form. Those fragments are usually enough
   to find the wine: build a search identity from grape / reserva /
   region / vintage and let the match picker present candidates for
   Craig to tap. Returns null when there is nothing usable. */
function labelFragmentIdentity(parsed){
  if (!parsed) return null;
  var linesText = (parsed.lines || []).join(" ");
  var reserva = /\b(reser\w*|riserva|gran reserva|crianza)\b/i
    .test(linesText + " " + (parsed.name || ""));
  var signals = 0;
  if (parsed.region) signals++;
  if (parsed.grapes) signals++;
  if (parsed.vintage) signals++;
  if (reserva) signals++;
  if (signals < 2 || !(parsed.region || parsed.grapes)) return null;
  var regionPhrase = parsed.regionAlias
    ? "Valle de " + parsed.regionAlias : (parsed.region || "");
  var nameParts = [];
  if (parsed.grapes) nameParts.push(parsed.grapes.split(",")[0].trim());
  if (reserva) nameParts.push("Reserva");
  if (!nameParts.length) nameParts.push(regionPhrase || parsed.region);
  var queries = [];
  function addQuery(parts){
    var q = parts.filter(Boolean).join(" ").replace(/\s+/g, " ").trim();
    if (q && queries.indexOf(q) === -1) queries.push(q);
  }
  addQuery([parsed.grapes, reserva ? "Reserva" : "", regionPhrase,
    parsed.vintage, "wine"]);
  addQuery([reserva ? "Reserva" : "", regionPhrase, parsed.grapes,
    parsed.vintage, "wine"]);
  addQuery([linesText, parsed.vintage, "wine"]);
  addQuery([parsed.grapes, parsed.region, parsed.vintage, "wine"]);
  return {
    name: nameParts.join(" "), producer: "",
    vintage: parsed.vintage || "", region: parsed.region || "",
    country: parsed.country || "", grapes: parsed.grapes || "",
    style: parsed.style || "", fragment: true,
    fragmentQueries: queries,
    fragmentLines: (parsed.lines || []).slice(0, 3)
  };
}
'''
rep("\n/* Web search from the phone:", frag + "\n/* Web search from the phone:")

# --- 8. candidateQueries honours fragment queries first.
rep("""function candidateQueries(identity){
  var base = [identity.producer, identity.name, identity.vintage]
    .filter(Boolean).join(" ");
  var queries = [base + " wine"];""",
"""function candidateQueries(identity){
  var base = [identity.producer, identity.name, identity.vintage]
    .filter(Boolean).join(" ");
  var queries = (identity.fragmentQueries || []).slice();
  queries.push(base + " wine");""")

# --- 8b. candidateFromResult region fields (hit is an object).
rep('var where = hit ? { region: hit[0], country: hit[1] } : { region: "", country: "" };',
    'var where = hit ? { region: hit.region, country: hit.country } : { region: "", country: "" };')

# --- 9. runFormLookup: preset identity + forced picker for fragments.
rep("""  var identity = formIdentity();
  if (!identity.name){
    toast("Add the wine name first, then auto-fill.");
    $("#wine-form").elements.name.focus();
    return Promise.resolve(null);
  }
  var corrected = applyAlias(identity);""",
"""  var identity = opts.identity || formIdentity();
  if (!identity.name){
    toast("Add the wine name first, then auto-fill.");
    $("#wine-form").elements.name.focus();
    return Promise.resolve(null);
  }
  var corrected = identity.fragment ? identity : applyAlias(identity);""")
rep("""    if (!candidates.length ||
        (candidates.length === 1 && candidateIsExact(identity, candidates[0])))
      return runFormLookupDirect(force, identity);""",
"""    if (!candidates.length && identity.fragment){
      paintFormPulled("The label only read in part" +
        (identity.fragmentLines && identity.fragmentLines.length
          ? " — I could make out: " + identity.fragmentLines.join(" · ") + "."
          : ".") +
        " I searched with that but found no clear match. Type the name" +
        " and producer, then tap Auto-fill from the web.");
      $("#wine-form").elements.name.focus();
      return null;
    }
    if (!candidates.length ||
        (!opts.forcePicker && candidates.length === 1 &&
         candidateIsExact(identity, candidates[0])))
      return runFormLookupDirect(force, identity);""")
rep("""      if (!choice || choice === "manual"){
        paintFormPulled("No match chosen — the details above are yours " +
          "to fill in, or tap Auto-fill from the web to see the matches again.");""",
"""      if (!choice || choice === "manual"){
        paintFormPulled(identity.fragment
          ? "No match chosen — type the name and producer from the " +
            "label, then tap Auto-fill from the web."
          : "No match chosen — the details above are yours " +
            "to fill in, or tap Auto-fill from the web to see the matches again.");""")

# --- 10. Form scan flows: use OCR copy, fragment fallback, pre-fill.
form_old = """function setFormPhoto(d){
  formState.photo = d; paintFormPhoto();
  /* A fresh label photo on a blank form is read and looked up automatically,
     just like the main Scan button. */
  if ($("#wine-form").elements.name.value.trim()) return;
  var seq = formState.lookupSeq;
  paintFormPulled("Reading the label…");
  readLabelText(d).then(function(result){
    if (seq !== formState.lookupSeq) return;
    var parsed = parseLabelText(result.text, result);
    if (!labelReadPlausible(parsed, result)){
      paintFormPulled("The label didn't read clearly" + (parsed.lines && parsed.lines.length ? " — I could make out: " + parsed.lines.slice(0, 3).join(" · ") + "." : ".") + " Type the name and producer, then tap Auto-fill from the web.");
      return;
    }"""
form_new = """function handleFormLabelRead(result, seq){
  if (seq !== formState.lookupSeq) return null;
  var parsed = parseLabelText(result.text, result);
  var f = $("#wine-form");
  if (!labelReadPlausible(parsed, result)){
    /* Pre-fill what did read, then search with the fragments and
       show the match picker instead of giving up. */
    ["vintage","region","country","grapes"].forEach(function(k){
      if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];
    });
    if (parsed.style && formState.styleAuto){
      f.elements.style.value = parsed.style; paintFormPhoto();
    }
    var frag = labelFragmentIdentity(parsed);
    if (frag){
      paintFormPulled("The label only read in part — I could make out: " +
        frag.fragmentLines.join(" · ") + ". Searching with that…");
      return runFormLookup(false, { identity: frag, forcePicker: true });
    }
    paintFormPulled("The label didn't read clearly" + (parsed.lines && parsed.lines.length ? " — I could make out: " + parsed.lines.slice(0, 3).join(" · ") + "." : ".") + " Type the name and producer, then tap Auto-fill from the web.");
    return null;
  }
  ["name","producer","vintage","region","country","grapes"].forEach(function(k){
    if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];
  });
  if (parsed.style && formState.styleAuto){
    f.elements.style.value = parsed.style; paintFormPhoto();
  }
  toast("Label read: " + [parsed.producer, parsed.name, parsed.vintage].filter(Boolean).join(" ") + ".");
  return runFormLookup();
}
function setFormPhoto(d, ocr){
  formState.photo = d; paintFormPhoto();
  /* A fresh label photo on a blank form is read and looked up automatically,
     just like the main Scan button. */
  if ($("#wine-form").elements.name.value.trim()) return;
  var seq = formState.lookupSeq;
  paintFormPulled("Reading the label…");
  readLabelText(ocr || d).then(function(result){
    return handleFormLabelRead(result, seq);
  }).catch(function(){
    if (seq === formState.lookupSeq)
      paintFormPulled("The label reader could not load — type the name and producer, then tap Auto-fill from the web.");
  });
}
function setFormPhotoUnused(d){
  formState.photo = d; paintFormPhoto();
  if ($("#wine-form").elements.name.value.trim()) return;
  var seq = formState.lookupSeq;
  paintFormPulled("Reading the label…");
  readLabelText(d).then(function(result){
    if (seq !== formState.lookupSeq) return;
    var parsed = parseLabelText(result.text, result);
    if (!labelReadPlausible(parsed, result)){
      paintFormPulled("The label didn't read clearly" + (parsed.lines && parsed.lines.length ? " — I could make out: " + parsed.lines.slice(0, 3).join(" · ") + "." : ".") + " Type the name and producer, then tap Auto-fill from the web.");
      return;
    }"""
rep(form_old, form_new)
# remove the now-dead tail of the old setFormPhoto body
rep("""    var f = $("#wine-form");
    ["name","producer","vintage","region","country","grapes"].forEach(function(k){
      if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];
    });
    if (parsed.style && formState.styleAuto){
      f.elements.style.value = parsed.style; paintFormPhoto();
    }
    return runFormLookup();
  }).catch(function(){
    if (seq === formState.lookupSeq)
      paintFormPulled("The label reader could not load — type the name and producer, then tap Auto-fill from the web.");
  });
}
$("#btn-photo-camera")""",
"""    return handleFormLabelRead(result, seq);
  }).catch(function(){
    if (seq === formState.lookupSeq)
      paintFormPulled("The label reader could not load — type the name and producer, then tap Auto-fill from the web.");
  });
}
$("#btn-photo-camera")""")
# delete the unused stub entirely (keep one definition)
start = s.index("function setFormPhotoUnused(d){")
end = s.index('$("#btn-photo-camera")')
s = s[:start] + s[end:]

# --- 11. Main Scan button flow: OCR copy + shared handler.
rep("""  openPhotoChooser("Scan a bottle", function(d){
    openForm(null, {photo:d, list:"cellar"});
    var seq = formState.lookupSeq;
    paintFormPulled("Reading the label…");
    readLabelText(d).then(function(result){
      if (seq !== formState.lookupSeq) return;
      var parsed = parseLabelText(result.text, result);
      if (!labelReadPlausible(parsed, result)){
        paintFormPulled("The label didn't read clearly" + (parsed.lines && parsed.lines.length ? " — I could make out: " + parsed.lines.slice(0, 3).join(" · ") + "." : ".") + " Type the name and producer, then tap Auto-fill from the web.");
        return;
      }
      var f = $("#wine-form");
      ["name","producer","vintage","region","country","grapes"].forEach(function(k){
        if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];
      });
      if (parsed.style && formState.styleAuto){
        f.elements.style.value = parsed.style; paintFormPhoto();
      }
      toast("Label read: " + [parsed.producer, parsed.name, parsed.vintage].filter(Boolean).join(" ") + ".");
      return runFormLookup();
    }).catch(function(){""",
"""  openPhotoChooser("Scan a bottle", function(d, ocr){
    openForm(null, {photo:d, list:"cellar"});
    var seq = formState.lookupSeq;
    paintFormPulled("Reading the label…");
    readLabelText(ocr || d).then(function(result){
      return handleFormLabelRead(result, seq);
    }).catch(function(){""")

# --- 12. Shop scan: OCR copy, fragment picker, re-read bug fix.
rep("""var shopPhoto = null;""",
"""var shopPhoto = null;
var shopOcrPhoto = null;""")
rep("""function setShopPhoto(d){
  shopPhoto = d;""",
"""function setShopPhoto(d, ocr){
  shopPhoto = d;
  shopOcrPhoto = ocr || d;""")
rep("""  readLabelText(d).then(function(result){
    if (seq !== shopSeq) return;
    var parsed = parseLabelText(result.text, result);
    shopParsed = parsed;
    paintShop();
    applyOcrText(result.text, true);
    if (!labelReadPlausible(parsed, result)){
      paintShopPulled("The label didn't read clearly — tap the right lines above to set the name and producer, then tap Look it up.");
      return;
    }""",
"""  readLabelText(ocr || d).then(function(result){
    if (seq !== shopSeq) return;
    var parsed = parseLabelText(result.text, result);
    shopParsed = parsed;
    paintShop();
    applyOcrText(result.text, true);
    if (!labelReadPlausible(parsed, result)){
      var frag = labelFragmentIdentity(parsed);
      if (frag){
        paintShopPulled("The label only read in part — I could make out: " +
          frag.fragmentLines.join(" · ") + ". Searching with that…");
        return findWineCandidates(frag).then(function(candidates){
          if (seq !== shopSeq) return null;
          if (!candidates.length){
            paintShopPulled("The label only read in part — I could make out: " +
              frag.fragmentLines.join(" · ") +
              ". No clear match found; tap the right lines above or type" +
              " the name and producer, then tap Look it up.");
            return null;
          }
          return showMatchPicker(candidates, frag).then(function(choice){
            if (seq !== shopSeq || !choice || choice === "manual"){
              paintShopPulled("No match chosen — tap the right lines above" +
                " or type the name and producer, then tap Look it up.");
              return null;
            }
            var sf = $("#shop-form");
            sf.elements.name.value = choice.name;
            if (choice.producer) sf.elements.producer.value = choice.producer;
            if (choice.vintage) sf.elements.vintage.value = choice.vintage;
            shopParsed.region = choice.region || shopParsed.region;
            shopParsed.country = choice.country || shopParsed.country;
            paintShop();
            return runShopLookup();
          });
        });
      }
      paintShopPulled("The label didn't read clearly — tap the right lines above to set the name and producer, then tap Look it up.");
      return;
    }""")
rep("""  readLabelText(shopPhoto).then(function(text){
    btn.disabled = false; btn.textContent = "Read label text";
    applyOcrText(text);""",
"""  readLabelText(shopOcrPhoto || shopPhoto).then(function(result){
    btn.disabled = false; btn.textContent = "Read label text";
    applyOcrText(result && result.text ? result.text : result);""")
rep("""function resetShop(){
  shopPhoto = null; shopParsed = {};""",
"""function resetShop(){
  shopPhoto = null; shopOcrPhoto = null; shopParsed = {};""")

open(path, "w").write(s)
print("patched", path)
