/* ---------- smarter search: match picker, ranking, fuzzy, aliases,
   deletion tombstones (14 Dec 2026, Craig's picks 1,2,3,4,7,8) ----------
   Identifying a wine used to be silent: the app searched the web and
   quietly took the best result, so a wrong producer or a substituted
   vintage could slip in. Now, when a single wine is being identified
   for adding/editing (manual Auto-fill, label scan, barcode), the top
   candidate wines are ranked and shown in a match picker and Craig
   taps the right one — one extra tap, far fewer wrong details. The
   picker does not interrupt Scan in the shop, the wine-list scanner,
   recommendations or the tonight picker, and picking from the
   search-as-you-type suggestions skips it (he has already chosen).
   Ranking searches several phrasings (producer+name+vintage,
   name+region, accent-folded) and scores producer/name/vintage match,
   flagging a candidate whose vintage differs or is unconfirmed
   instead of substituting silently. Fuzzy token matching (edit
   distance) means shorthand and misread labels still match, and when
   Craig corrects a producer/name after a lookup the correction is
   remembered as an alias, synced in the cellar envelope and applied
   to future searches. Deleting a wine records a tombstone
   (id + deletedAt, pruned after 90 days) in the same envelope;
   merge-on-load respects tombstones so a deleted wine cannot
   reappear from another device's older copy, while the union-merge
   rescue for non-deleted wines is unchanged. Search itself now goes
   through the server's cached /api/search first (see
   lib/search-cache.ts for TTLs), falling back to the direct
   DuckDuckGo/Brave route if the server search fails. */

var cellarTombstones = []; /* [{id, deletedAt}] */
var cellarAliases = [];    /* [{from, fromProducer, fromName, producer, name, at}] */
var TOMBSTONE_KEEP_MS = 90 * 24 * 60 * 60 * 1000;

function sanitizeTombstones(list){
  if (!Array.isArray(list)) return [];
  var cutoff = Date.now() - TOMBSTONE_KEEP_MS, byId = {};
  list.forEach(function(t){
    if (!t || t.id == null || t.id === "") return;
    var at = +t.deletedAt || 0;
    if (!at || at < cutoff) return;
    if (!byId[t.id] || byId[t.id] < at) byId[t.id] = at;
  });
  return Object.keys(byId).map(function(id){
    return { id: id, deletedAt: byId[id] };
  }).slice(-500);
}
function recordTombstone(id){
  if (id == null || id === "") return;
  cellarTombstones = sanitizeTombstones(
    cellarTombstones.concat([{ id: id, deletedAt: Date.now() }]));
}
function sanitizeAliases(list){
  if (!Array.isArray(list)) return [];
  return list.filter(function(a){
    return a && typeof a.from === "string" && a.from &&
      typeof a.name === "string" && a.name;
  }).slice(-100).map(function(a){
    return { from: a.from.slice(0, 160),
      fromProducer: String(a.fromProducer || "").slice(0, 80),
      fromName: String(a.fromName || "").slice(0, 120),
      producer: String(a.producer || "").slice(0, 80),
      name: String(a.name).slice(0, 120),
      at: +a.at || 0 };
  });
}
function aliasKey(producer, name){
  return fold([producer || "", name || ""].join(" "));
}
function learnAlias(fromIdentity, toIdentity){
  if (!fromIdentity || !toIdentity || !toIdentity.name) return false;
  var from = aliasKey(fromIdentity.producer, fromIdentity.name);
  var to = aliasKey(toIdentity.producer, toIdentity.name);
  if (!from || from === to) return false;
  cellarAliases = sanitizeAliases(cellarAliases.filter(function(a){
    return a.from !== from;
  }).concat([{
    from: from,
    fromProducer: fromIdentity.producer || "",
    fromName: fromIdentity.name || "",
    producer: toIdentity.producer || "",
    name: toIdentity.name,
    at: Date.now()
  }]));
  return true;
}
/* A correction Craig made before (typed/scanned identity -> the wine he
   actually meant) is applied up front, so the search starts from the
   right producer and name. Returns a corrected copy, or the identity
   unchanged when no alias matches. */
function applyAlias(identity){
  if (!identity || !identity.name) return identity;
  var key = aliasKey(identity.producer, identity.name);
  var nameOnly = fold(identity.name);
  for (var i = 0; i < cellarAliases.length; i++){
    var a = cellarAliases[i];
    if (a.from === key ||
        (!identity.producer && fold(a.fromName) === nameOnly)){
      var out = {};
      for (var k in identity) out[k] = identity[k];
      out.producer = a.producer || identity.producer;
      out.name = a.name;
      out.aliasApplied = true;
      return out;
    }
  }
  return identity;
}
function learnAliasFromSave(data){
  if (formState.lookupIdentity &&
      learnAlias(formState.lookupIdentity, data)){
    /* The alias rides in the envelope save() is about to write. */
  }
}

/* ----- fuzzy matching ----- */
function editDistance(a, b){
  a = String(a || ""); b = String(b || "");
  if (a === b) return 0;
  if (!a.length) return b.length;
  if (!b.length) return a.length;
  var prev = [], cur = [], i, j;
  for (j = 0; j <= b.length; j++) prev[j] = j;
  for (i = 1; i <= a.length; i++){
    cur[0] = i;
    for (j = 1; j <= b.length; j++){
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1,
        prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    var tmp = prev; prev = cur; cur = tmp;
  }
  return prev[b.length];
}
function fuzzyTokenMatch(a, b){
  a = fold(a); b = fold(b);
  if (!a || !b) return false;
  if (a === b) return true;
  var shorter = Math.min(a.length, b.length);
  if (shorter < 4) return false;
  var allowed = shorter >= 8 ? 2 : 1;
  return Math.abs(a.length - b.length) <= allowed &&
    editDistance(a, b) <= allowed;
}
function fuzzyWordIn(hayFolded, token){
  var words = String(hayFolded || "").split(" ");
  for (var i = 0; i < words.length; i++)
    if (fuzzyTokenMatch(words[i], token)) return true;
  return false;
}
/* Fraction of wanted tokens present in the candidate text, exact or
   fuzzy. 1 = every token matched. */
function tokenMatchRatio(wantedTokens, candidateText){
  if (!wantedTokens.length) return 0;
  var hay = fold(candidateText);
  var hits = wantedTokens.filter(function(t){
    return hasPhrase(hay, t) || fuzzyWordIn(hay, t);
  }).length;
  return hits / wantedTokens.length;
}

/* ----- candidate ranking ----- */
function candidateQueries(identity){
  var base = [identity.producer, identity.name, identity.vintage]
    .filter(Boolean).join(" ");
  var queries = [base + " wine"];
  if (identity.region)
    queries.push([identity.name, identity.region, "wine"]
      .filter(Boolean).join(" "));
  var folded = fold(base);
  if (folded && folded !== base.toLowerCase())
    queries.push(folded + " wine");
  if (queries.length < 2)
    queries.push([identity.name, identity.vintage, "wine"]
      .filter(Boolean).join(" "));
  return queries.filter(function(q, i){ return queries.indexOf(q) === i; });
}
function candidateFromResult(r, identity){
  var qTokens = fold([identity.producer, identity.name].join(" "))
    .split(" ").filter(Boolean);
  var item = webSuggestionFromTitle(r.title, qTokens);
  if (!item) return null;
  var producer = item.producer, name = item.name;
  /* webSuggestionFromTitle only splits producers it knows from the
     catalogue; if the title starts with the producer Craig typed or
     scanned, split on that instead. */
  if (!producer && identity.producer){
    var titleWords = cleanText(r.title).split(/\s+[-–—|]\s+/)[0]
      .replace(/\b(19|20)\d{2}\b/g, " ").replace(/\s+/g, " ").trim();
    var pWords = identity.producer.split(" ").length;
    if (fold(titleWords).indexOf(fold(identity.producer) + " ") === 0){
      producer = identity.producer;
      name = titleWords.split(" ").slice(pWords).join(" ") || name;
    }
  }
  var hit = regionInText(r.title + " " + (r.snippet || ""));
  var where = hit ? { region: hit[0], country: hit[1] } : { region: "", country: "" };
  return {
    producer: producer, name: name, vintage: item.vintage || "",
    region: where.region, country: where.country,
    url: r.url || "", source: sourceName(r.url),
    title: r.title || "", snippet: r.snippet || "",
    photo: null, kind: "web"
  };
}
function scoreMatchCandidate(identity, cand){
  var text = [cand.producer, cand.name, cand.title].join(" ");
  var score = 0;
  var nameRatio = tokenMatchRatio(tokens(identity.name), text);
  score += nameRatio * 40;
  if (identity.producer){
    var producerRatio = tokenMatchRatio(tokens(identity.producer), text);
    score += producerRatio * 30;
    cand.producerMatch = producerRatio;
  }
  cand.nameMatch = nameRatio;
  cand.vintageFlag = "";
  if (identity.vintage){
    if (String(cand.vintage) === String(identity.vintage)){
      score += 25;
    } else if (cand.vintage){
      score -= 10;
      cand.vintageFlag = "Different vintage (" + cand.vintage +
        ") — you asked for " + identity.vintage;
    } else {
      cand.vintageFlag = "Vintage not confirmed — check it is the " +
        identity.vintage;
    }
  }
  if (identity.region && cand.region &&
      fold(cand.region) === fold(identity.region)) score += 10;
  if (cand.kind === "own" || cand.kind === "catalogue") score += 5;
  cand.score = Math.round(score);
  return cand;
}
function rankCandidates(identity, candidates){
  var seen = {}, out = [];
  (candidates || []).forEach(function(c){
    if (!c || !c.name) return;
    var key = aliasKey(c.producer, c.name) + "|" + (c.vintage || "");
    if (seen[key]) return;
    seen[key] = 1;
    scoreMatchCandidate(identity, c);
    if (c.score >= 25) out.push(c);
  });
  out.sort(function(a, b){ return b.score - a.score; });
  return out.slice(0, 5);
}
function instantCandidates(identity){
  var q = [identity.producer, identity.name].filter(Boolean).join(" ");
  return instantSuggestions(q).map(function(item){
    if (item.kind === "own"){
      var w = item.wine;
      return { producer: w.producer || "", name: w.name,
        vintage: w.vintage || "", region: w.region || "",
        country: w.country || "", grapes: w.grapes || "",
        style: w.style || "", url: "", source: "Already in your cellar",
        title: "", snippet: "", photo: safePhoto(w.photo) ||
          safePhoto(w.officialPhoto), kind: "own" };
    }
    var c = item.c;
    return { producer: c.producer, name: c.name, vintage: "",
      region: c.region || "", country: c.country || "",
      grapes: c.grapes || "", style: c.style || "", url: "",
      source: "Catalogue", title: "", snippet: "", photo: null,
      kind: "catalogue" };
  });
}
function findWineCandidates(identity){
  var queries = candidateQueries(identity);
  var collected = instantCandidates(identity);
  var chain = Promise.resolve();
  queries.forEach(function(query, idx){
    chain = chain.then(function(){
      /* Two phrasings are usually plenty; a third only runs when the
         first two found little. Server caching makes repeats cheap. */
      if (idx >= 2 && rankCandidates(identity, collected).length >= 3)
        return null;
      return searchWeb(query).then(function(results){
        (results || []).forEach(function(r){
          var c = candidateFromResult(r, identity);
          if (c) collected.push(c);
        });
      }).catch(function(){});
    });
  });
  return chain.then(function(){
    return rankCandidates(identity, collected);
  });
}
function candidateIsExact(identity, cand){
  return cand && aliasKey(cand.producer, cand.name) ===
      aliasKey(identity.producer, identity.name) &&
    (!identity.vintage || String(cand.vintage) === String(identity.vintage));
}

/* ----- match picker sheet ----- */
var matchPickerResolve = null;
function candidateMonogram(cand){
  var words = [cand.producer, cand.name].join(" ").split(" ")
    .filter(Boolean);
  return ((words[0] || "?")[0] + ((words[1] || "")[0] || ""))
    .toUpperCase();
}
function showMatchPicker(candidates, identity){
  return new Promise(function(resolve){
    matchPickerResolve = resolve;
    var list = $("#match-list");
    $("#match-sub").textContent = "For “" +
      [identity.producer, identity.name, identity.vintage]
        .filter(Boolean).join(" ") +
      "” — tap the bottle you mean, and its details pull in.";
    list.innerHTML = candidates.map(function(c, idx){
      var photo = safePhoto(c.photo);
      var meta = [c.producer, c.region, c.country]
        .filter(Boolean).join(" · ");
      return '<button type="button" class="match-row' +
        (idx === 0 ? " best" : "") + '" data-match="' + idx + '">'
        + (photo
            ? '<img class="match-thumb" src="' + photo + '" alt="" />'
            : '<span class="match-thumb mono" aria-hidden="true">' +
              esc(candidateMonogram(c)) + "</span>")
        + '<span class="match-main">'
        + '<span class="match-name">' +
          esc([c.vintage, c.name].filter(Boolean).join(" ")) + "</span>"
        + (meta ? '<span class="match-meta">' + esc(meta) + "</span>" : "")
        + (c.vintageFlag
            ? '<span class="match-flag">' + esc(c.vintageFlag) + "</span>"
            : "")
        + '<span class="match-src">' +
          esc(idx === 0 ? "Best match · " + c.source : c.source) +
          "</span>"
        + "</span></button>";
    }).join("");
    $$("[data-match]", list).forEach(function(btn){
      btn.addEventListener("click", function(){
        var choice = candidates[+btn.getAttribute("data-match")];
        closeOv("ov-match");
        finishMatchPicker(choice);
      });
    });
    openOv("ov-match");
  });
}
function finishMatchPicker(choice){
  if (!matchPickerResolve) return;
  var resolve = matchPickerResolve;
  matchPickerResolve = null;
  resolve(choice);
}
(function wireMatchPicker(){
  var ov = $("#ov-match");
  if (!ov) return;
  $("#match-none").addEventListener("click", function(){
    closeOv("ov-match");
    finishMatchPicker("manual");
  });
  ov.addEventListener("click", function(e){
    if (e.target === ov || e.target.closest("[data-close]"))
      finishMatchPicker("manual");
  });
})();

/* Identifying one wine for the add/edit form: apply any learned
   alias, rank candidates from several search phrasings, and — when
   there is a real choice — show the match picker instead of silently
   auto-picking. A single exact match goes straight through, so the
   common case costs no extra tap. opts.skipPicker is for flows where
   Craig has already chosen (search-as-you-type suggestions). */
function runFormLookup(force, opts){
  opts = opts || {};
  var identity = formIdentity();
  if (!identity.name){
    toast("Add the wine name first, then auto-fill.");
    $("#wine-form").elements.name.focus();
    return Promise.resolve(null);
  }
  var corrected = applyAlias(identity);
  if (corrected.aliasApplied){
    var f0 = $("#wine-form");
    f0.elements.name.value = corrected.name;
    if (corrected.producer) f0.elements.producer.value = corrected.producer;
    identity = formIdentity();
    paintFormPulled("Using your corrected name: " +
      [identity.producer, identity.name].filter(Boolean).join(" ") + ".");
  }
  formState.lookupIdentity = identity;
  if (opts.skipPicker) return runFormLookupDirect(force, identity);
  paintFormPulled("Finding the best matches for " +
    [identity.producer, identity.name, identity.vintage]
      .filter(Boolean).join(" ") + "…");
  return findWineCandidates(identity).then(function(candidates){
    if (!$("#ov-form").classList.contains("open")) return null;
    if (!candidates.length ||
        (candidates.length === 1 && candidateIsExact(identity, candidates[0])))
      return runFormLookupDirect(force, identity);
    return showMatchPicker(candidates, identity).then(function(choice){
      if (!$("#ov-form").classList.contains("open")) return null;
      if (!choice || choice === "manual"){
        paintFormPulled("No match chosen — the details above are yours " +
          "to fill in, or tap Auto-fill from the web to see the matches again.");
        $("#wine-form").elements.name.focus();
        return null;
      }
      var f = $("#wine-form");
      var chosen = {
        name: choice.name, producer: choice.producer || identity.producer,
        vintage: choice.vintage || identity.vintage,
        region: choice.region || identity.region,
        country: choice.country || identity.country,
        grapes: choice.grapes || identity.grapes,
        style: choice.style || identity.style
      };
      learnAlias(identity, chosen);
      f.elements.name.value = chosen.name;
      if (chosen.producer) f.elements.producer.value = chosen.producer;
      if (chosen.vintage) f.elements.vintage.value = chosen.vintage;
      if (chosen.region && !f.elements.region.value.trim())
        f.elements.region.value = chosen.region;
      if (chosen.country && !f.elements.country.value.trim())
        f.elements.country.value = chosen.country;
      if (chosen.grapes && !f.elements.grapes.value.trim())
        f.elements.grapes.value = chosen.grapes;
      formState.lookupIdentity = chosen;
      return runFormLookupDirect(force, chosen);
    });
  }).catch(function(){
    /* Candidate search failing must not block the normal lookup. */
    return runFormLookupDirect(force, identity);
  });
}
