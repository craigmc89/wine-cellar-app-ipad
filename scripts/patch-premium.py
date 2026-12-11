#!/usr/bin/env python3
"""Apply the premium additions to the Vercel server dashboard
(public/index.html) — barcode scanner, price history chart, and the
design polish.

These additions live ONLY in public/index.html (plus the new
app/api/barcode route). They are not part of scripts/patch-frontend.py,
which regenerates public/index.html from the GitHub Pages source — so
re-running patch-frontend.py would drop them (and the scores agent's
additions too). If the page ever needs regenerating, re-run this
script afterwards; it is idempotent and refuses to apply twice.

Run: python3 scripts/patch-premium.py
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DST = os.path.join(ROOT, "public", "index.html")
SNIP = os.path.join(HERE, "snippets")

MARKER_JS = "premium: barcode scanner"
MARKER_CSS = ".price-chart{"
MARKER_CHART = "function priceChartHTML(w)"


def read_snippet(name):
    with open(os.path.join(SNIP, name), encoding="utf-8") as f:
        return f.read()


def replace_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        print(f"FAIL: {label}: expected 1 occurrence, found {n}")
        sys.exit(1)
    return text.replace(old, new)


def main():
    with open(DST, encoding="utf-8") as f:
        text = f.read()
    before = hashlib.sha256(text.encode("utf-8")).hexdigest()
    already = MARKER_JS in text and MARKER_CSS in text and MARKER_CHART in text
    if already:
        print("already applied — nothing to do")
        return

    # 1. Premium CSS, at the end of the <style> block (before .toast).
    if MARKER_CSS not in text:
        css = read_snippet("premium.css")
        text = replace_once(
            text,
            "  .toast{\n    position:fixed;",
            css + "\n  .toast{\n    position:fixed;",
            "premium CSS",
        )
    # 2. "Scan barcode" button in the actions row.
    if 'id="btn-barcode"' not in text:
        btn = (
            '    <button class="btn gold" id="btn-barcode" type="button">\n'
            '      <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 6v12M8 6v12M11 6v12M14.5 6v12M18 6v12M20.5 6v12"/></svg>\n'
            "      Scan barcode\n"
            "    </button>\n"
        )
        text = replace_once(
            text,
            '    <p class="shop-note">Check a wine before you buy',
            btn + '    <p class="shop-note">Check a wine before you buy',
            "barcode button",
        )
    # 3. Barcode sheet HTML + its file input, before the photo inputs.
    if 'id="ov-barcode"' not in text:
        sheet = read_snippet("barcode-sheet.html")
        text = replace_once(
            text,
            '<input type="file" id="file-camera"',
            sheet + '\n<input type="file" id="file-camera"',
            "barcode sheet",
        )
    # 4. Barcode JS, after the photo-source chooser wiring.
    if MARKER_JS not in text:
        js = read_snippet("barcode.js")
        text = replace_once(
            text,
            """$("#src-library").addEventListener("click", function(){
  closeOv("ov-photo-source"); if (chooserCb) pickPhoto("library", chooserCb, chooserOpts);
  chooserCb = null; chooserOpts = null;
});""",
            """$("#src-library").addEventListener("click", function(){
  closeOv("ov-photo-source"); if (chooserCb) pickPhoto("library", chooserCb, chooserOpts);
  chooserCb = null; chooserOpts = null;
});
""" + js,
            "barcode JS",
        )
    # 5. Price chart function, before priceSectionHTML.
    if MARKER_CHART not in text:
        chart = read_snippet("price-chart.js")
        text = replace_once(
            text,
            "function priceSectionHTML(w){",
            chart + "\nfunction priceSectionHTML(w){",
            "price chart function",
        )
    # 6. Render the chart inside the price section.
    if "priceChartHTML(w);" not in text:
        text = replace_once(
            text,
            '  var hist = (w.priceHistory || []).slice(-6).reverse();',
            "  html += priceChartHTML(w);\n"
            '  var hist = (w.priceHistory || []).slice(-6).reverse();',
            "price chart call",
        )

    with open(DST, "w", encoding="utf-8") as f:
        f.write(text)
    after = hashlib.sha256(text.encode("utf-8")).hexdigest()
    print(f"patched OK: {DST} ({len(text)} bytes)")
    print(f"sha256 before: {before}")
    print(f"sha256 after:  {after}")


if __name__ == "__main__":
    main()
