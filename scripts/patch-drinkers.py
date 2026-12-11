#!/usr/bin/env python3
"""Apply the "What drinkers say" section to public/index.html.

Shown on a wine's page only when every trusted critic score came back
"No score published": community & customer reviews from the server
(/api/drinkers) — retailer customer reviews, CellarTracker community
notes and, best-effort only, Vivino ratings from search snippets.
One tap on Refresh scores refreshes both critic scores and drinker
reviews; the auto-pull (scan / add by hand / Scan in the shop /
Refresh) picks them up too. Results save on the wine
(w.drinkerReviews / w.drinkerReviewsAt) and are sanitised on
load/import like scores. Notebook styling is untouched — the section
reuses the .finding card from the scores section.

Style: same as scripts/patch-notebook.py — idempotent, fail loudly on
a missing or ambiguous anchor, small exact replacements.

Usage: python3 scripts/patch-drinkers.py
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(BASE, "public", "index.html")
SNIP = os.path.join(BASE, "scripts", "snippets")


def fail(msg):
    raise SystemExit("patch-drinkers: " + msg)


def read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def replace_once(s, old, new, label):
    n = s.count(old)
    if n == 0:
        fail("anchor not found: " + label)
    if n > 1:
        fail("anchor not unique (%d): %s" % (n, label))
    return s.replace(old, new, 1)


def replace_all(s, old, new, label, expected=None):
    n = s.count(old)
    if n == 0:
        fail("anchor not found: " + label)
    if expected is not None and n != expected:
        fail("anchor count %d, expected %d: %s" % (n, expected, label))
    return s.replace(old, new)


def main():
    s = read(HTML)
    if "drinkersSectionHTML" in s:
        print("patch-drinkers: already applied")
        return 0
    css = read(os.path.join(SNIP, "drinkers.css")).rstrip("\n")
    js = read(os.path.join(SNIP, "drinkers.js")).rstrip("\n")

    # --- drinkers CSS last in the style block ---
    s = replace_once(s, "</style>", css + "\n</style>", "style block end")

    # --- drinkers JS helpers right after the scores block ---
    s = replace_once(s,
        "var $ = function(s, r){ return (r||document).querySelector(s); };",
        js + "\nvar $ = function(s, r){ return (r||document).querySelector(s); };",
        "drinkers js insert")

    # --- auto-pull: fetch drinker reviews alongside the scores ---
    s = replace_once(s,
        "    return fetchServerScores(identity).then(function(scores){\n"
        "      if (scores) out.scores = scores;",
        "    return Promise.all([fetchServerScores(identity), fetchServerDrinkers(identity)]).then(function(res){\n"
        "      var scores = res[0], drinkers = res[1];\n"
        "      if (scores) out.scores = scores;\n"
        "      if (drinkers) out.drinkerReviews = drinkers;",
        "lookupWine drinkers fetch")

    # --- lookup summary counts drinker reviews ---
    s = replace_once(s,
        '  if (scored) parts.push(scored + (scored === 1 ? " trusted score" : " trusted scores"));',
        '  if (scored) parts.push(scored + (scored === 1 ? " trusted score" : " trusted scores"));\n'
        '  var drinkers = (lookup.drinkerReviews || []).length;\n'
        '  if (drinkers) parts.push(drinkers + (drinkers === 1 ? " drinker review" : " drinker reviews"));',
        "lookup summary drinkers")

    # --- formState carries drinker reviews through add / edit ---
    s = replace_once(s,
        "  scores:[], scoresAt:null,",
        "  scores:[], scoresAt:null,\n  drinkerReviews:[], drinkerReviewsAt:null,",
        "formState drinkers")

    # --- form lookup carries them from the lookup object ---
    s = replace_once(s,
        "  if (lookup.scores) { formState.scores = lookup.scores; formState.scoresAt = lookup.lookupAt || todayISO(); }",
        "  if (lookup.scores) { formState.scores = lookup.scores; formState.scoresAt = lookup.lookupAt || todayISO(); }\n"
        "  if (lookup.drinkerReviews) { formState.drinkerReviews = lookup.drinkerReviews; formState.drinkerReviewsAt = lookup.lookupAt || todayISO(); }",
        "form lookup drinkers")

    # --- late lookup (finishes after saving) attaches them too ---
    s = replace_once(s,
        "  if (lookup.scores && !(w.scores && w.scores.length)){\n"
        "    w.scores = lookup.scores; w.scoresAt = lookup.lookupAt || todayISO(); changed = true;\n"
        "  }",
        "  if (lookup.scores && !(w.scores && w.scores.length)){\n"
        "    w.scores = lookup.scores; w.scoresAt = lookup.lookupAt || todayISO(); changed = true;\n"
        "  }\n"
        "  if (lookup.drinkerReviews && !(w.drinkerReviews && w.drinkerReviews.length)){\n"
        "    w.drinkerReviews = lookup.drinkerReviews; w.drinkerReviewsAt = lookup.lookupAt || todayISO(); changed = true;\n"
        "  }",
        "late lookup drinkers")

    # --- form reset clears them ---
    s = replace_once(s,
        "      formState.facts = []; formState.findings = []; formState.scores = []; formState.scoresAt = null; formState.lookupAt = null;",
        "      formState.facts = []; formState.findings = []; formState.scores = []; formState.scoresAt = null; formState.drinkerReviews = []; formState.drinkerReviewsAt = null; formState.lookupAt = null;",
        "form reset drinkers")

    # --- shop preset carries them into the add form ---
    s = replace_once(s,
        "      formState.scores = preset.scores || [];\n"
        "      formState.scoresAt = preset.scoresAt || null;",
        "      formState.scores = preset.scores || [];\n"
        "      formState.scoresAt = preset.scoresAt || null;\n"
        "      formState.drinkerReviews = preset.drinkerReviews || [];\n"
        "      formState.drinkerReviewsAt = preset.drinkerReviewsAt || null;",
        "shop preset drinkers")

    # --- add / edit submit saves them on the wine ---
    s = replace_once(s,
        "    findings: formState.findings, scores: formState.scores, scoresAt: formState.scoresAt,",
        "    findings: formState.findings, scores: formState.scores, scoresAt: formState.scoresAt,\n"
        "    drinkerReviews: formState.drinkerReviews, drinkerReviewsAt: formState.drinkerReviewsAt,",
        "form submit drinkers")

    # --- Scan in the shop carries them into the add form ---
    s = replace_once(s,
        "    scores: shopLookup ? shopLookup.scores : [],\n"
        "    scoresAt: shopLookup ? shopLookup.lookupAt : null,",
        "    scores: shopLookup ? shopLookup.scores : [],\n"
        "    scoresAt: shopLookup ? shopLookup.lookupAt : null,\n"
        "    drinkerReviews: shopLookup ? shopLookup.drinkerReviews : [],\n"
        "    drinkerReviewsAt: shopLookup ? shopLookup.lookupAt : null,",
        "shop add drinkers")

    # --- detail page: the section sits right under the scores ---
    s = replace_once(s,
        "    + '<h3 class=\"sec\">Scores from trusted sources</h3><div id=\"detail-scores\">' + scoresSectionHTML(w.scores) + '</div>'\n"
        "    + (w.scoresAt ? '<p class=\"checked\">Scores checked ' + esc(fmtDate(w.scoresAt)) + \".</p>\" : \"\")",
        "    + '<h3 class=\"sec\">Scores from trusted sources</h3><div id=\"detail-scores\">' + scoresSectionHTML(w.scores) + '</div>'\n"
        "    + (w.scoresAt ? '<p class=\"checked\">Scores checked ' + esc(fmtDate(w.scoresAt)) + \".</p>\" : \"\")\n"
        "    + drinkersSectionHTML(w)",
        "detail drinkers section")

    # --- detail Refresh also carries drinker reviews ---
    s = replace_once(s,
        "      if (lookup.scores) { w.scores = lookup.scores; w.scoresAt = lookup.lookupAt; }",
        "      if (lookup.scores) { w.scores = lookup.scores; w.scoresAt = lookup.lookupAt; }\n"
        "      if (lookup.drinkerReviews) { w.drinkerReviews = lookup.drinkerReviews; w.drinkerReviewsAt = lookup.lookupAt; }",
        "detail refresh drinkers")

    # --- Refresh scores now refreshes both scores and drinker reviews ---
    s = replace_once(s,
        '    if (status) status.textContent = "Checking trusted sources for " +',
        '    if (status) status.textContent = "Checking trusted sources and drinker reviews for " +',
        "scores status text")
    s = replace_once(s,
        "    fetchServerScores(w).then(function(scores){\n"
        "      if (!byId(id)) return; /* deleted while looking up */\n"
        "      if (!scores){\n"
        "        scoresBtn.disabled = false; scoresBtn.textContent = \"Refresh scores\";\n"
        "        toast(\"The scores lookup could not reach the server — try again.\");\n"
        "        return;\n"
        "      }\n"
        "      w.scores = scores; w.scoresAt = todayISO();\n"
        "      save().then(function(ok){\n"
        "        render(); openDetail(id, true);\n"
        "        if (!ok){ toast(\"Scores pulled in, but saving failed — export a backup, then try again.\"); return; }\n"
        "        var n = scores.filter(function(s){ return s.score; }).length;\n"
        "        toast(n ? \"Found scores from \" + n + \" of \" + scores.length + \" trusted sources.\"\n"
        "          : \"No published scores found for this one yet.\");\n"
        "      });\n"
        "    });",
        "    Promise.all([fetchServerScores(w), fetchServerDrinkers(w)]).then(function(res){\n"
        "      var scores = res[0], drinkers = res[1];\n"
        "      if (!byId(id)) return; /* deleted while looking up */\n"
        "      if (!scores && !drinkers){\n"
        "        scoresBtn.disabled = false; scoresBtn.textContent = \"Refresh scores\";\n"
        "        toast(\"The lookup could not reach the server — try again.\");\n"
        "        return;\n"
        "      }\n"
        "      if (scores){ w.scores = scores; w.scoresAt = todayISO(); }\n"
        "      if (drinkers){ w.drinkerReviews = drinkers; w.drinkerReviewsAt = todayISO(); }\n"
        "      save().then(function(ok){\n"
        "        render(); openDetail(id, true);\n"
        "        if (!ok){ toast(\"Pulled in, but saving failed — export a backup, then try again.\"); return; }\n"
        "        var n = scores ? scores.filter(function(s){ return s.score; }).length : 0;\n"
        "        var m = drinkers ? drinkers.length : 0;\n"
        "        toast(n ? \"Found scores from \" + n + \" of \" + scores.length + \" trusted sources.\"\n"
        "          + (m ? \" Plus \" + m + \" drinker review\" + (m === 1 ? \"\" : \"s\") + \".\" : \"\")\n"
        "          : (m ? \"No published scores, but found \" + m + \" drinker review\" + (m === 1 ? \"\" : \"s\") + \".\"\n"
        "          : \"No published scores found for this one yet.\"));\n"
        "      });\n"
        "    });",
        "refresh scores handler")

    # --- sanitise drinker reviews on load/import (both loops) ---
    s = replace_all(s,
        "      w.scores = sanitizeScores(w.scores);\n",
        "      w.scores = sanitizeScores(w.scores);\n"
        "      w.drinkerReviews = sanitizeDrinkerReviews(w.drinkerReviews);\n",
        "drinker sanitizers", expected=2)

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(s)
    print("patch-drinkers: applied to public/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
