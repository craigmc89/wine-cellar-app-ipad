#!/usr/bin/env python3
"""Apply the iPad layout to public/index.html.

Tablet shell on top of the tasting-notebook design, gated by viewport
width (min-width: 768px) so the phone layout is untouched:

- Persistent left sidebar (#ipad-nav): Cellar / Wishlist / Finished
  filters, Scan / barcode / shop / wine-list actions, and jumps to
  Open tonight, Recommendations, Timeline, Cellar value, Price watch
  and Backup. Counts stay in step with the stats.
- Bottle grid: 2 columns in portrait, 3 in landscape, cards turned
  vertical (bigger 3:4 thumbnail on top, name and rating below).
- Wine detail opens as a docked side panel beside the list
  (master-detail) instead of a full-screen overlay: the panel is
  fixed to the right, the dimmed backdrop is gone, and the list stays
  clickable and scrollable while a wine is open. Other sheets
  (add/edit, shop, log-a-drink, wine list) stay centred, just wider.
- Touch targets: buttons min 48px, chips and stepper buttons 44px.

The sidebar is injected by scripts/snippets/ipad.js (inserted after
the dashboard's own script, before </body>); the styles live in
scripts/snippets/ipad.css (inserted last in the <style> block, so
they win ties with the notebook rules). The tab title becomes
"Wine Cellar — iPad" so the two apps are easy to tell apart.

Style: same as scripts/patch-notebook.py and patch-drinkers.py —
idempotent, fail loudly on a missing or ambiguous anchor.

Usage: python3 scripts/patch-ipad.py
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(BASE, "public", "index.html")
SNIP = os.path.join(BASE, "scripts", "snippets")


def fail(msg):
    raise SystemExit("patch-ipad: " + msg)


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


def main():
    s = read(HTML)
    if "ipad-nav" in s:
        print("patch-ipad: already applied")
        return 0
    css = read(os.path.join(SNIP, "ipad.css")).rstrip("\n")
    js = read(os.path.join(SNIP, "ipad.js")).rstrip("\n")

    # --- iPad CSS last in the style block (wins ties with notebook) ---
    s = replace_once(s, "</style>", css + "\n</style>", "style block end")

    # --- iPad shell JS after the dashboard's own script ---
    s = replace_once(s, "</body>", "<script>\n" + js + "\n</script>\n</body>",
                      "body end")

    # --- tab title tells the two apps apart ---
    s = replace_once(s, "<title>Wine Cellar</title>",
                     "<title>Wine Cellar \u2014 iPad</title>", "page title")

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(s)
    print("patch-ipad: applied to public/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
