#!/usr/bin/env python3
"""Apply the warm tasting notebook restyle to public/index.html.

Warm linen notebook look (no gold, no dark cellar, no heavy shadows):
palette #F7F4EE/#FFFDF9/#6E2133, Fraunces serif bottle names, Inter UI,
single-column wine rows (photo/monogram, vintage + name, producer ·
region, right-aligned rating + tiny style dot), a quick-log form with
grape/region/price/venue/count behind a "More details" disclosure, and
optional flavour chips + 1-5 steppers (acidity, tannin, body) on the
add/edit form and the log-a-drink form. No feature is removed: every
field, filter and behaviour stays, and the data that used to show on
wine cards is still reachable on the wine's own page.

Style: same as scripts/patch-premium.py — idempotent, fail loudly on
a missing or ambiguous anchor, and made of small exact replacements
plus line splices (for the row markup and the quick-log form, where
the original lines are reused verbatim inside the new structure).

Usage: python3 scripts/patch-notebook.py
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(BASE, "public", "index.html")
SNIP = os.path.join(BASE, "scripts", "snippets")


def fail(msg):
    raise SystemExit("patch-notebook: " + msg)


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


def find_line(lines, needle, label):
    hits = [i for i, line in enumerate(lines) if needle in line]
    if len(hits) != 1:
        fail("line anchor %s (%d hits): %s" % (label, len(hits), needle))
    return hits[0]


def stepper(scope, key, label):
    return ('<div class="stepper" data-scope="%s" data-key="%s">'
            '<span class="stepper-label">%s</span>'
            '<button type="button" data-step="-1" aria-label="Less %s">\u2212</button>'
            '<output>\u2013</output>'
            '<button type="button" data-step="1" aria-label="More %s">+</button></div>'
            % (scope, key, label, label.lower(), label.lower()))


def tasting_group(group_id, flavours_id, scope, indent):
    """Flavour chips + three 1-5 steppers. Rating picker only on the
    add/edit form (the drink form already has its own 1-10 picker)."""
    pad = " " * indent
    out = [pad + '<div class="taste-group" id="%s">' % group_id]
    if scope == "form":
        out.append(pad + '  <div class="f-label">Your rating (optional, out of 10)</div>')
        out.append(pad + '  <div class="rating-pick" id="form-rating-pick" role="group" '
                   'aria-label="Your rating out of 10"></div>')
    out.append(pad + '  <div class="f-label">Flavours (tap up to 8)</div>')
    out.append(pad + '  <div class="flavour-chips" id="%s"></div>' % flavours_id)
    out.append(pad + '  <div class="f-label">How does it feel? (1\u20135, optional)</div>')
    out.append(pad + '  <div class="steppers">')
    for key, label in (("acidity", "Acidity"), ("tannin", "Tannin"), ("body", "Body")):
        out.append(pad + "    " + stepper(scope, key, label))
    out.append(pad + "  </div>")
    out.append(pad + "</div>")
    return out


def main():
    s = read(HTML)
    if "Log the bottle on your table" in s:
        print("patch-notebook: already applied")
        return 0
    css = read(os.path.join(SNIP, "notebook.css")).rstrip("\n")
    js = read(os.path.join(SNIP, "notebook.js")).rstrip("\n")

    # --- head: light meta + Google Fonts (serif/sans fallbacks in CSS) ---
    s = replace_once(s,
        '<meta name="color-scheme" content="dark" />',
        '<meta name="color-scheme" content="light" />', "color-scheme meta")
    s = replace_once(s,
        '<meta name="theme-color" content="#171014" />',
        '<meta name="theme-color" content="#F7F4EE" />', "theme-color meta")
    s = replace_once(s,
        '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />',
        '<meta name="apple-mobile-web-app-status-bar-style" content="default" />',
        "status-bar meta")
    s = replace_once(s,
        '<meta name="apple-mobile-web-app-title" content="Wine Cellar" />',
        '<meta name="apple-mobile-web-app-title" content="Wine Cellar" />\n'
        '  <link rel="preconnect" href="https://fonts.googleapis.com" />\n'
        '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
        '  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600'
        '&amp;family=Inter:wght@400;500;600;700&amp;display=swap" rel="stylesheet" />',
        "font links")

    # --- notebook CSS last in the style block, so it wins ties ---
    s = replace_once(s, "</style>", css + "\n</style>", "style block end")

    # --- notebook JS helpers before render() ---
    s = replace_once(s, "/* ---------- render ---------- */",
                     js + "\n/* ---------- render ---------- */", "notebook js insert")

    # --- monogram instead of the bottle illustration when no photo ---
    s = replace_once(s, "  return bottleSVG(w.style);",
                     "  return monogramHTML(w);", "thumbHTML fallback")

    lines = s.split("\n")

    # --- wine log rows: four things only (photo/monogram, vintage + name,
    #     producer · region, right-aligned rating + style dot) ---
    start = find_line(lines, "grid.innerHTML = list.map(function(w){", "card block start")
    end = None
    for i in range(start + 1, len(lines)):
        if lines[i].strip() == '}).join("");':
            end = i
            break
    if end is None:
        fail("card block end not found")
    row = [
        '  grid.innerHTML = list.map(function(w){',
        '    var rating = wineRating(w);',
        '    var status = isFinished(w) ? "Finished" : (w.list === "wishlist" ? "Wishlist" : ((+w.qty||0) + " in cellar"));',
        '    var ratingHTML = rating',
        '      ? \'<span class="row-rating"><span class="rating-num">\'+rating+\'</span><span class="rating-of">/10</span><span class="row-status">\'+esc(status)+\'</span></span>\'',
        '      : \'<span class="row-rating"><span class="rating-none">\u2014</span><span class="row-status">\'+esc(status)+\'</span></span>\';',
        '    /* A div, not a <button>: Safari mishandles flex layout on button',
        '       elements, which can collapse the photo thumbnail on iPhone. */',
        '    return \'<div class="card" role="button" tabindex="0" data-open="\'+esc(w.id)+\'" aria-label="Open \'+esc(w.name)+\'">\'',
        '      + \'<span class="thumb">\'+thumbHTML(w)+\'</span>\'',
        '      + \'<span class="body"><h3>\'+styleDotHTML(w.style)+\'<span class="vintage">\'+esc(w.vintage || "\u2014")+\'</span>\'+esc(w.name)+ratingHTML+\'</h3>\'',
        '      + \'<span class="meta">\'+esc([w.producer, [w.region, w.country].filter(Boolean).join(", ")].filter(Boolean).join(" \u00b7 "))+\'</span></span></div>\';',
        '  }).join("");',
    ]
    lines[start:end + 1] = row
    s = "\n".join(lines)

    # --- empty state: "Log the bottle on your table" + one button ---
    s = replace_once(s,
        '      : ["Your cellar is empty","Scan a bottle or add one by hand to get started."];',
        '      : ["Log the bottle on your table","Scan a bottle or add one by hand \\u2014 it will live here with your tasting notes."];',
        "cellar empty message")
    s = replace_once(s,
        "    grid.innerHTML = '<div class=\"empty\"><h3>'+esc(msg[0])+'</h3><p>'+esc(msg[1])+'</p></div>';",
        "    var emptyBtn = (q || (filter !== \"all\" && filter !== \"cellar\")) ? \"\"\n"
        "      : '<div class=\"empty-cta\"><button class=\"btn primary\" id=\"empty-add\">Add a wine</button></div>';\n"
        "    grid.innerHTML = '<div class=\"empty\"><h3>'+esc(msg[0])+'</h3><p>'+esc(msg[1])+'</p>' + emptyBtn + '</div>';\n"
        "    var eb = $(\"#empty-add\"); if (eb) eb.addEventListener(\"click\", function(){ openForm(null); });",
        "empty state button")

    lines = s.split("\n")

    # --- quick-log form: name/producer/vintage + rating/flavours/steppers
    #     + notes up front; grape/region/price/venue/count behind "More
    #     details". The middle field lines are reused verbatim. ---
    start = find_line(lines, '<label class="f">Region<input name="region"',
                      "form fields start")
    notes_i = find_line(lines, 'Your notes<textarea name="notes"',
                        "form notes label")
    if lines[notes_i + 1].strip() != "</div>":
        fail("form fields close not where expected")
    middle = lines[start:notes_i]
    notes_line = lines[notes_i]
    form_block = [
        "      </div>",
    ] + tasting_group("form-tasting", "form-flavours", "form", 6) + [
        "      <div class=\"fields\">",
        notes_line,
        "      </div>",
        "      <details class=\"more-details\">",
        "        <summary>More details</summary>",
        "        <div class=\"fields\">",
    ] + middle + [
        "        </div>",
        "      </details>",
    ]
    lines[start:notes_i + 2] = form_block
    s = "\n".join(lines)

    # --- log-a-drink form: flavour chips + steppers before the notes ---
    s = replace_once(s,
        '        <label class="f span2">Tasting notes<textarea name="notes" placeholder="How was it? Would you buy it again?"></textarea></label>',
        "\n".join(tasting_group("drink-tasting", "drink-flavours", "drink", 8))
        + "\n"
        + '        <label class="f span2">Tasting notes<textarea name="notes" placeholder="How was it? Would you buy it again?"></textarea></label>',
        "drink tasting group")

    # --- openForm: reset tasting inputs, then load the wine's own ---
    s = replace_once(s,
        "    lookupSeq: formState.lookupSeq + 1, savedId: null, officialRemoved: false };",
        "    lookupSeq: formState.lookupSeq + 1, savedId: null, officialRemoved: false };\n"
        "  resetFormTasting();",
        "formState reset")
    s = replace_once(s,
        '    setFormList(wine.list || "cellar");',
        '    setFormList(wine.list || "cellar");\n'
        "    formTastingRating = sanitizeRating10(wine.rating) || 0;\n"
        "    formFlavours = sanitizeFlavours(wine.flavours);\n"
        "    formTasting = { acidity: sanitizeStep(wine.acidity), tannin: sanitizeStep(wine.tannin), body: sanitizeStep(wine.body) };\n"
        "    paintFormTasting();",
        "wine tasting load")

    # --- add/edit submit: save the wine-level tasting fields ---
    s = replace_once(s,
        "    list: formState.list, photo: formState.photo, facts: formState.facts,",
        "    list: formState.list, photo: formState.photo, facts: formState.facts,\n"
        "    rating: formTastingRating || null,\n"
        "    flavours: formFlavours.slice(),\n"
        "    acidity: formTasting.acidity || 0, tannin: formTasting.tannin || 0, body: formTasting.body || 0,",
        "wine submit tasting")

    # --- openDrink: reset the per-drink tasting inputs ---
    s = replace_once(s,
        '  var f = $("#drink-form"); f.reset(); f.elements.date.value = todayISO();',
        '  var f = $("#drink-form"); f.reset(); f.elements.date.value = todayISO();\n'
        "  resetDrinkTasting();",
        "drink form reset")

    # --- drink submit: save the per-drink tasting fields ---
    s = replace_once(s,
        "  w.drinks.push({ id: uid(), date: f.elements.date.value || todayISO(), rating: drinkRating, notes: f.elements.notes.value.trim() });",
        "  w.drinks.push({ id: uid(), date: f.elements.date.value || todayISO(), rating: drinkRating, notes: f.elements.notes.value.trim(),"
        " flavours: drinkFlavours.slice(), acidity: drinkTasting.acidity || 0, tannin: drinkTasting.tannin || 0, body: drinkTasting.body || 0 });",
        "drink submit tasting")

    # --- detail page: wine-level rating fallback + wine-level tasting ---
    s = replace_once(s,
        '  if (avg) facts.push(["Your rating", "★ " + (Math.round(avg*10)/10) + "/10"]);',
        '  var wr = wineRating(w); if (wr) facts.push(["Your rating", "★ " + wr + "/10"]);',
        "detail rating fact")
    s = replace_once(s,
        "  if (w.notes) html += '<h3 class=\"sec\">Your notes</h3><p style=\"white-space:pre-wrap;margin:0\">'+esc(w.notes)+'</p>';",
        "  if (w.notes) html += '<h3 class=\"sec\">Your notes</h3><p style=\"white-space:pre-wrap;margin:0\">'+esc(w.notes)+'</p>';\n"
        "  html += tastingLineHTML(w);",
        "detail tasting line")

    # --- Tastings list + timeline: per-drink tasting lines ---
    s = replace_once(s,
        "        + (d.notes ? '<p>'+esc(d.notes)+'</p>' : '') + '</div>';",
        "        + (d.notes ? '<p>'+esc(d.notes)+'</p>' : '') + tastingLineHTML(d) + '</div>';",
        "tastings entry")
    s = replace_once(s,
        "      + (d.notes ? '<p class=\"tl-notes\">' + esc(d.notes) + '</p>' : '')",
        "      + (d.notes ? '<p class=\"tl-notes\">' + esc(d.notes) + '</p>' : '') + tastingLineHTML(d)",
        "timeline entry")

    # --- sanitise tasting fields on load/import (both loops), so old
    #     entries without them keep loading exactly as before ---
    s = replace_all(s,
        "      w.scores = sanitizeScores(w.scores);\n"
        "      w.lookupAt = typeof w.lookupAt === \"string\" ? w.lookupAt : null;\n"
        "      w.imageTriedAt = typeof w.imageTriedAt === \"string\" ? w.imageTriedAt : null;\n"
        "      w.imageOptOut = w.imageOptOut === true;\n"
        "      sanitizePriceFields(w);",
        "      w.scores = sanitizeScores(w.scores);\n"
        "      w.lookupAt = typeof w.lookupAt === \"string\" ? w.lookupAt : null;\n"
        "      w.imageTriedAt = typeof w.imageTriedAt === \"string\" ? w.imageTriedAt : null;\n"
        "      w.imageOptOut = w.imageOptOut === true;\n"
        "      sanitizeWineTasting(w);\n"
        "      sanitizeDrinks(w);\n"
        "      sanitizePriceFields(w);",
        "tasting sanitizers", expected=2)

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(s)
    print("patch-notebook: applied to public/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
