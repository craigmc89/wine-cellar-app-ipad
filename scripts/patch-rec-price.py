#!/usr/bin/env python3
"""Fix stuck recommendation prices ("Bottles you may like").

Root cause: runRecPriceQueue ran picks strictly one at a time and each
searchWeb call had no overall deadline — only 25s per fetch attempt,
with the retry chain (server proxy, direct fetch, Brave, each retried
once) able to spend over three minutes on one pick. Six picks in a
row is up to ~20 minutes, and prices could not even start until the
whole bottle-image queue had drained first. In the live test on
11 Dec 2026 the cards sat on "Finding best price…" for the whole
test because the first price could not appear for a couple of minutes
(a healthy search measures about 5-11s; the queue just had a lot of
them, in series, behind the images).

Fix (snippet scripts/snippets/rec-price-deadline.js):
- a hard 15s deadline per pick: the search is raced against a timer
  and a pick that has not answered is abandoned, the card falls back
  honestly ("Check price") and the queue moves on. The late answer,
  if it ever arrives, is dropped.
- a failed search now records the attempt (priceTriedAt), as the
  no-price branch already did, so the card shows the honest fallback
  instead of staying pending.
- the price queue runs alongside the image queue (at most two
  searches in flight, never the six-way burst that tripped the proxy
  rate limit), so prices no longer wait for every image to drain.

Ported from the phone app (phone commit e420541) on 14 Dec 2026:
the snippet is copied verbatim and the two anchors are unchanged
(the recommendation code is identical in both apps). Unlike the
phone original, this copy also records itself in the push list
and PATCHES.md, like its sibling patches.

Style: same as scripts/patch-drinkers.py — idempotent, fail loudly on
a missing or ambiguous anchor.

Usage: python3 scripts/patch-rec-price.py
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(BASE, "public", "index.html")
SNIP = os.path.join(BASE, "scripts", "snippets")
PUSH = os.path.join(BASE, "scripts", "push-to-github.py")
PATCHES = os.path.join(BASE, "PATCHES.md")

DOCS = """
## Recommendation price deadline (`scripts/patch-rec-price.py`) — ported 14 Dec 2026

Ported from the phone app (phone commit `e420541`); snippet
`scripts/snippets/rec-price-deadline.js` copied verbatim, applied
by `scripts/patch-rec-price.py`; idempotent, fails loudly on a
missing or ambiguous anchor. The iPad repo was copied from the
phone app before this fix, so recommendation prices here could
still sit on "Finding best price…" for minutes.

- Root cause (as on the phone): the price queue ran picks strictly
  one at a time and each `searchWeb` call had no overall deadline
  — only 25s per fetch attempt, with the retry chain able to spend
  over three minutes on one pick, so six picks could take ~20
  minutes; and prices could not start until the whole
  bottle-image queue had drained.
- Fix: a hard 15s deadline per pick (`REC_PRICE_DEADLINE_MS`) — a
  pick that has not answered is abandoned, the card falls back
  honestly ("Check price") and the queue moves on; a late answer
  is dropped. A failed search records the attempt
  (`priceTriedAt`). The price queue runs alongside the image queue
  (at most two searches in flight), so prices no longer wait for
  every image to drain.
- No iPad-specific adaptation was needed: the recommendation code
  and both anchors are identical in the two apps, and nothing
  here touches the sidebar, grid or detail panel. Still no
  price-watch cron in this app — this is the in-page queue only.
- Verification: see "Phone improvements port — verification" at
  the end of this file.
"""


def fail(msg):
    raise SystemExit("patch-rec-price: " + msg)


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
    if "REC_PRICE_DEADLINE_MS" in s:
        print("patch-rec-price: already applied")
        return 0
    js = read(os.path.join(SNIP, "rec-price-deadline.js")).rstrip("\n")

    # --- replace the whole runRecPriceQueue function ---
    start_marker = "function runRecPriceQueue(){"
    end_marker = 'window.addEventListener("online", function(){ maybeEnrichRecommendations(); });'
    if s.count(start_marker) != 1:
        fail("runRecPriceQueue definition not unique")
    start = s.index(start_marker)
    if end_marker not in s[start:]:
        fail("end anchor not found after runRecPriceQueue")
    end = s.index(end_marker, start)
    old_fn = s[start:end]
    for needle in ("recPriceQueue.unshift(c)", ".then(runRecPriceQueue);",
                   "searchWeb(recDisplayName(c)"):
        if needle not in old_fn:
            fail("runRecPriceQueue span unexpected: missing " + needle)
    s = s[:start] + js + "\n" + s[end:]

    # --- start the price queue independently of the image queue ---
    s = replace_once(s,
        "  if (recImageQueue.length && !recImageRunning) runRecImageQueue();\n"
        "  else if (recPriceQueue.length && !recPriceRunning &&\n"
        "      !recImageRunning && !recImageQueue.length) runRecPriceQueue();",
        "  /* Prices no longer wait for the images to drain: the two queues\n"
        "     run side by side (at most two searches in flight), each pick\n"
        "     deadline-bounded, so the first price can appear within seconds. */\n"
        "  if (recImageQueue.length && !recImageRunning) runRecImageQueue();\n"
        "  if (recPriceQueue.length && !recPriceRunning) runRecPriceQueue();",
        "maybeEnrich start price queue")

    # --- push script: new files go in the one-commit push ---
    push = read(PUSH)
    push = replace_once(push, '    "scripts/patch-chips.py",\n',
        '    "scripts/patch-chips.py",\n'
        '    "scripts/patch-rec-price.py",\n'
        '    "scripts/snippets/rec-price-deadline.js",\n',
        "push FILES list")
    with open(PUSH, "w", encoding="utf-8") as f:
        f.write(push)
    print("patch-rec-price: updated scripts/push-to-github.py")

    # --- docs ---
    patches = read(PATCHES)
    if not patches.endswith("\n"):
        patches += "\n"
    with open(PATCHES, "w", encoding="utf-8") as f:
        f.write(patches + DOCS)
    print("patch-rec-price: updated PATCHES.md")

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(s)
    print("patch-rec-price: applied")
    return 0


if __name__ == "__main__":
    sys.exit(main())
