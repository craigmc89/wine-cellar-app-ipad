#!/usr/bin/env python3
"""Design improvements, round 2, for public/index.html.

Seven items, all inside the warm tasting-notebook identity (linen
#F7F4EE, cream cards, burgundy #6E2133, Fraunces + Inter, no dark
mode, no gold gradients). No feature, field or behaviour is removed.

1. Bottle page hero: the detail sheet's top becomes a proper profile
   — big bottle photo, vintage as a large serif number, Craig's
   rating prominent with filled glasses. Same sheet, same open/close.
2. Catalogue photo treatment: every bottle photo (cards, hero,
   recommendations, timeline) sits on the same soft cream backdrop
   with a gentle shadow; photos are never cropped or distorted.
3. Stats visuals: the four stat numbers stay, and a small visuals
   block below them shows bottles by style as bars and the average
   rating as a gauge, computed from the real cellar. Honest with
   one bottle; hidden with an empty cellar.
4. Card quick actions: "Log a drink" (opens the existing log-a-drink
   form) and a wishlist toggle, on the card itself — no detail page.
   The toggle shares one function with the detail sheet's Move button
   (toggleWineList), so the logic lives in one place. In-flow
   buttons, so they lay out the same at iPad widths.
5. Journal timeline: each tasting is a diary entry — the date first
   in serif, then photo, name, rating (with glasses) and note.
   Same data, same month grouping.
6. Filled-glass ratings: wherever Craig's rating out of 10 shows on
   cards, in the journal, on the detail hero and in the detail
   Tastings list, it renders as ten small wine-glass glyphs filled
   to the rounded rating, with the number kept alongside. The
   existing rating badge/pill stays where it is.
7. Sort control: a select next to the search —
   Default (current order), Highest rated, Vintage newest/oldest,
   Price highest/lowest, Date added newest/oldest. Session-only;
   works with the search and filter chips because render() applies
   all three to the same list.

Ported from the phone app (phone commit c8e71d1) on 14 Dec 2026:
the snippets are copied verbatim. The phone app has a bottom tab
bar this app does not; none of the seven items depends on it (the
sort select sits next to the search either way, the hero tops the
detail sheet whether it is centred or docked as the iPad side
panel, and the card quick actions are in-flow buttons inside the
vertical iPad cards). The CSS is inserted before the iPad layout
block instead of last in the style block, so the tablet rules
still win ties.

Style: same as scripts/patch-chips.py — idempotent, fail loudly on
a missing or ambiguous anchor.

Usage: python3 scripts/patch-design2.py
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(BASE, "public", "index.html")
SNIP = os.path.join(BASE, "scripts", "snippets")
PUSH = os.path.join(BASE, "scripts", "push-to-github.py")
PATCHES = os.path.join(BASE, "PATCHES.md")
README = os.path.join(BASE, "README.md")

MARKER = "/* ---------- design improvements, round 2 ----------"

DOCS = """
## Design improvements, round 2 (`scripts/patch-design2.py`) — ported 14 Dec 2026

Ported from the phone app (phone commit `c8e71d1`); snippets
`scripts/snippets/design2.css` and `design2.js` copied verbatim,
applied by `scripts/patch-design2.py`; idempotent, fails loudly
on a missing or ambiguous anchor. Seven design items, notebook
identity kept throughout; no feature, field or behaviour removed.
The phone app's bottom tab bar is not part of this app and none of
the seven items depends on it.

- **Bottle page hero:** the detail sheet's top is a profile — big
  bottle photo (132px thumb), the vintage as a large serif number,
  Craig's rating prominent with filled glasses + number. On the
  iPad this tops the docked side panel; the sheet opens, switches
  and closes exactly as before. The "Vintage" and "Your rating"
  facts were dropped from the facts list because the hero shows
  them.
- **Catalogue photo treatment:** `.thumb` (cards, hero,
  recommendations, timeline) has one soft cream backdrop
  (#F7F4EE) with a gentle shadow and a 1px inset rule. Photos are
  never cropped or distorted. The iPad card thumbnail sizing
  (84px, 3:4) is in the iPad block, which still comes later and
  wins ties.
- **Stats visuals:** a `#stat-visuals` block under the four stat
  numbers, rendered by `renderStatVisuals()` from the real
  cellar: bottles in the cellar by style (Red / White / Rosé /
  Orange / Sparkling, plus Other when present) as small bars, and
  the average rating as a gauge with the tasting count. Honest
  with one bottle; hidden entirely with an empty cellar.
- **Card quick actions:** each card carries "Log a drink" (cellar
  wines with bottles left — opens the existing `openDrink` form)
  and a wishlist toggle ("Add to wishlist" / "Move to cellar").
  Both stop propagation so the card itself does not open, and the
  card's click/keydown handlers ignore events from the buttons.
  The toggle is `toggleWineList(w)`, shared with the detail
  sheet's Move button. In-flow buttons inside the card body, so
  they lay out inside the vertical iPad cards as they do in the
  phone rows.
- **Journal timeline:** each tasting entry leads with the date in
  serif (`.tl-date`, from `fmtDate`), then the photo, name,
  rating with glasses and note. Same data, same month grouping;
  the date left the `meta` line.
- **Filled-glass ratings:** `glassesHTML(rating)` renders ten
  small wine-glass SVGs, filled burgundy to the rounded rating,
  outline for the rest; the number stays alongside ("8/10"). Used
  on cards (a row under the meta), in journal entries, on the
  detail hero and in the detail Tastings list. The existing
  rating badge/pill is untouched.
- **Sort control:** a `<select id="sort-by">` next to the search —
  Default (current order: cellar, finished, wishlist; newest
  added first), Highest rated, Vintage newest / oldest, Price
  highest / lowest (current price, else price paid), Date added
  newest / oldest. Session-only (`var sortBy`); `sortWines(a, b)`
  replaces the old comparator in `render()`, so it composes with
  the search and filter chips (and therefore with the sidebar
  filters, which click those chips).
- iPad adaptation: the CSS is inserted before the iPad layout
  block rather than last in the style block, so the tablet rules
  still win ties at ≥768px. Sidebar, bottle grid and docked
  detail panel are untouched.
- Verification: see "Phone improvements port — verification" at
  the end of this file.
"""

README_BULLET = """
- **Design improvements, round 2:** bottle-page hero (big photo,
  large serif vintage, rating with filled glasses), catalogue photo
  treatment (one cream backdrop + gentle shadow on every bottle
  photo), stats visuals (bottles by style as bars, average rating
  as a gauge), card quick actions (log a drink / wishlist toggle
  without opening the detail page), tasting history as a journal,
  ratings as filled wine glasses with the number alongside, and a
  sort control (rating, vintage, price, date added) next to the
  search. Applied by `scripts/patch-design2.py`; see `PATCHES.md`.
"""

SORT_OPTIONS = """    <select id="sort-by" aria-label="Sort wines">
      <option value="default" selected>Default order</option>
      <option value="rating">Highest rated</option>
      <option value="vintage-desc">Vintage: newest</option>
      <option value="vintage-asc">Vintage: oldest</option>
      <option value="price-desc">Price: highest</option>
      <option value="price-asc">Price: lowest</option>
      <option value="added-desc">Date added: newest</option>
      <option value="added-asc">Date added: oldest</option>
    </select>"""


def fail(msg):
    raise SystemExit("patch-design2: " + msg)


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


def find_line(lines, needle, label):
    hits = [i for i, ln in enumerate(lines) if needle in ln]
    if not hits:
        fail("line anchor not found: " + label)
    if len(hits) > 1:
        fail("line anchor not unique (%d): %s" % (len(hits), label))
    return hits[0]


def main():
    s = read(HTML)
    if MARKER in s:
        print("patch-design2: already applied")
        return 0
    css = read(os.path.join(SNIP, "design2.css")).rstrip("\n")
    js = read(os.path.join(SNIP, "design2.js")).rstrip("\n")

    # --- 3. stats visuals container, between the stats and search ---
    lines = s.split("\n")
    search_i = find_line(lines, '<div class="search">', "search block")
    lines[search_i:search_i] = [
        '  <div class="stat-visuals" id="stat-visuals" aria-label="Cellar at a glance"></div>'
    ]
    # --- 7. sort select, inside the search row after the input ---
    input_i = find_line(lines, 'id="search"', "search input")
    lines[input_i + 1:input_i + 1] = SORT_OPTIONS.split("\n")
    s = "\n".join(lines)

    # --- 3. render the stat visuals next to the stat numbers ---
    s = replace_once(s,
        '  $("#st-wish").textContent = wines.filter(function(w){return w.list==="wishlist";}).length;',
        '  $("#st-wish").textContent = wines.filter(function(w){return w.list==="wishlist";}).length;\n'
        '  renderStatVisuals();',
        "stat visuals call")

    # --- 7. sort via the shared comparator ---
    s = replace_once(s,
        "  }).sort(function(a,b){\n"
        "    var rank = function(w){ return w.list===\"wishlist\" ? 2 : (isFinished(w) ? 1 : 0); };\n"
        "    return rank(a)-rank(b) || String(b.addedAt||\"\").localeCompare(String(a.addedAt||\"\"));\n"
        "  });",
        "  }).sort(sortWines);",
        "sort comparator")

    # --- 4+6. card: glasses row under the meta, quick actions ---
    s = replace_once(s,
        "    return '<div class=\"card\" role=\"button\" tabindex=\"0\" data-open=\"'+esc(w.id)+'\" aria-label=\"Open '+esc(w.name)+'\">'\n"
        "      + '<span class=\"thumb\">'+thumbHTML(w)+'</span>'\n"
        "      + '<span class=\"body\"><h3>'+styleDotHTML(w.style)+'<span class=\"vintage\">'+esc(w.vintage || \"\u2014\")+'</span>'+esc(w.name)+ratingHTML+'</h3>'\n"
        "      + '<span class=\"meta\">'+esc([w.producer, [w.region, w.country].filter(Boolean).join(\", \")].filter(Boolean).join(\" \u00b7 \"))+'</span></span></div>';",
        "    var canLog = w.list === \"cellar\" && (+w.qty || 0) > 0;\n"
        "    return '<div class=\"card\" role=\"button\" tabindex=\"0\" data-open=\"'+esc(w.id)+'\" aria-label=\"Open '+esc(w.name)+'\">'\n"
        "      + '<span class=\"thumb\">'+thumbHTML(w)+'</span>'\n"
        "      + '<span class=\"body\"><h3>'+styleDotHTML(w.style)+'<span class=\"vintage\">'+esc(w.vintage || \"\u2014\")+'</span>'+esc(w.name)+ratingHTML+'</h3>'\n"
        "      + '<span class=\"meta\">'+esc([w.producer, [w.region, w.country].filter(Boolean).join(\", \")].filter(Boolean).join(\" \u00b7 \"))+'</span>'\n"
        "      + (rating ? '<span class=\"glasses-row\">'+glassesHTML(rating)+'<span class=\"glasses-num\">'+rating+'/10</span></span>' : '')\n"
        "      + '<span class=\"card-qa\">'\n"
        "      + (canLog ? '<button type=\"button\" class=\"qa-btn qa-log\" data-qa-log=\"'+esc(w.id)+'\">Log a drink</button>' : '')\n"
        "      + '<button type=\"button\" class=\"qa-btn\" data-qa-wish=\"'+esc(w.id)+'\">'+(w.list===\"wishlist\" ? \"Move to cellar\" : \"Add to wishlist\")+'</button>'\n"
        "      + '</span></span></div>';",
        "card quick actions + glasses")

    # --- 4. card click/keydown ignore the quick-action buttons; wire them ---
    s = replace_once(s,
        "  $$(\"[data-open]\", grid).forEach(function(el){\n"
        "    el.addEventListener(\"click\", function(){ openDetail(el.getAttribute(\"data-open\")); });\n"
        "    el.addEventListener(\"keydown\", function(e){\n"
        "      if (e.key === \"Enter\" || e.key === \" \"){ e.preventDefault(); openDetail(el.getAttribute(\"data-open\")); }\n"
        "    });\n"
        "  });",
        "  $$(\"[data-open]\", grid).forEach(function(el){\n"
        "    el.addEventListener(\"click\", function(e){\n"
        "      if (e.target.closest && e.target.closest(\".card-qa\")) return;\n"
        "      openDetail(el.getAttribute(\"data-open\"));\n"
        "    });\n"
        "    el.addEventListener(\"keydown\", function(e){\n"
        "      if (e.target !== el) return;\n"
        "      if (e.key === \"Enter\" || e.key === \" \"){ e.preventDefault(); openDetail(el.getAttribute(\"data-open\")); }\n"
        "    });\n"
        "  });\n"
        "  /* Card quick actions: log a drink / wishlist toggle without\n"
        "     opening the detail page. stopPropagation keeps the card's\n"
        "     own click/keydown from firing as well. */\n"
        "  $$(\"[data-qa-log]\", grid).forEach(function(b){\n"
        "    b.addEventListener(\"click\", function(e){\n"
        "      e.stopPropagation();\n"
        "      var w = byId(b.getAttribute(\"data-qa-log\"));\n"
        "      if (w) openDrink(w);\n"
        "    });\n"
        "    b.addEventListener(\"keydown\", function(e){ e.stopPropagation(); });\n"
        "  });\n"
        "  $$(\"[data-qa-wish]\", grid).forEach(function(b){\n"
        "    b.addEventListener(\"click\", function(e){\n"
        "      e.stopPropagation();\n"
        "      var w = byId(b.getAttribute(\"data-qa-wish\"));\n"
        "      if (w) toggleWineList(w);\n"
        "    });\n"
        "    b.addEventListener(\"keydown\", function(e){ e.stopPropagation(); });\n"
        "  });",
        "quick-action wiring")

    # --- 1. hero: vintage + rating leave the facts list (the hero shows them) ---
    s = replace_once(s,
        "  if (w.vintage) facts.push([\"Vintage\", w.vintage]);\n",
        "",
        "vintage fact removal")
    s = replace_once(s,
        "  var wr = wineRating(w); if (wr) facts.push([\"Your rating\", \"\u2605 \" + wr + \"/10\"]);",
        "  var wr = wineRating(w);",
        "rating fact removal")

    # --- 1. detail-top becomes the hero ---
    s = replace_once(s,
        "  var html = '<div class=\"detail-top\"><span class=\"thumb\">'+thumbHTML(w)+'</span><div>'\n"
        "    + '<div class=\"badges\" style=\"margin:0;padding:0\">'\n"
        "    + (w.list===\"wishlist\" ? '<span class=\"badge wish\">Wishlist</span>'\n"
        "       : isFinished(w) ? '<span class=\"badge done\">Finished</span>'\n"
        "       : '<span class=\"badge qty\">'+(+w.qty||0)+' in cellar</span>')\n"
        "    + (w.style ? '<span class=\"badge\">'+esc(w.style)+'</span>' : '')\n"
        "    + '</div>'\n"
        "    + '<p class=\"muted\" style=\"margin:10px 0 0\">'+esc([w.producer,w.vintage].filter(Boolean).join(\" \u00b7 \"))+'</p>'\n"
        "    + '<p class=\"muted\" style=\"margin:2px 0 0\">'+esc([w.region,w.country].filter(Boolean).join(\", \"))+'</p>'",
        "  var html = '<div class=\"detail-hero\"><span class=\"thumb hero-thumb\">'+thumbHTML(w)+'</span><div class=\"hero-text\">'\n"
        "    + '<div class=\"badges\" style=\"margin:0;padding:0\">'\n"
        "    + (w.list===\"wishlist\" ? '<span class=\"badge wish\">Wishlist</span>'\n"
        "       : isFinished(w) ? '<span class=\"badge done\">Finished</span>'\n"
        "       : '<span class=\"badge qty\">'+(+w.qty||0)+' in cellar</span>')\n"
        "    + (w.style ? '<span class=\"badge\">'+esc(w.style)+'</span>' : '')\n"
        "    + '</div>'\n"
        "    + (w.vintage ? '<div class=\"hero-vintage\">'+esc(w.vintage)+'</div>' : '')\n"
        "    + (wr ? '<div class=\"hero-rating\">'+glassesHTML(wr)+'<span class=\"hero-rating-num\">'+wr+'/10</span></div>' : '')\n"
        "    + '<p class=\"muted\" style=\"margin:8px 0 0\">'+esc(w.producer || \"\")+'</p>'\n"
        "    + '<p class=\"muted\" style=\"margin:2px 0 0\">'+esc([w.region,w.country].filter(Boolean).join(\", \"))+'</p>'",
        "detail hero")

    # --- 6. glasses on the detail Tastings entries (number kept) ---
    s = replace_once(s,
        "      return '<div class=\"drink\"><div class=\"top\"><span>'+esc(fmtDate(d.date))+'</span>'\n"
        "        + (d.rating ? '<span class=\"score\">\u2605 '+d.rating+'/10</span>' : '') + '</div>'",
        "      return '<div class=\"drink\"><div class=\"top\"><span>'+esc(fmtDate(d.date))+'</span>'\n"
        "        + (d.rating ? '<span class=\"score\">'+glassesHTML(d.rating)+'<span>'+d.rating+'/10</span></span>' : '') + '</div>'",
        "detail tastings glasses")

    # --- 4. detail Move button shares the one toggle function ---
    s = replace_once(s,
        "  $(\"#btn-move\").addEventListener(\"click\", function(){\n"
        "    w.list = w.list===\"wishlist\" ? \"cellar\" : \"wishlist\";\n"
        "    if (w.list===\"cellar\" && (+w.qty||0)===0) w.qty = 1;\n"
        "    save(); render(); openDetail(id,true);\n"
        "    toast(w.list===\"cellar\" ? \"Moved to your cellar.\" : \"Moved to your wishlist.\");\n"
        "  });",
        "  $(\"#btn-move\").addEventListener(\"click\", function(){\n"
        "    toggleWineList(w); openDetail(id, true);\n"
        "  });",
        "detail move button")

    # --- 5. journal: date out of the meta, prominent at the top;
    #     glasses next to the rating badge ---
    s = replace_once(s,
        "    var meta = [fmtDate(d.date), [w.region, w.country].filter(Boolean).join(\", \"), w.grapes]\n"
        "      .filter(Boolean).join(\" \u00b7 \");",
        "    var meta = [[w.region, w.country].filter(Boolean).join(\", \"), w.grapes]\n"
        "      .filter(Boolean).join(\" \u00b7 \");",
        "timeline meta")
    s = replace_once(s,
        "      + '<span class=\"body\"><span class=\"badges\" style=\"margin:0;padding:0\">'\n"
        "      + (d.rating ? '<span class=\"badge score\">\u2605 ' + d.rating + '/10</span>'\n"
        "                  : '<span class=\"badge\">Not rated</span>')\n"
        "      + (w.style ? '<span class=\"badge\">' + esc(w.style) + '</span>' : '')\n"
        "      + '</span><h3>' + esc([w.producer, w.name, w.vintage].filter(Boolean).join(\" \")) + '</h3>'\n"
        "      + '<span class=\"meta\">' + esc(meta) + '</span>'",
        "      + '<span class=\"body\"><span class=\"tl-date\">' + esc(fmtDate(d.date) || \"Date not recorded\") + '</span>'\n"
        "      + '<span class=\"badges\" style=\"margin:0;padding:0\">'\n"
        "      + (d.rating ? '<span class=\"badge score\">\u2605 ' + d.rating + '/10</span>' + glassesHTML(d.rating)\n"
        "                  : '<span class=\"badge\">Not rated</span>')\n"
        "      + (w.style ? '<span class=\"badge\">' + esc(w.style) + '</span>' : '')\n"
        "      + '</span><h3>' + esc([w.producer, w.name, w.vintage].filter(Boolean).join(\" \")) + '</h3>'\n"
        "      + (meta ? '<span class=\"meta\">' + esc(meta) + '</span>' : '')",
        "journal entry")

    # --- design2 CSS before the iPad layout block ---
    # iPad port: the CSS goes BEFORE the iPad layout block, not last
    # in the style block, so the tablet rules (sidebar, grid, docked
    # detail panel) still win ties at >=768px. Relative order among
    # the ported blocks is unchanged (chips, then design2, then
    # tonight-chips, then re-add), so tonight-chips still wins over
    # chips.css exactly as on the phone.
    ipad_marker = "/* ---------- iPad layout (this app only) ----------"
    s = replace_once(s, ipad_marker, css + "\n\n" + ipad_marker,
                     "iPad CSS marker")

    # --- design2 JS helpers before render() ---
    s = replace_once(s, "/* ---------- render ---------- */",
                     js + "\n/* ---------- render ---------- */", "design2 js insert")

    # --- push script: new files go in the one-commit push ---
    push = read(PUSH)
    push = replace_once(push, '    "scripts/snippets/chips.css",\n',
        '    "scripts/snippets/chips.css",\n'
        '    "scripts/patch-design2.py",\n'
        '    "scripts/snippets/design2.css",\n'
        '    "scripts/snippets/design2.js",\n',
        "push FILES list")
    with open(PUSH, "w", encoding="utf-8") as f:
        f.write(push)
    print("patch-design2: updated scripts/push-to-github.py")

    # --- docs ---
    patches = read(PATCHES)
    if not patches.endswith("\n"):
        patches += "\n"
    with open(PATCHES, "w", encoding="utf-8") as f:
        f.write(patches + DOCS)
    print("patch-design2: updated PATCHES.md")
    readme = read(README)
    readme = replace_once(readme,
        "history chart on each wine's page.\n",
        "history chart on each wine's page.\n\n"
        "Ported from the phone app on 14 Dec 2026:\n"
        + README_BULLET.lstrip("\n"),
        "README bullet")
    with open(README, "w", encoding="utf-8") as f:
        f.write(readme)
    print("patch-design2: updated README.md")

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(s)
    print("patch-design2: applied to public/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
