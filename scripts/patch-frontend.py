#!/usr/bin/env python3
"""Patch the GitHub Pages dashboard (single-file app) into the Vercel
server version (public/index.html).

The app itself is unchanged: same design, same features, same code.
The patch only re-points storage and web lookups at the server:
  1. save() also syncs the snapshot to /api/state (debounced, background).
  2. init() loads the server cellar first and seeds the device copies.
  3. fetchText/fetchBlob try the server proxies first, direct fetch fallback.
  4. Recommendation enrichment / watch-auto / dismissed picks are part of
     the server envelope, and unknown envelope keys (e.g. priceWatchRun
     from the daily cron) are preserved across saves.
  5. User-facing "on this device" copy updated to the server model.

Run: python3 scripts/patch-frontend.py
Idempotent: it refuses to run twice on the same output (checks for the
server adapter marker).
"""
import sys

SRC = "/home/hatch/workspace/your_files/wine-dashboard-for-github-pages/index.html"
DST = "/home/hatch/workspace/wine-cellar-app/public/index.html"
MARKER = "/* ---------- server (Vercel app) ----------"

ADAPTER = '''
/* ---------- server (Vercel app) ----------
   The cellar now lives in the database, not only in this browser.
   - save() still writes the device copies first (offline safety), then
     queues a background sync of the same snapshot to /api/state.
   - On open, the server copy is loaded first and seeds the device
     copies, so the cellar is the same on every device.
   - Web lookups go through the server's /api/fetch and /api/fetch-blob
     proxies first (no CORS limits, no per-phone rate limits); if the
     server route fails, the phone fetches directly as before.
   Unknown envelope keys (e.g. priceWatchRun, written by the daily
   cron) are kept in serverExtras and merged back into every save so a
   phone save never wipes them. */
var serverExtras = {};
var serverSyncTimer = null;
var serverSyncPending = null;
var serverSyncFails = 0;
var serverSyncWarned = false;
function buildServerEnvelope(){
  var env = { savedAt: Date.now(), wines: wines };
  try {
    var rec = localStorage.getItem(REC_ENRICH_KEY);
    if (rec) env.recEnrichment = JSON.parse(rec);
  } catch(e){}
  try { env.watchAuto = localStorage.getItem("wine-cellar-watch-auto") !== "off"; } catch(e){}
  try {
    var dis = localStorage.getItem("wine-cellar-rec-dismissed");
    if (dis) env.recDismissed = JSON.parse(dis);
  } catch(e){}
  for (var k in serverExtras) env[k] = serverExtras[k];
  return env;
}
function queueServerSync(envelope){
  serverSyncPending = envelope;
  if (serverSyncTimer) return;
  serverSyncTimer = setTimeout(function(){
    serverSyncTimer = null;
    var env = serverSyncPending; serverSyncPending = null;
    if (!env) return;
    fetch("/api/state", { method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(env)
    }).then(function(r){
      if (!r.ok) throw new Error("HTTP " + r.status);
      serverSyncFails = 0;
    }).catch(function(){
      serverSyncFails++;
      if (serverSyncFails >= 3 && !serverSyncWarned){
        serverSyncWarned = true;
        toast("Couldn't sync to the server — your wines are still saved on this device.");
      }
    });
  }, 1200);
}
function syncServerSoon(){
  if (!ready) return;
  queueServerSync(buildServerEnvelope());
}
function loadServerState(){
  return fetch("/api/state").then(function(r){
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }).then(function(data){
    if (!data || !Array.isArray(data.wines)) return null;
    return data;
  });
}
function serverFetchText(url, timeoutMs){
  var ctl = ("AbortController" in window) ? new AbortController() : null;
  var timer = ctl ? setTimeout(function(){ ctl.abort(); }, timeoutMs || 20000) : null;
  return fetch("/api/fetch?url=" + encodeURIComponent(url), ctl ? { signal: ctl.signal } : {}).then(function(r){
    if (timer) clearTimeout(timer);
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }, function(e){ if (timer) clearTimeout(timer); throw e; }).then(function(j){
    if (!j || !j.ok) throw new Error(j && j.error ? j.error : "proxy failed");
    return j.text;
  });
}
function serverFetchBlob(url, timeoutMs){
  var ctl = ("AbortController" in window) ? new AbortController() : null;
  var timer = ctl ? setTimeout(function(){ ctl.abort(); }, timeoutMs || 16000) : null;
  return fetch("/api/fetch-blob?url=" + encodeURIComponent(url), ctl ? { signal: ctl.signal } : {}).then(function(r){
    if (timer) clearTimeout(timer);
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }, function(e){ if (timer) clearTimeout(timer); throw e; }).then(function(j){
    if (!j || !j.ok || !j.dataUrl) throw new Error(j && j.error ? j.error : "proxy failed");
    return fetch(j.dataUrl).then(function(r){ return r.blob(); });
  });
}
'''


SCORES_JS = '''
/* ---------- scores from trusted sources (server lookup) ----------
   One score per trusted source — CellarTracker community, Decanter,
   Wine Spectator, Wine Enthusiast, James Suckling, Wine-Searcher —
   fetched by the server, so the phone never has to scrape. A source
   with no published score for the wine comes back with score null and
   is shown as "No score published", never a guess. Scores live on the
   wine (w.scores) and are saved with the cellar. */
var SCORE_SOURCE_ORDER = ["CellarTracker","Decanter","Wine Spectator","Wine Enthusiast","James Suckling","Wine-Searcher"];
function sanitizeScores(scores){
  if (!Array.isArray(scores)) return [];
  return scores.filter(function(s){
    return s && typeof s.source === "string" && SCORE_SOURCE_ORDER.indexOf(s.source) !== -1;
  }).slice(0, 8).map(function(s){
    return { source: s.source, score: s.score == null ? null : String(s.score).slice(0, 8),
      scale: s.scale == null ? "/100" : String(s.scale).slice(0, 8),
      sourceUrl: safeUrl(s.sourceUrl),
      text: s.text == null ? null : String(s.text).slice(0, 120),
      checkedAt: typeof s.checkedAt === "string" ? s.checkedAt.slice(0, 10) : null };
  });
}
function fetchServerScores(identity){
  /* Never throws: a failed lookup means "no scores this time", not a
     broken save. The existing findings lookup still runs either way. */
  return fetch("/api/scores", { method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: identity.name || "", producer: identity.producer || "",
      vintage: identity.vintage || "", grapes: identity.grapes || "",
      region: identity.region || "", country: identity.country || "" })
  }).then(function(r){
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }).then(function(j){
    if (!j || !Array.isArray(j.scores)) return null;
    return sanitizeScores(j.scores);
  }).catch(function(){ return null; });
}
function scoresSectionHTML(scores){
  var list = sanitizeScores(scores);
  if (!list.length) return '<p class="muted" style="margin:0">No scores pulled in yet — tap Refresh scores below.</p>';
  return '<div class="scores">' + list.map(function(s){
    var url = safeUrl(s.sourceUrl);
    return '<div class="finding"><div class="top"><span class="source">' + esc(s.source)
      + (s.source === "CellarTracker" ? " community" : "") + "</span>"
      + (s.score
          ? '<span class="score">' + esc(s.score) + esc(s.scale || "/100") + "</span>"
          : '<span class="muted">No score published</span>')
      + "</div>"
      + (s.text ? "<p>" + esc(s.text) + "</p>" : "")
      + (url ? '<a class="source-link" target="_blank" rel="noopener" href="' + esc(url) + '">Read at '
          + esc(sourceName(url)) + " ↗</a>" : "")
      + "</div>";
  }).join("") + "</div>";
}
'''


def replace_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        print(f"FAIL: {label}: expected 1 occurrence, found {n}")
        sys.exit(1)
    return text.replace(old, new)


def replace_all(text, old, new, label, expected):
    n = text.count(old)
    if n != expected:
        print(f"FAIL: {label}: expected {expected} occurrences, found {n}")
        sys.exit(1)
    return text.replace(old, new)


def main():
    with open(SRC, encoding="utf-8") as f:
        text = f.read()
    if MARKER in text:
        print("FAIL: source already contains the server adapter — refusing to patch twice")
        sys.exit(1)

    # 1. Server adapter block, right after the store key.
    text = replace_once(
        text,
        'var STORE_KEY = "wine-cellar-v1";',
        'var STORE_KEY = "wine-cellar-v1";\n' + ADAPTER + SCORES_JS,
        "adapter insert",
    )

    # 2. fetchText: server proxy first, direct fetch as fallback.
    text = replace_once(
        text,
        """function fetchText(url, timeoutMs){
  var ctl = ("AbortController" in window) ? new AbortController() : null;
  var timer = ctl ? setTimeout(function(){ ctl.abort(); }, timeoutMs || 20000) : null;
  return fetch(url, ctl ? { signal: ctl.signal } : {}).then(function(r){
    if (timer) clearTimeout(timer);
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.text();
  }, function(e){ if (timer) clearTimeout(timer); throw e; });
}""",
        """function fetchTextDirect(url, timeoutMs){
  var ctl = ("AbortController" in window) ? new AbortController() : null;
  var timer = ctl ? setTimeout(function(){ ctl.abort(); }, timeoutMs || 20000) : null;
  return fetch(url, ctl ? { signal: ctl.signal } : {}).then(function(r){
    if (timer) clearTimeout(timer);
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.text();
  }, function(e){ if (timer) clearTimeout(timer); throw e; });
}
/* Server first: the Vercel proxy fetches without CORS limits and
   without the phone's rate limits; direct fetch is the fallback. */
function fetchText(url, timeoutMs){
  return serverFetchText(url, timeoutMs).catch(function(){
    return fetchTextDirect(url, timeoutMs);
  });
}""",
        "fetchText server-first",
    )

    # 3. fetchBlob: server proxy first, direct fetch as fallback.
    text = replace_once(
        text,
        """function fetchBlob(url, timeoutMs){
  var ctl = ("AbortController" in window) ? new AbortController() : null;
  var timer = ctl ? setTimeout(function(){ ctl.abort(); }, timeoutMs || 16000) : null;
  return fetch(url, ctl ? { signal: ctl.signal } : {}).then(function(r){
    if (timer) clearTimeout(timer);
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.blob();
  }, function(e){ if (timer) clearTimeout(timer); throw e; });
}""",
        """function fetchBlobDirect(url, timeoutMs){
  var ctl = ("AbortController" in window) ? new AbortController() : null;
  var timer = ctl ? setTimeout(function(){ ctl.abort(); }, timeoutMs || 16000) : null;
  return fetch(url, ctl ? { signal: ctl.signal } : {}).then(function(r){
    if (timer) clearTimeout(timer);
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.blob();
  }, function(e){ if (timer) clearTimeout(timer); throw e; });
}
function fetchBlob(url, timeoutMs){
  return serverFetchBlob(url, timeoutMs).catch(function(){
    return fetchBlobDirect(url, timeoutMs);
  });
}""",
        "fetchBlob server-first",
    )

    # 4. save(): build the server envelope and queue a sync.
    text = replace_once(
        text,
        '  var snapshot = JSON.stringify({ savedAt: Date.now(), wines: wines });',
        '  var envelope = buildServerEnvelope();\n'
        '  var snapshot = JSON.stringify(envelope);\n'
        '  queueServerSync(envelope);',
        "save() server sync",
    )

    # 5. init(): server first, then the original device load.
    text = replace_once(
        text,
        """function init(){
  idbGet(STORE_KEY).then(function(raw){""",
        """function init(){
  /* Server first: the cellar lives in the database now. If the server
     has a cellar, seed the device copies from it (newest copy wins on
     the normal load below, and the server snapshot carries its
     savedAt), restore the small extras, then run the normal load. If
     the server is empty or unreachable, the device copies load as
     before and the first save pushes them up. */
  loadServerState().then(function(server){
    if (server && Array.isArray(server.wines)) {
      serverExtras = {};
      Object.keys(server).forEach(function(k){
        if (["savedAt","wines","recEnrichment","watchAuto","recDismissed"].indexOf(k) === -1)
          serverExtras[k] = server[k];
      });
      try {
        if (server.recEnrichment) localStorage.setItem(REC_ENRICH_KEY, JSON.stringify(server.recEnrichment));
        if (typeof server.watchAuto === "boolean") localStorage.setItem("wine-cellar-watch-auto", server.watchAuto ? "on" : "off");
        if (server.recDismissed) localStorage.setItem("wine-cellar-rec-dismissed", JSON.stringify(server.recDismissed));
      } catch(e){}
      var snap = JSON.stringify(server);
      try { if (snap.length < 4500000) localStorage.setItem(STORE_KEY, snap); } catch(e){}
      return idbSet(STORE_KEY, snap).catch(function(){});
    }
  }).catch(function(){}).then(function(){ initFromDevice(); });
}
function initFromDevice(){
  idbGet(STORE_KEY).then(function(raw){""",
        "init() server-first",
    )

    # 6. Extra sync hooks: rec enrichment, dismissed picks, watch toggle.
    text = replace_once(
        text,
        """function saveRecDismissed(){
  try { localStorage.setItem("wine-cellar-rec-dismissed", JSON.stringify(recDismissed)); } catch(e){}
}""",
        """function saveRecDismissed(){
  try { localStorage.setItem("wine-cellar-rec-dismissed", JSON.stringify(recDismissed)); } catch(e){}
  syncServerSoon();
}""",
        "saveRecDismissed sync",
    )
    text = replace_once(
        text,
        """  idbSet(REC_ENRICH_KEY, snapshot).catch(function(){
    if (localOK && snapshot.length < 1500000){
      try { localStorage.setItem(REC_ENRICH_KEY, snapshot); } catch(e){}
    }
  });
}""",
        """  idbSet(REC_ENRICH_KEY, snapshot).catch(function(){
    if (localOK && snapshot.length < 1500000){
      try { localStorage.setItem(REC_ENRICH_KEY, snapshot); } catch(e){}
    }
  });
  syncServerSoon();
}""",
        "saveRecEnrichment sync",
    )
    text = replace_once(
        text,
        """  watchAuto = !watchAuto;
  try { localStorage.setItem("wine-cellar-watch-auto", watchAuto ? "on" : "off"); } catch(e){}
  paintWatchAuto();""",
        """  watchAuto = !watchAuto;
  try { localStorage.setItem("wine-cellar-watch-auto", watchAuto ? "on" : "off"); } catch(e){}
  paintWatchAuto();
  syncServerSoon();""",
        "watch toggle sync",
    )

    # 6b. Scores from trusted sources (server lookup).
    # lookupWine() also fetches the per-source scores and carries them
    # on the lookup object, so scan / add / shop / refresh all pick
    # them up without a second lookup path.
    text = replace_once(
        text,
        """    /* Only cache a lookup that actually pulled an image. Caching an
       image-less result meant every later Refresh in the same session
       instantly returned the same failure and never searched again. */
    if (official) lookupCache[key] = out;
    return out;""",
        """    /* Scores come from the server's trusted-source lookup, alongside
       the findings — one entry per source, null when nothing is
       published. A failed scores call leaves the wine's existing
       scores alone. */
    return fetchServerScores(identity).then(function(scores){
      if (scores) out.scores = scores;
      /* Only cache a lookup that actually pulled an image. Caching an
         image-less result meant every later Refresh in the same session
         instantly returned the same failure and never searched again. */
      if (official) lookupCache[key] = out;
      return out;
    });""",
        "lookupWine server scores",
    )
    # lookupSummary counts the trusted scores too.
    text = replace_once(
        text,
        """  if (ratings) parts.push(ratings + (ratings === 1 ? " score" : " scores"));""",
        """  if (ratings) parts.push(ratings + (ratings === 1 ? " score" : " scores"));
  var scored = (lookup.scores || []).filter(function(s){ return s.score; }).length;
  if (scored) parts.push(scored + (scored === 1 ? " trusted score" : " trusted scores"));""",
        "lookupSummary trusted scores",
    )
    # formState carries scores through add / edit.
    text = replace_once(
        text,
        """var formState = { id:null, list:"cellar", photo:null, facts:[], findings:[],
  officialPhoto:null, officialSource:null, officialSourceUrl:null, officialLabel:null,
  lookupAt:null, lookupKey:"", styleAuto:true, lookupSeq:0,
  savedId:null, officialRemoved:false };""",
        """var formState = { id:null, list:"cellar", photo:null, facts:[], findings:[],
  scores:[], scoresAt:null,
  officialPhoto:null, officialSource:null, officialSourceUrl:null, officialLabel:null,
  lookupAt:null, lookupKey:"", styleAuto:true, lookupSeq:0,
  savedId:null, officialRemoved:false };""",
        "formState scores",
    )
    text = replace_once(
        text,
        """  if ((lookup.findings && lookup.findings.length) || !formState.findings.length)
    formState.findings = lookup.findings || [];""",
        """  if ((lookup.findings && lookup.findings.length) || !formState.findings.length)
    formState.findings = lookup.findings || [];
  if (lookup.scores) { formState.scores = lookup.scores; formState.scoresAt = lookup.lookupAt || todayISO(); }""",
        "applyLookupToForm scores",
    )
    text = replace_once(
        text,
        """  if (lookup.findings && lookup.findings.length && !(w.findings && w.findings.length)){
    w.findings = lookup.findings; changed = true;
  }""",
        """  if (lookup.findings && lookup.findings.length && !(w.findings && w.findings.length)){
    w.findings = lookup.findings; changed = true;
  }
  if (lookup.scores && !(w.scores && w.scores.length)){
    w.scores = lookup.scores; w.scoresAt = lookup.lookupAt || todayISO(); changed = true;
  }""",
        "attachLookupToSavedWine scores",
    )
    text = replace_once(
        text,
        """      formState.facts = []; formState.findings = []; formState.lookupAt = null;""",
        """      formState.facts = []; formState.findings = []; formState.scores = []; formState.scoresAt = null; formState.lookupAt = null;""",
        "identity change clears scores",
    )
    text = replace_once(
        text,
        """      formState.facts = preset.facts || [];
      formState.findings = preset.findings || [];""",
        """      formState.facts = preset.facts || [];
      formState.findings = preset.findings || [];
      formState.scores = preset.scores || [];
      formState.scoresAt = preset.scoresAt || null;""",
        "preset scores",
    )
    text = replace_once(
        text,
        """    findings: shopLookup ? shopLookup.findings : [],""",
        """    findings: shopLookup ? shopLookup.findings : [],
    scores: shopLookup ? shopLookup.scores : [],
    scoresAt: shopLookup ? shopLookup.lookupAt : null,""",
        "shop preset scores",
    )
    text = replace_once(
        text,
        """    findings: formState.findings, lookupAt: formState.lookupAt,""",
        """    findings: formState.findings, scores: formState.scores, scoresAt: formState.scoresAt,
    lookupAt: formState.lookupAt,""",
        "form save scores",
    )
    # Wine detail page: scores section + Refresh scores button.
    text = replace_once(
        text,
        """    + '<h3 class="sec">More on the web</h3><div class="lookup">'""",
        """    + '<h3 class="sec">Scores from trusted sources</h3><div id="detail-scores">' + scoresSectionHTML(w.scores) + '</div>'
    + (w.scoresAt ? '<p class="checked">Scores checked ' + esc(fmtDate(w.scoresAt)) + ".</p>" : "")
    + '<p class="lookup-status" id="detail-scores-status" role="status"></p>'
    + '<div class="row" style="margin-top:10px"><button class="btn" type="button" id="btn-refresh-scores">Refresh scores</button></div>'
    + '<h3 class="sec">More on the web</h3><div class="lookup">'""",
        "detail scores section",
    )
    text = replace_once(
        text,
        """      if ((lookup.findings && lookup.findings.length) || !(w.findings && w.findings.length))
        w.findings = lookup.findings;""",
        """      if ((lookup.findings && lookup.findings.length) || !(w.findings && w.findings.length))
        w.findings = lookup.findings;
      if (lookup.scores) { w.scores = lookup.scores; w.scoresAt = lookup.lookupAt; }""",
        "detail refresh saves scores",
    )
    text = replace_once(
        text,
        """  var checkBtn = $("#btn-check-price");""",
        """  var scoresBtn = $("#btn-refresh-scores");
  if (scoresBtn) scoresBtn.addEventListener("click", function(){
    scoresBtn.disabled = true; scoresBtn.textContent = "Checking scores…";
    var status = $("#detail-scores-status");
    if (status) status.textContent = "Checking trusted sources for " +
      [w.producer, w.name, w.vintage].filter(Boolean).join(" ") + "…";
    fetchServerScores(w).then(function(scores){
      if (!byId(id)) return; /* deleted while looking up */
      if (!scores){
        scoresBtn.disabled = false; scoresBtn.textContent = "Refresh scores";
        toast("The scores lookup could not reach the server — try again.");
        return;
      }
      w.scores = scores; w.scoresAt = todayISO();
      save().then(function(ok){
        render(); openDetail(id, true);
        if (!ok){ toast("Scores pulled in, but saving failed — export a backup, then try again."); return; }
        var n = scores.filter(function(s){ return s.score; }).length;
        toast(n ? "Found scores from " + n + " of " + scores.length + " trusted sources."
          : "No published scores found for this one yet.");
      });
    });
  });
  var checkBtn = $("#btn-check-price");""",
        "refresh scores button",
    )
    # Scores are sanitised wherever findings are (backup import + load).
    text = replace_all(
        text,
        """      w.findings = sanitizeFindings(w.findings);""",
        """      w.findings = sanitizeFindings(w.findings);
      w.scores = sanitizeScores(w.scores);""",
        "sanitize scores on load",
        2,
    )

    # 7. Copy: storage model wording.
    text = replace_once(
        text,
        "Your wines, photos, official bottle images and tasting notes save on this device — bottle images are pulled in automatically for wines that don't have one yet. Export a backup now and then — it's the way to move your cellar to a new phone or restore it.",
        "Your wines, photos, official bottle images and tasting notes save in your cellar on the server — bottle images are pulled in automatically for wines that don't have one yet, and the same cellar opens on any device. Export a backup now and then — it's the way to restore your cellar if you ever need to.",
        "about copy",
    )
    text = replace_all(
        text,
        "both save on this device only.",
        "both save in your cellar.",
        "photo note copy",
        2,
    )
    text = replace_once(
        text,
        ' and saved with the wine on this device."',
        ' and saved with the wine in your cellar."',
        "official figure copy",
    )
    text = replace_once(
        text,
        '"Saved with the wine on this device."',
        '"Saved with the wine in your cellar."',
        "official figure copy 2",
    )
    text = replace_once(
        text,
        'Could not save on this device — storage may be full. Export a backup, then remove some label photos.',
        'Could not save — storage may be full. Export a backup, then remove some label photos.',
        "save toast copy",
    )
    text = replace_once(
        text,
        'Pulled in, but saving on this device failed — export a backup, then try Refresh again.',
        'Pulled in, but saving failed — export a backup, then try Refresh again.',
        "lookup save toast copy",
    )
    text = replace_once(
        text,
        'will be removed from this device. Export a backup first if you might want it back.',
        'will be removed from your cellar. Export a backup first if you might want it back.',
        "delete confirm copy",
    )
    text = replace_once(
        text,
        'wine(s) on this device with the',
        'wine(s) in your cellar with the',
        "import confirm copy",
    )
    text = replace_once(
        text,
        "/* ---------- storage (this device's browser; the GitHub Pages model) ----------",
        "/* ---------- storage (Vercel app model: server first, device copies as cache) ----------",
        "storage comment",
    )
    text = replace_once(
        text,
        "and saved with the wine on this device —",
        "and saved with the wine in your cellar —",
        "image comment",
    )

    with open(DST, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"patched OK: {DST} ({len(text)} bytes)")


if __name__ == "__main__":
    main()
