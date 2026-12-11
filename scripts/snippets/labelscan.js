/*@@PREP@@*/
/* Otsu threshold: the grey level that best separates dark print from
   light paper. A fixed contrast stretch washes out light-coloured
   print (gold/brown small caps, blue ink on white); binarising at
   Otsu's level keeps it. Pure array math, so it is unit-testable. */
function otsuThreshold(grey, len){
  var hist = new Array(256).fill(0);
  for (var i = 0; i < len; i++) hist[grey[i]]++;
  var total = len, sum = 0;
  for (var t = 0; t < 256; t++) sum += t * hist[t];
  var w0 = 0, sum0 = 0, best = -1, thr = 127;
  for (var t2 = 0; t2 < 256; t2++){
    w0 += hist[t2];
    if (!w0) continue;
    var w1 = total - w0;
    if (!w1) break;
    sum0 += t2 * hist[t2];
    var m0 = sum0 / w0, m1 = (sum - sum0) / w1;
    var between = w0 * w1 * (m0 - m1) * (m0 - m1);
    if (between > best){ best = between; thr = t2; }
  }
  return thr;
}
/* OCR prep: upscale, greyscale and boost contrast, so small print on a
   label survives. `crop` is [x0, x1] (horizontal band, as the wine-list
   reader uses) or [x0, x1, y0, y1] (full rectangle). `mode` is "std"
   (contrast stretch, the old behaviour) or "otsu" (binarise at Otsu's
   threshold — keeps light-coloured print the stretch would wash out).
   Returns a data URL, or the original photo when the canvas step fails. */
function prepOcrImage(img, crop, mode){
  try {
    var sx = 0, sy = 0, sw = img.naturalWidth || img.width, sh = img.naturalHeight || img.height;
    if (crop){
      sx = Math.floor(sw * crop[0]); sw = Math.floor(sw * (crop[1] - crop[0]));
      if (crop.length >= 4){
        sy = Math.floor(sh * crop[2]); sh = Math.floor(sh * (crop[3] - crop[2]));
      }
    }
    if (!sw || !sh) return null;
    /* Aim for ~1400px wide: enough pixels for small print. */
    var scale = Math.max(1, 1400 / sw);
    var c = document.createElement("canvas");
    c.width = Math.round(sw * scale); c.height = Math.round(sh * scale);
    var ctx = c.getContext("2d");
    ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, c.width, c.height);
    ctx.drawImage(img, sx, sy, sw, sh, 0, 0, c.width, c.height);
    var data = ctx.getImageData(0, 0, c.width, c.height), d = data.data;
    var grey = new Uint8Array(c.width * c.height);
    for (var i = 0, j = 0; i < d.length; i += 4, j++){
      grey[j] = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
    }
    if (mode === "otsu"){
      var thr = otsuThreshold(grey, grey.length);
      for (var k = 0; k < grey.length; k++) grey[k] = grey[k] > thr ? 255 : 0;
    } else {
      /* Contrast stretch around mid-grey: darkens print, whitens paper. */
      for (var k2 = 0; k2 < grey.length; k2++)
        grey[k2] = Math.max(0, Math.min(255, (grey[k2] - 128) * 1.6 + 128));
    }
    for (var m = 0, n = 0; m < d.length; m += 4, n++){
      d[m] = d[m + 1] = d[m + 2] = grey[n];
    }
    ctx.putImageData(data, 0, 0);
    return c.toDataURL("image/png");
  } catch(e){ return null; }
}
/*@@DETAILED@@*/
/* Same as ocrWithTesseract, but keeps each word with its confidence —
   the label reader scores passes and gates the lookup on it. The
   wine-list reader keeps using ocrWithTesseract (plain text). */
function ocrWithTesseractDetailed(src, psm){
  return loadTesseract().then(function(T){
    return T.recognize(src, "eng", {
      tessedit_pageseg_mode: String(psm || 6),
      preserve_interword_spaces: "1"
    });
  }).then(function(r){
    var words = (r.data.words || []).map(function(w){
      return { text: w.text || "", confidence: +w.confidence || 0 };
    });
    return { text: r.data.text || "", words: words };
  });
}
/*@@MULTIPASS@@*/
/* A token counts as a real word when it is at least 3 letters and has
   a vowel — so "rr", "AE", "10f2" and "«" never count, while "Safari",
   "Prima", "Frascati" and "Malbec" do. */
function ocrWordIsReal(t){
  var letters = String(t || "").replace(/[^A-Za-zÀ-ÿ]/g, "");
  return letters.length >= 3 && /[aeiouà-ÿ]/i.test(letters);
}
/* Score one OCR pass: confident real words, plus a bonus for words the
   cellar already knows (grapes, regions, countries, DOC markers).
   A pass full of fragments scores near zero; a pass that read the
   label's name, grape and region scores high. */
function scoreOcrPass(res){
  var words = res.words || [], score = 0, real = 0, high = 0, confSum = 0;
  words.forEach(function(w){
    var conf = +w.confidence || 0;
    if (conf < 30 || !ocrWordIsReal(w.text)) return;
    real++;
    confSum += conf;
    score += conf;
    if (conf >= 60){ high++; score += 10; }
  });
  var text = res.text || "", vocab = 0;
  var g = grapesInText(text); if (g.length) vocab += g.length;
  if (regionInText(text)) vocab += 2;
  if (countryInText(text)) vocab += 1;
  if (/\b(doc|docg|igt|igp|aoc|aop|denominazione|appellation|controllata|garantita|estate|reserva|reserve|vineyard|chateau|domaine)\b/i.test(fold(text))) vocab += 2;
  score += vocab * 25;
  return { score: score, realWords: real, highConfWords: high, vocab: vocab,
    avgConf: real ? Math.round(confSum / real) : 0 };
}
/* Read a label in several passes and keep the best-scoring one.
   Pass 1: whole photo, contrast stretch, PSM 6 (a uniform block of
   text — the old behaviour). Pass 2: whole photo, Otsu-thresholded,
   PSM 6 (keeps light-coloured print). Pass 3, only when the best so
   far is weak: the middle band of the photo (where the bottle and its
   label sit, not the phone's status bar or the shop's shelves),
   PSM 11 (sparse text — suits a label with an illustration in the
   middle). A strong read (five confident real words, wine vocabulary,
   high mean confidence) stops the later passes, so a clean label
   costs one pass, not three. Resolves {text, confidence,
   highConfWords, realWords, words}; confidence is the mean confidence
   of the real words in the winning pass. */
function readLabelMultiPass(img, photo){
  var best = null;
  function consider(res){
    if (!res) return null;
    var s = scoreOcrPass(res);
    if (!best || s.score > best.score.score) best = { res: res, score: s };
    return s;
  }
  function pass(prep, psm){
    if (!prep) return Promise.resolve(null);
    return ocrWithTesseractDetailed(prep, psm).then(consider).catch(function(){ return null; });
  }
  function finish(){
    var res = best ? best.res : { text: "", words: [] };
    var s = best ? best.score : { score: 0, realWords: 0, highConfWords: 0, vocab: 0, avgConf: 0 };
    var real = (res.words || []).filter(function(w){
      return (+w.confidence || 0) >= 30 && ocrWordIsReal(w.text);
    });
    var avg = real.length
      ? Math.round(real.reduce(function(a, w){ return a + (+w.confidence || 0); }, 0) / real.length)
      : 0;
    return { text: res.text, confidence: avg,
      highConfWords: s.highConfWords, realWords: s.realWords, words: res.words || [] };
  }
  var std = prepOcrImage(img, null) || photo;
  function isStrong(s){
    return s && s.realWords >= 5 && s.vocab >= 2 && s.avgConf >= 75;
  }
  return pass(std, 6).then(function(){
    if (isStrong(best ? best.score : null)) return null; /* clean label: one pass is enough */
    var otsu = prepOcrImage(img, null, "otsu") || photo;
    return pass(otsu, 6);
  }).then(function(){
    var s = best ? best.score : null;
    /* Only skip the band-crop pass on a genuinely strong read — five
       confident real words, wine vocabulary, high mean confidence.
       A merely passable read (four words, one vocabulary hit) still
       earns the third pass: on the Prima Luna label that pass is
       worth far more than the first two. */
    if (isStrong(s)) return null;
    var band = prepOcrImage(img, [0.15, 0.85, 0.20, 0.95]) || photo;
    return pass(band, 11);
  }).then(finish);
}
/*@@READLABEL@@*/
function readLabelText(photo, opts){
  opts = opts || {};
  return new Promise(function(resolve, reject){
    var img = new Image();
    img.onload = function(){
      if ("TextDetector" in window && !opts.list){
        new window.TextDetector().detect(img).then(function(blocks){
          /* TextDetector returns blocks in no useful order: sort top to
             bottom, left to right, so a list does not interleave. */
          blocks.sort(function(a, b){
            var ay = a.boundingBox.y, by = b.boundingBox.y;
            if (Math.abs(ay - by) > 12) return ay - by;
            return a.boundingBox.x - b.boundingBox.x;
          });
          /* No word confidences from TextDetector: the plausibility
             gate falls back to the text-only checks. */
          resolve({ text: blocks.map(function(b){ return b.rawValue; }).join("\n"),
            confidence: null, highConfWords: null, realWords: null, words: [] });
        }).catch(function(){ viaTesseract(); });
      } else viaTesseract();
    };
    img.onerror = function(){ reject(new Error("photo unreadable")); };
    img.src = photo;
    function viaTesseract(){
      if (!opts.list){
        readLabelMultiPass(img, photo).then(resolve).catch(reject);
        return;
      }
      /* Wine lists are two columns. OCR-ing the whole page at once makes
         Tesseract read across the columns and jumble the lines — the
         exact failure on Craig's list. Read each half on its own
         (with a small overlap so nothing is lost at the fold), left
         column first, then right. */
      var left = prepOcrImage(img, [0, 0.54]) || photo;
      var right = prepOcrImage(img, [0.46, 1]) || photo;
      ocrWithTesseract(left, 6).then(function(lt){
        return ocrWithTesseract(right, 6).then(function(rt){
          return lt + "\n" + rt;
        });
      }).then(resolve).catch(function(){
        ocrWithTesseract(photo, 6).then(resolve).catch(reject);
      });
    }
  });
}
/*@@PARSE@@*/
/* Lines that describe the wine but never name it — small print, DOC
   phrases, legal text. They are evidence for region/country, never
   name or producer candidates. */
var LABEL_DESCRIPTOR = /\b(contains|sulphites|sulfites|alcohol|vol|bottled by|imported by|product of|wine of|www\.|750|75cl|drink responsibly|pregnancy|denominazione|appellation|origine controllata|controllata|mis en bouteille|estate bottled|wine maker|winemaker)\b/i;
var LABEL_JUNK_PREFIX = /^[«»"''""„‚‹›\(\)\[\]\{\}<>\\\/|•·\-–—:;,\.]+/;
var LABEL_JUNK_SUFFIX = /[«»"''""„‚‹›\(\)\[\]\{\}<>\\\/|•·\-–—:;,\.]+$/;
var LABEL_SMALL_OK = /^(st|doc|docg|igt|igp|aoc|aop|vdqs?|nv|sa|pty|ltd|est)$/i;
/* Two-letter words that really occur on labels ("di", "de", "St");
   anything else that short ("Ri", "Ed") is an OCR fragment. */
var LABEL_TWO_LETTER = /^(di|de|da|do|la|le|les|du|des|au|aux|el|en|y|e|et|ou|un|une|st|mt|jr|sr|ii|iii|iv|vi|nv|doc|aoc|igp|igt)$/i;
/* Strip OCR junk from one line: stray punctuation at the ends, and
   tokens that cannot be words (no vowel, a single letter, pure
   digits/symbols). "« Safari" becomes "Safari"; "rr", "AE" and
   "10f2" vanish; "di", "de" and "St" survive. */
function cleanLabelLine(s){
  var out = String(s || "").replace(LABEL_JUNK_PREFIX, "").replace(LABEL_JUNK_SUFFIX, "");
  return out.split(/\s+/).filter(function(tok){
    var letters = tok.replace(/[^A-Za-zÀ-ÿ]/g, "");
    if (!letters.length) return false;
    if (letters.length === 1) return false;
    if (letters.length === 2 && !LABEL_TWO_LETTER.test(letters)) return false;
    if (!/[aeiouà-ÿ]/i.test(letters) && !LABEL_SMALL_OK.test(letters)) return false;
    return true;
  }).join(" ");
}
/* How much a cleaned line looks like a name or producer: real words,
   wine vocabulary, and all-caps (labels print names in capitals).
   "PRIMA LUNA" scores 6; "Safari" scores 2; "FRASCATI" scores 4. */
function labelLineScore(line){
  var words = String(line || "").split(/\s+/).filter(Boolean);
  var score = 0;
  words.forEach(function(w){ if (ocrWordIsReal(w)) score += 2; });
  var g = grapesInText(line); if (g.length) score += 3 * g.length;
  if (regionInText(line)) score += 3;
  if (countryInText(line)) score += 3;
  if (/\b(doc|docg|igt|igp|aoc|aop|denominazione|appellation|controllata|garantita)\b/.test(fold(line))) score += 3;
  var letters = line.replace(/[^A-Za-zÀ-ÿ]/g, "");
  var upper = letters.replace(/[^A-ZÀ-Þ]/g, "").length;
  if (letters.length >= 3 && upper / letters.length > 0.8) score += 2;
  return score;
}
/* Is this read good enough to fill the form and search the web with?
   The name must be made of real words and score like a name, the
   name + producer together must hold at least two real words, and —
   when word confidences exist — the read must be confident overall
   with at least two high-confidence real words. A fragmentary read
   ("rr Ri Zine") fails every one of these; "Prima Luna / Frascati"
   passes them all. */
function labelReadPlausible(parsed, meta){
  if (!parsed || !parsed.name) return false;
  var nameWords = String(parsed.name).split(/\s+/).filter(ocrWordIsReal);
  if (!nameWords.length) return false;
  var prodWords = String(parsed.producer || "").split(/\s+/).filter(ocrWordIsReal);
  if (nameWords.length + prodWords.length < 2) return false;
  if ((parsed.nameScore || 0) < 4) return false;
  if (meta && typeof meta.confidence === "number"){
    if (meta.confidence < 55) return false;
    if ((meta.highConfWords || 0) < 2) return false;
  }
  return true;
}
/* Turn label text into wine fields. Only what the label actually shows:
   name, producer, vintage, and any grape, region, country or style printed
   on it. The web lookup fills the rest. `meta` is the multi-pass result
   ({confidence, highConfWords, words}); without it the text-only checks
   still apply. */
function parseLabelText(text, meta){
  var raw = String(text||"");
  var lines = raw.split(/\n+/).map(function(s){
    return cleanText(s.replace(/[|•·]/g," "));
  }).filter(function(s){
    return s.length > 1 && /[A-Za-zÀ-ÿ]/.test(s) &&
      (s.replace(/[^A-Za-zÀ-ÿ]/g,"").length / Math.max(1,s.length)) > 0.45;
  });
  var seen = {}, uniq = [];
  lines.forEach(function(l){ var k = fold(l); if (!seen[k]){ seen[k]=1; uniq.push(l); } });
  lines = uniq.slice(0, 12);

  var vintage = "";
  var years = raw.match(/\b(19|20)\d{2}\b/g) || [];
  for (var i=0;i<years.length;i++){
    var y = +years[i];
    if (y >= 1950 && y <= new Date().getFullYear() + 1){ vintage = years[i]; break; }
  }
  var grapes = grapesInText(raw);
  var regionHit = regionInText(raw);
  var country = null;
  var prodOf = raw.match(/(?:product|wine|produce) of\s+([A-Za-zÀ-ÿ ]{3,30})/i);
  if (prodOf) country = countryInText(prodOf[1]);
  if (!country && regionHit) country = regionHit.country;
  if (!country) country = countryInText(raw);

  var f = fold(raw), style = null;
  if (/\b(rose|rosado|rosato)\b/.test(f)) style = "Rosé";
  else if (/\b(sparkling|champagne|prosecco|cava|cremant|franciacorta)\b/.test(f)) style = "Sparkling";
  else if (/\b(port|sherry|madeira|marsala)\b/.test(f)) style = "Fortified";
  else if (/\b(white wine|blanc|blanco|bianco)\b/.test(f)) style = "White";
  else if (/\b(red wine|rouge|tinto|rosso)\b/.test(f)) style = "Red";
  else if (grapes.length === 1) style = grapeStyle(grapes[0]);

  var junk = /\b(contains|sulphites|sulfites|alcohol|vol|bottled by|imported by|product of|wine of|www\.|750|75cl|drink responsibly|pregnancy)\b/i;
  /* Clean each line and score it; lines with no real words are OCR
     fragments, not label text. When word confidences exist, a line
     whose every word was read with low confidence is dropped too —
     that is what removes hallucinations like "SROSCATI" (confidence
     0) while keeping the label's real print. Descriptor lines stay as
     evidence for region/country (extracted above from the raw text)
     but never become the name or producer. */
  var wordConf = null;
  if (meta && meta.words && meta.words.length){
    wordConf = {};
    meta.words.forEach(function(w){
      var k = fold(w.text);
      if (k && (wordConf[k] == null || (+w.confidence || 0) > wordConf[k]))
        wordConf[k] = +w.confidence || 0;
    });
  }
  var scored = lines.map(function(l){
    return { line: cleanLabelLine(l), raw: l };
  }).filter(function(o){ return o.line.length > 1; })
  .map(function(o){
    o.score = labelLineScore(o.line);
    return o;
  }).filter(function(o){ return o.score >= 2; })
  .filter(function(o){
    if (!wordConf) return true;
    var toks = o.line.split(/\s+/).map(function(t){ return fold(t); }).filter(Boolean);
    var matched = toks.filter(function(t){ return wordConf[t] != null; });
    if (!matched.length) return true;
    return matched.some(function(t){ return wordConf[t] >= 50; });
  })
  /* A line that is just a fragment of a fuller line ("LUN" inside
     "PRIMA LUNA") is a partial re-read of the same print, not a
     second field — keep the fuller line. */
  .filter(function(o, i, arr){
    return !arr.some(function(p, j){
      return j !== i && p.line.length > o.line.length &&
        fold(p.line).indexOf(fold(o.line)) !== -1;
    });
  });
  var meaningful = scored.filter(function(o){
    var l = o.line;
    if (junk.test(l)) return false;
    if (LABEL_DESCRIPTOR.test(l)) return false;
    if (vintage && fold(l) === vintage) return false;
    if (/^\d+(\.\d+)?\s*%$/.test(l)) return false;
    return true;
  }).map(function(o, idx){
    var out = o.line;
    if (vintage) out = out.replace(new RegExp("\\b"+vintage+"\\b"), " ");
    if (regionHit && idx > 0 && fold(out) !== fold(regionHit.region)){
      var stripped = out.replace(
        new RegExp(regionHit.region.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"), "i"), " ");
      if (cleanText(stripped).split(" ").length >= 2) out = stripped;
    }
    return { line: cleanText(out.replace(/\s*[-–—,]\s*$/,"")), raw: o.raw, score: o.score };
  }).filter(function(o){ return o.line.length > 1; });

  /* A leading line that is OCR junk — stray punctuation in front of
     it, or a fragment — is skipped when a stronger line follows.
     This is what let the neck-capsule misread "« Safari" become the
     producer while "PRIMA LUNA" sat two lines below it. A genuine
     one-word producer ("Bouchard") is never skipped: its line has no
     junk in front of it. */
  var cands = meaningful.slice();
  while (cands.length > 1){
    var first = cands[0];
    var bestLater = 0;
    for (var ci = 1; ci < cands.length; ci++)
      bestLater = Math.max(bestLater, cands[ci].score);
    var junky = LABEL_JUNK_PREFIX.test(first.raw) || first.score < 2;
    if (junky && bestLater >= 5 && first.score < bestLater) cands.shift();
    else break;
  }

  var producer = "", name = "", nameLines = [];
  var estateWords = /^(chateau|domaine|bodegas?|vina|quinta|tenuta|cantina|weingut|mas|clos|castello|fattoria|podere)\b/;
  if (cands.length){
    if (estateWords.test(fold(cands[0].line))){
      producer = cands[0].line;
      nameLines = cands.slice(1, 3);
    } else if (cands.length > 1){
      producer = cands[0].line;
      nameLines = cands.slice(1, 4);
    } else {
      nameLines = [cands[0]];
    }
    /* A line that is only the region or country ("ACONCAGUA VALLEY",
       "CHILE") is not part of the name — unless it is the only name
       line left. FRASCATI is both the region and the wine's name, so
       dropping it would leave the wine nameless. */
    var nameObjs = nameLines.filter(function(o){
      if (regionHit && fold(o.line) === fold(regionHit.region)) return false;
      if (country && fold(o.line) === fold(country)) return false;
      return true;
    });
    if (nameObjs.length) nameLines = nameObjs;
    name = nameLines.map(function(o){ return o.line; }).join(" ") || cands[0].line;
    if (fold(name) === fold(producer)){ name = producer; nameLines = [cands[0]]; }
  }
  /* A one-word generic line ("WINE", "VIN") never belongs in the name. */
  var nameParts = name.split(/\s+/).filter(function(w){
    return !/^(wine|wines|vin|vino)$/i.test(w);
  });
  if (nameParts.length){ name = nameParts.join(" "); }
  var nameScore = 0;
  nameLines.forEach(function(o){ nameScore += o.score; });
  name = titleCase(name); producer = titleCase(producer);
  if (grapes.length && name && !grapes.some(function(g){ return hasPhrase(fold(name), g); })){
    /* The grape was printed on the label but not captured in the name lines. */
    if (lines.some(function(l){ return grapes.some(function(g){ return fold(l) === fold(g); }); }))
      name = cleanText(name + " " + grapes.join(" "));
  }
  return {
    name: name, producer: producer, vintage: vintage,
    region: regionHit ? regionHit.region : "", country: country || "",
    grapes: grapes.join(", "), style: style || "", nameScore: nameScore,
    lines: scored.map(function(o){ return o.line; })
  };
}
