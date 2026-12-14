#!/usr/bin/env python3
"""Merge server and on-device cellars on load instead of overwriting.

The shared database was only connected on 14 Dec 2026 and was seeded
with a 1-bottle cellar, while Craig's phone still held a fuller
on-device copy. The old init() wrote the server snapshot over both
device copies (localStorage and IndexedDB) before reading them, so
opening the app would have destroyed the fuller copy. Now init()
only stashes the server snapshot, and initFromDevice() union-merges
server + IndexedDB + localStorage by wine id (newest savedAt wins
per wine; see snippets/merge.js), then save() pushes the merged
cellar back to the server so every copy converges. An empty server
({wines: null}) still seeds from the device, and with no snapshot
anywhere the seed bottle behaviour is unchanged.

Applied by scripts/patch-merge.py (snippet
scripts/snippets/merge.js); idempotent, fails loudly on a missing
or ambiguous anchor.

Usage: python3 scripts/patch-merge.py
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(BASE, "public", "index.html")
SNIP = os.path.join(BASE, "scripts", "snippets")
PUSH = os.path.join(BASE, "scripts", "push-to-github.py")
PATCHES = os.path.join(BASE, "PATCHES.md")
README = os.path.join(BASE, "README.md")

MARKER = "/* ---------- merge on load (data safety) ---------- */"

OLD_INIT = """function init(){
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
}"""

NEW_INIT = """function init(){
  /* Load the server cellar, restore the small extras, then run the
     device load, which union-merges the server snapshot with the
     on-device copies (see mergeSnapshots) instead of letting the
     server overwrite them — a fuller on-device cellar must never be
     destroyed by opening the app. If the server is empty
     ({wines: null}) or unreachable, the device copies load as before
     and the first save seeds the server. */
  loadServerState().then(function(server){
    if (server && Array.isArray(server.wines)) {
      serverSnapshot = { savedAt: +server.savedAt || 0, wines: server.wines };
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
    }
  }).catch(function(){}).then(function(){ initFromDevice(); });
}"""

OLD_CHOSEN = """    var localStored = loadLocalStored();
    var chosen = null, needsSync = false;
    if (idbStored && localStored){
      chosen = localStored.savedAt > idbStored.savedAt ? localStored : idbStored;
      needsSync = chosen === localStored || localStored.savedAt < idbStored.savedAt;
    } else if (idbStored || localStored){
      chosen = idbStored || localStored;
      needsSync = true; /* create the missing second copy */
    }
    if (chosen){
      wines = chosen.wines;
    } else {
      wines = seed();
      needsSync = true;
    }"""

NEW_CHOSEN = """    var localStored = loadLocalStored();
    /* Union-merge server + IndexedDB + localStorage by wine id, so
       no copy can silently destroy wines held only in another. */
    var merged = mergeSnapshots([serverSnapshot, idbStored, localStored]);
    var needsSync = false;
    if (merged){
      wines = merged.wines;
      if (!serverSnapshot){
        needsSync = true; /* seed the server from this device */
      } else {
        var serverWines = {};
        serverSnapshot.wines.forEach(function(w){
          if (w && w.id != null) serverWines[w.id] = w;
        });
        /* Push back up if the merge added wines the server lacks or
           kept a newer device copy of a wine the server also has. */
        needsSync = wines.length !== serverSnapshot.wines.length ||
          wines.some(function(w){
            return !w || w.id == null || serverWines[w.id] !== w;
          });
      }
      /* Rewrite the device copies if either is missing or stale. */
      if (!idbStored || !localStored ||
          idbStored.wines.length !== wines.length ||
          localStored.wines.length !== wines.length) needsSync = true;
    } else {
      wines = seed();
      needsSync = true;
    }"""

DOCS = """
## Merge on load (`scripts/patch-merge.py`)

- Data-safety fix, 14 Dec 2026. The shared Postgres database was
  only connected that day and was seeded with a 1-bottle cellar,
  while Craig's phone held a fuller on-device copy. The old
  `init()` wrote the server snapshot over both device copies
  (localStorage and IndexedDB) before reading them, so opening the
  app would have destroyed the fuller copy.
- Now `init()` only stashes the server snapshot (`serverSnapshot`;
  `serverExtras`, `recEnrichment`, `watchAuto` and `recDismissed`
  handling unchanged), and `initFromDevice()` union-merges server +
  IndexedDB + localStorage by wine id (`mergeSnapshots` in
  `scripts/snippets/merge.js`): every wine present in any copy
  survives; where the same id exists in more than one copy, the
  copy from the snapshot with the newest `savedAt` wins (ties go to
  the server, then IndexedDB, then localStorage). Wines with no id
  are taken only from the newest snapshot, never duplicated. After
  merging, `save()` pushes the merged cellar back to the server and
  rewrites the device copies whenever the merge differs from the
  server copy or a device copy is missing/stale, so all copies
  converge.
- Unchanged: an empty server (`{wines: null}`) still seeds from the
  device; with no snapshot anywhere the seed bottle still appears;
  a server cellar of `[]` with empty device copies stays empty.
- Known trade-off: a wine deleted on one device can reappear if
  another device still holds an older copy containing it. Keeping
  bottles is preferred over propagating deletions; tombstones would
  be the follow-up if deletions ever need to stick across devices.
- Verification (14 Dec 2026): `npm run build` passes; inline JS
  parses; jsdom harness (stubbed `/api/state`, seeded localStorage;
  jsdom has no IndexedDB, so the device copy is localStorage —
  IndexedDB feeds the same merge) covering: server 1 wine + device
  3 (incl. the server's) merges to 3 and pushes up; server 3 +
  device 1 merges to 3; same id edited in both, newer `savedAt`
  wins either way round; server `{wines: null}` + device 2 seeds
  the server; no snapshots anywhere keeps the seed bottle. Not
  verified on a real phone/iPad — that is Craig opening the app
  once this deploy is live.
"""

README_BULLET = """
- **Merge on load:** opening the app union-merges the server cellar
  with the on-device copies by wine id (newest copy of each wine
  wins), then pushes the merged cellar back up — a fuller on-device
  cellar can never be overwritten by a thinner server copy.
  Applied by `scripts/patch-merge.py`; see `PATCHES.md`.
"""


def fail(msg):
    raise SystemExit("patch-merge: " + msg)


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
        print("patch-merge: already applied")
        return 0
    js = read(os.path.join(SNIP, "merge.js")).rstrip("\n")

    # --- merge helper before init() ---
    s = replace_once(s, "\nfunction init(){\n",
                     "\n" + js + "\nfunction init(){\n", "init insert")

    # --- init(): stash the server snapshot, never overwrite device ---
    s = replace_once(s, OLD_INIT, NEW_INIT, "init body")

    # --- initFromDevice(): union-merge the three snapshots ---
    s = replace_once(s, OLD_CHOSEN, NEW_CHOSEN, "chosen logic")

    # --- push script: new files go in the one-commit push ---
    push = read(PUSH)
    push = replace_once(push, '    "scripts/snippets/readd.js",\n',
        '    "scripts/snippets/readd.js",\n'
        '    "scripts/patch-merge.py",\n'
        '    "scripts/snippets/merge.js",\n',
        "push FILES list")
    with open(PUSH, "w", encoding="utf-8") as f:
        f.write(push)
    print("patch-merge: updated scripts/push-to-github.py")

    # --- docs ---
    patches = read(PATCHES)
    if not patches.endswith("\n"):
        patches += "\n"
    with open(PATCHES, "w", encoding="utf-8") as f:
        f.write(patches + DOCS)
    print("patch-merge: updated PATCHES.md")
    readme = read(README)
    readme = replace_once(readme,
        '  Applied by `scripts/patch-readd.py`; see `PATCHES.md`.',
        '  Applied by `scripts/patch-readd.py`; see `PATCHES.md`.'
        + README_BULLET,
        "README bullet")
    with open(README, "w", encoding="utf-8") as f:
        f.write(readme)
    print("patch-merge: updated README.md")

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(s)
    print("patch-merge: applied to public/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
