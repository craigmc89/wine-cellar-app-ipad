#!/usr/bin/env python3
"""Fix the cut-off chips in "What should I open tonight?".

The food chips (#food-chips, 9 chips) and occasion chips
(#occasion, 3 chips) were single horizontally scrollable rows,
so the chips at the right edge were sliced mid-word ("Roast..." /
"Something spe..."). The fix is CSS only (new snippet
scripts/snippets/tonight-chips.css, inserted last in the style
block, before the iPad layout block, so it wins ties over the
scrollable-row rules in chips.css while the tablet rules still
win ties over it): the food chips become a 2-column grid with the 9th
chip (Celebration) spanning the full width of the final row, and
the occasion chips become one row of three equal-width chips
(flex:1). Nothing is cut off and nothing scrolls; text may wrap
to a second line inside a chip instead of being clipped, and
rows stretch so every chip stays the same height. The cellar
filter chips (#chips) and every other scrollable chip row are
untouched. No behaviour, colour or selected-state change; the
tonight picker's logic and the iPad sidebar, grid and detail
panel are untouched.

Ported from the phone app (phone commit e492ef0) on 14 Dec 2026:
the snippet is copied verbatim; only the insertion point and the
docs differ. At iPad widths the 2-column food-chip grid simply
gets wider chips — still nothing cut off, still no scrolling.

Style: same as scripts/patch-chips.py — idempotent, fail
loudly on a missing or ambiguous anchor.

Usage: python3 scripts/patch-tonight-chips.py
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(BASE, "public", "index.html")
SNIP = os.path.join(BASE, "scripts", "snippets")
PUSH = os.path.join(BASE, "scripts", "push-to-github.py")
PATCHES = os.path.join(BASE, "PATCHES.md")

MARKER = "/* ---------- tonight picker chips (no cut-off) ----------"

DOCS = """
## Tonight picker chips (no cut-off) — ported 14 Dec 2026

Ported from the phone app (phone commit `e492ef0`); snippet
`scripts/snippets/tonight-chips.css` copied verbatim, applied by
`scripts/patch-tonight-chips.py`; idempotent, fails loudly on a
missing or ambiguous anchor.

- The food chips (#food-chips, 9 chips) and occasion chips
  (#occasion, 3 chips) in "What should I open tonight?" were
  single horizontally scrollable rows (after the chips port
  above), so the chips at the right edge were sliced mid-word.
  They are now fixed layouts: food chips a 2-column grid with
  equal-width chips and the 9th chip (Celebration) spanning the
  full width of the final row; occasion chips one row of three
  equal-width chips (`flex:1`). Nothing is cut off and nothing
  scrolls; text may wrap to a second line inside a chip instead
  of being clipped, and rows stretch so every chip stays the
  same height. At iPad widths the grid just gets wider chips.
- The cellar filter chips (#chips) keep scrolling. No colour,
  selected-state or behaviour change; the tonight picker's logic
  is untouched.
- iPad adaptation: the CSS is inserted before the iPad layout
  block (but after chips.css, preserving the phone's relative
  order), so it wins over the scrollable-row rules while the
  tablet rules still win ties at ≥768px.
- Verification: see "Phone improvements port — verification" at
  the end of this file.
"""


def fail(msg):
    raise SystemExit("patch-tonight-chips: " + msg)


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
    if MARKER in s:
        print("patch-tonight-chips: already applied")
        return 0
    css = read(os.path.join(SNIP, "tonight-chips.css")).rstrip("\n")

    # --- tonight chips CSS before the iPad layout block ---
    # iPad port: the CSS goes BEFORE the iPad layout block, not last
    # in the style block, so the tablet rules (sidebar, grid, docked
    # detail panel) still win ties at >=768px. Relative order among
    # the ported blocks is unchanged (chips, then design2, then
    # tonight-chips, then re-add), so tonight-chips still wins over
    # chips.css exactly as on the phone.
    ipad_marker = "/* ---------- iPad layout (this app only) ----------"
    s = replace_once(s, ipad_marker, css + "\n\n" + ipad_marker,
                     "iPad CSS marker")

    # --- push script: new files go in the one-commit push ---
    push = read(PUSH)
    push = replace_once(push, '    "scripts/snippets/design2.js",\n',
        '    "scripts/snippets/design2.js",\n'
        '    "scripts/patch-tonight-chips.py",\n'
        '    "scripts/snippets/tonight-chips.css",\n',
        "push FILES list")
    with open(PUSH, "w", encoding="utf-8") as f:
        f.write(push)
    print("patch-tonight-chips: updated scripts/push-to-github.py")

    # --- docs ---
    patches = read(PATCHES)
    if not patches.endswith("\n"):
        patches += "\n"
    with open(PATCHES, "w", encoding="utf-8") as f:
        f.write(patches + DOCS)
    print("patch-tonight-chips: updated PATCHES.md")

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(s)
    print("patch-tonight-chips: applied to public/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
