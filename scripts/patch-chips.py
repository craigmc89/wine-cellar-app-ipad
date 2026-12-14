#!/usr/bin/env python3
"""Fix the filter-chip rows on public/index.html so they never wrap.

The cellar filter chips ("All wines" / "In the cellar" / "Finished" /
"Wishlist") wrapped unevenly — three on the first row, "Wishlist"
orphaned alone on the second. The fix is CSS only (new snippet
scripts/snippets/chips.css, inserted last in the style block so it
wins ties): the cellar filter row, the food chips and the occasion
chips become single horizontally scrollable rows — no wrapping,
chips never shrink or wrap mid-word, uniform height. The flavour
chips on the add / log-a-drink forms are a multi-select cloud and
keep wrapping; they are not touched. No behaviour, colour or
selected-state change; the iPad sidebar, bottle grid and docked
detail panel are untouched.

Ported from the phone app (phone commit c0f1f85) on 14 Dec 2026:
the snippet is copied verbatim; the CSS is inserted before the
iPad layout block (see below) instead of last in the style block,
so the tablet rules still win ties.

Style: same as scripts/patch-ipad.py — idempotent, fail
loudly on a missing or ambiguous anchor.

Usage: python3 scripts/patch-chips.py
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(BASE, "public", "index.html")
SNIP = os.path.join(BASE, "scripts", "snippets")
PUSH = os.path.join(BASE, "scripts", "push-to-github.py")
PATCHES = os.path.join(BASE, "PATCHES.md")

MARKER = "/* ---------- filter chip rows ----------"

DOCS = """
## Filter chip rows (single scrollable row) — ported 14 Dec 2026

Ported from the phone app (phone commit `c0f1f85`); snippet
`scripts/snippets/chips.css` copied verbatim, applied by
`scripts/patch-chips.py`; idempotent, fails loudly on a missing or
ambiguous anchor. The iPad repo was copied from the phone app
before this fix, so the filter chips could still orphan "Wishlist"
on a second row here.

- The cellar filter chips, the food chips and the occasion chips
  are single horizontally scrollable rows (`flex-wrap:nowrap`,
  `overflow-x:auto`, chips `flex:none` + `white-space:nowrap`,
  min-height 44px), so no chip is orphaned on a second row and
  every chip in a row is the same height. The flavour chips on the
  add / log-a-drink forms are a multi-select cloud and keep
  wrapping. (The food/occasion rows are then superseded by the
  tonight-chips port below, exactly as on the phone.)
- No edge fade, deliberately: the chip cut off at the right edge
  is the scroll hint.
- iPad adaptation: the CSS is inserted before the iPad layout
  block rather than last in the style block, so the tablet rules
  still win ties at ≥768px. The sidebar, bottle grid and docked
  detail panel are untouched.
- Verification: see "Phone improvements port — verification" at
  the end of this file.
"""


def fail(msg):
    raise SystemExit("patch-chips: " + msg)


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
        print("patch-chips: already applied")
        return 0
    css = read(os.path.join(SNIP, "chips.css")).rstrip("\n")

    # --- chips CSS before the iPad layout block ---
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
    push = replace_once(push, '    "scripts/snippets/ipad.js",\n',
        '    "scripts/snippets/ipad.js",\n'
        '    "scripts/patch-chips.py",\n'
        '    "scripts/snippets/chips.css",\n',
        "push FILES list")
    with open(PUSH, "w", encoding="utf-8") as f:
        f.write(push)
    print("patch-chips: updated scripts/push-to-github.py")

    # --- docs ---
    patches = read(PATCHES)
    if not patches.endswith("\n"):
        patches += "\n"
    with open(PATCHES, "w", encoding="utf-8") as f:
        f.write(patches + DOCS)
    print("patch-chips: updated PATCHES.md")

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(s)
    print("patch-chips: applied to public/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
