# Patches and differences vs the phone app

This repo is a copy of the phone app (`craigmc89/wine-cellar-app`)
with an iPad layout layered on top. The phone app's own patches are
carried over unchanged — server adapter (`scripts/patch-frontend.py`),
premium polish / barcode / price chart (`scripts/patch-premium.py`),
warm tasting-notebook restyle (`scripts/patch-notebook.py`) and "What
drinkers say" (`scripts/patch-drinkers.py`) — and their full
descriptions live in the phone repo's `PATCHES.md`. This file
documents only what is different here.

## iPad layout (`scripts/patch-ipad.py`)

Applied by `scripts/patch-ipad.py` (snippets
`scripts/snippets/ipad.css` and `scripts/snippets/ipad.js`);
idempotent, fails loudly on a missing or ambiguous anchor. It inserts
the iPad CSS last in the `<style>` block (so it wins ties with the
notebook rules), the iPad shell JS after the dashboard's own script
(before `</body>`), and changes the tab title to "Wine Cellar — iPad"
so the two apps are easy to tell apart in Safari tabs. Re-running it
on the patched page prints "already applied" and changes nothing.

Everything is gated by `@media(min-width:768px)` / `matchMedia`
checks, so below 768px the page is exactly the phone layout.

- **Persistent left sidebar (`#ipad-nav`, injected by ipad.js):**
  fixed, 248px wide, full height, cream surface with a right border.
  Groups: Cellar (All wines / In the cellar / Wishlist / Finished —
  these click the matching filter chip in the main page, then scroll
  to the grid), Add a wine (Scan a bottle / Scan barcode / Scan in
  the shop / Scan a wine list — these click the matching main-page
  button, so the same sheets open), Explore (Open tonight / Bottles
  you may like / Tasting history / Cellar value / Price watch —
  smooth-scroll to the section), App (Backup). The sidebar shows
  live counts ("N in the cellar · M on the wishlist"), kept in step
  with the stats by a MutationObserver, and the active filter/link
  gets `aria-current`. The main content shifts right
  (`main.wrap{margin-left:248px}`).
- **Bottle grid:** 2 columns at 768–1023px (portrait), 3 at
  ≥1024px (landscape). Cards go vertical — bigger 3:4 thumbnail
  (84px) on top, vintage + name, producer · region and rating below
  — instead of the phone's full-width rows. The notebook's
  `grid-template-columns:1fr` rules are overridden because the iPad
  CSS comes later in the stylesheet at equal specificity.
- **Wine detail as a side panel (master–detail):** at ≥768px
  `#ov-detail` becomes a docked right-hand panel (480px wide in
  landscape, 44vw in portrait, full height) with no dimmed backdrop
  and `pointer-events:none` on the overlay itself, so the bottle
  list stays visible and clickable beside it; the sheet keeps
  pointer events. Tapping another bottle switches the panel (the
  existing `openDetail(id, true)` path). The close button and Escape
  still close it. `openOv()` locks body scroll for full-screen
  sheets; ipad.js watches overlay class changes and unlocks the
  body only while the detail is the *only* open sheet, so the list
  stays scrollable beside the panel but stays locked while a form
  or confirm sheet is open over it. On narrow screens none of this
  applies — the detail stays a normal centred overlay.
- **Other sheets:** wider on tablets (680px, 780px for `.wide`),
  still centred.
- **Touch targets:** buttons min 48px, filter chips / flavour chips
  / stepper buttons min 44px at tablet widths.
- **Actions row:** three across in both orientations (the shop
  note spans the full width), so the six Scan & add buttons —
  including "Re-add a favourite", ported 14 Dec 2026 — form a
  clean 3×2 grid. Landscape was five across when there were five
  buttons.

## Label-scanner fix (ported from the phone app, 11 Dec 2026)

`scripts/patch-labelscan.py` (snippet `scripts/snippets/labelscan.js`),
copied verbatim from the phone app (phone commit `2747a21`) and applied
here; idempotent, fails loudly on a missing or ambiguous anchor. The
iPad repo was copied from the phone app before this fix, so until now
it had the old single-pass scanner — the one that misread Craig's
Prima Luna Frascati photo (an iPhone screenshot of the bottle in
Safari) as producer "« Safari", name "rr Ri Zine", then searched the
web for the gibberish.

- **Multi-pass OCR (`readLabelMultiPass`):** pass 1 whole photo,
  contrast stretch, PSM 6; pass 2 whole photo, Otsu-thresholded, PSM 6
  (keeps light-coloured print); pass 3, only when the best so far is
  weak, the bottle-band crop (x 0.15–0.85, y 0.20–0.95) at PSM 11,
  which cuts phone/browser chrome out. Passes are scored on confident
  real words plus wine vocabulary; the best wins, and a strong read
  (≥5 real words, vocabulary, mean confidence ≥75, checked after pass
  1 as well) stops the later passes. Includes both bug fixes found
  during the phone testing: the best-pass comparison compares score
  objects correctly, and the early-stop bar is the strong-read bar,
  not a lower one.
- **Defensive parsing (`parseLabelText` reworked):** strips junk
  punctuation and fragments (no-vowel tokens, single letters,
  two-letter tokens not on an allowlist); drops lines whose every word
  was read at confidence < 50; drops a line that is just a fragment of
  a fuller line; descriptor lines are evidence for region/country,
  never name/producer; a leading junk line is skipped when a stronger
  line follows; a region/country-only line is excluded from the name
  unless it is the only name line left (FRASCATI is both region and
  wine name). "Frascati" added to `REGIONS` (it was missing).
- **Plausibility gate (`labelReadPlausible`)** at all three label call
  sites (Scan button, add-photo on the form, Scan in the shop): the
  form is filled and the web lookup fires only when the read is
  plausible (real-word name, ≥2 real words across name+producer,
  nameScore ≥4, mean confidence ≥55 with ≥2 high-confidence words);
  otherwise the form stays blank and Craig is told what was made out
  and asked to type the name. The shop flow still shows tappable OCR
  lines but does not auto-lookup. The wine-list reader, barcode,
  scores, drinkers, price chart and iPad layout are untouched.

  Verification (11 Dec 2026): `npm run build` passes; inline JS
  parses; patch re-run prints "already applied". The ported code was
  verified byte-identical to the phone's fix (same patch script and
  snippet; extracted functions diff empty). Tested with real
  tesseract.js 5.1.1 in Node on PIL-prepared images replicating the
  canvas prep: a synthetic Errazuriz label reads exactly (producer
  Errazuriz, name Reserva Estate Malbec, region Aconcagua Valley,
  country Chile, vintage 2024, plausible, confidence 95); the
  gibberish "« Safari / rr Ri Zine" is judged implausible with no
  lookup; Craig's real Prima Luna photo reads name "Prima Luna",
  region "Frascati", country "Italy", plausible — the producer comes
  out as "Nia Primalun" in this harness only, a top-edge OCR fragment
  from the PIL resampling (the phone's own code gives the identical
  result under the same harness, and the phone's browser test with
  real canvas prep read producer "Prima Luna" cleanly). Not verified
  on a real iPad in Safari.

## No price-watch cron

`vercel.json` has no cron entries, `app/api/cron/` is deleted, and
the middleware no longer exempts `/api/cron`. The phone app owns the
07:00 daily price-watch cron; its results live in the shared cellar
row, so this app sees them. The in-app checks (on open, and "Check
wishlist prices now") still work — they run client-side. The
`.env.example` no longer mentions `CRON_SECRET`, and the two cron
comments in `lib/search-server.js` were updated to say so.

## Same state, same auth, same password

Nothing about storage or auth changed: `lib/db.ts` and
`app/api/state/route.ts` are byte-identical to the phone app — one
`cellar_state` row, id `main`, same envelope
`{savedAt, wines, recEnrichment, watchAuto, recDismissed}`. The
login page is the phone app's, with one added line under the heading:
"iPad app — the same cellar as your phone." `WINE_APP_PASSWORD`
must be set to the same value as the phone app, and the same Vercel
Postgres database must be connected to both projects — that shared
row is what makes it one cellar. Without `POSTGRES_URL` the app
behaves exactly like the phone app: in production a loud 503 on
state access and the honest "couldn't sync to the server" warning,
with wines kept on the device only.

## Deployments: ONE commit per push (Vercel daily limit)

`scripts/push-to-github.py` pushes with the Git Data API: it uploads
only changed files as blobs, builds a single tree and a single
commit, and moves `main` once — so one push costs exactly **one**
Vercel deployment. A push with no changes makes no commit and
triggers no deployment. It also handles a brand-new empty repo
(first commit has no parent; the branch ref is created, not
patched).

This matters because the old per-file push script made one commit
(and one Vercel deployment) per file — about 30 deployments per
push. On 11 Dec 2026 the phone repo collected 171 commits in one day
and Vercel Hobby's 100-deployments-a-day limit was hit mid-push
("Deployment rate limited — retry in 24 hours"), leaving the live
site a whole push behind. Never go back to one-commit-per-file
pushes.

## Verification (11 Dec 2026)

- `npm run build` passes cleanly; the route list shows every API
  route from the phone app except `/api/cron/price-watch` (gone by
  design). Inline dashboard script and iPad shell script both parse
  (`new Function` check); every feature marker present (scan, shop
  scanner, barcode, wine-list scanner, open tonight, cellar value,
  price watch, recommendations, timeline, search-as-you-type,
  scores, drinkers, price chart, backup, notebook styling).
- Real-viewport checks with a stock Chromium (puppeteer-core)
  against a local dev server, logged in, seeded 3-wine cellar
  (Errazuriz 2024 cellar, Catena Malbec 2023 cellar rated 8, Cloudy
  Bay Sauvignon Blanc 2023 wishlist): 1180×820 landscape and
  820×1180 portrait. Sidebar visible (248px, left edge 0) with live
  counts and all sections; grid 3 columns landscape / 2 portrait
  with vertical cards (thumbnail above the name); tapping a wine
  docks its page as a right-hand panel (480px landscape, 44vw
  portrait), no dimmed backdrop, body scroll unlocked, first card
  still fully visible left of the panel, X button closes it;
  sidebar Wishlist filter shows 1 card, All wines restores 3;
  buttons ≥48px, chips ≥44px tall; `GET /api/state` returns the
  seeded cellar. (The Hatch-patched Chromium in /opt/meta-chromium
  refuses to start outside the browser service — "Hatch WebGL domain
  policy is required" — so a stock Chromium was downloaded for the
  check instead.)
- Not verified: the look on a real iPad in Safari (fonts, camera /
  barcode flows, home-screen install), and live shared-cellar sync
  between the two Vercel projects — that needs the Postgres database
  Craig has not created yet.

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

## Re-add a favourite (`scripts/patch-readd.py`) — ported 14 Dec 2026

Ported from the phone app (phone commit `14ff371`); snippets
`scripts/snippets/readd.css` and `readd.js` copied verbatim,
applied by `scripts/patch-readd.py`; idempotent, fails loudly on
a missing or ambiguous anchor.

- A sixth button, "Re-add a favourite" (heart glyph, same
  `btn gold` styling as the other secondary buttons), joins the
  "Scan & add" actions; "Scan a bottle" stays the burgundy
  primary in the first cell. It is deliberately not in the
  sidebar — the sidebar's Add a wine group is unchanged.
- Tapping it opens a sheet (`ov-readd`, same overlay pattern as
  the other sheets; centred and wider at tablet widths like the
  rest) listing finished bottles (`isFinished`: list "cellar",
  qty 0), most recently finished first by last drink date, then
  newest added. Each row shows the bottle thumbnail, vintage +
  name, producer · region, and the last rating where one was
  given (filled glasses + number, plus the last-drunk date).
  Tapping a row adds one bottle back (`qty` + 1, list "cellar")
  via the existing `save()` / `render()` / `toast()`, closes the
  sheet and confirms ("Added back to your cellar — 2023 Catena
  Malbec."). With no finished bottles the sheet shows an honest
  empty state ("Nothing finished yet — log a bottle as drunk and
  it will wait here, ready to re-add.").
- iPad adaptations: (1) the CSS is inserted before the iPad
  layout block rather than last in the style block, so the
  tablet rules still win ties at ≥768px; (2) the landscape
  actions row in the iPad block changes from five columns to
  three (`.actions{grid-template-columns:repeat(3,1fr)}` in
  `scripts/snippets/ipad.css` and the applied copy in the page),
  so the six buttons form a clean 3×2 grid in both orientations
  instead of 5+1 in landscape. Portrait was already three across.
  Sidebar, bottle grid and docked detail panel are otherwise
  untouched.
- Verification: see "Phone improvements port — verification" at
  the end of this file.

## Phone improvements port — verification (14 Dec 2026)

The five ports above (filter chips, recommendation price deadline,
design round 2, tonight chips, re-add a favourite) were applied in
the phone's order and verified together before pushing:

- `npm run build` passes; the route list shows every API route
  except `/api/cron/price-watch` (still absent by design —
  `vercel.json` has no crons). Both inline script blocks parse.
- Every new marker present (hero-thumb, glassesHTML, sort-by,
  stat-visuals, REC_PRICE_DEADLINE_MS, btn-readd/ov-readd, the four
  CSS blocks) and every iPad marker intact (ipad-nav,
  min-width:768px rules, "Wine Cellar — iPad" title, label-scanner
  gate, drinkers section). CSS order in the style block: chips,
  design2, tonight-chips, re-add, then the iPad layout block last,
  so tablet rules still win ties at ≥768px.
- All five patch scripts re-run print "already applied"
  (idempotent).
- jsdom render checks against the served page with a stubbed
  `/api/state` and tablet matchMedia, seeded cellar (Errazuriz
  2024 in cellar, Catena Malbec 2023 finished with a drink logged
  at 9, Cloudy Bay Sauvignon Blanc 2023 wishlist): 28/28 —
  sidebar injected with live counts, 3 cards with glasses row and
  quick actions, stat visuals rendered, filter chips computed
  nowrap, food chips computed as a grid (9 chips), occasion chips
  3, sort-by-rating reorders, detail hero (thumb, vintage, rating
  glasses) opens, journal date present, re-add sheet lists the
  finished bottle and tapping it puts it back in the cellar,
  wishlist quick-action toggle flips, no page errors. Empty
  cellar: 7/7 — empty state, stat visuals hidden, re-add empty
  state, sidebar and sort present, no page errors.
- Caveats: jsdom has no layout engine, so grid/panel pixel
  positions rest on structure and computed styles, not measured
  geometry; the docked-panel behaviour itself was not re-measured
  in a real viewport this time (the iPad CSS/JS is unchanged apart
  from the actions-row column count). Not verified on a real iPad
  in Safari, and the live deploy/sync is checked separately.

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

## Smarter search, tombstones, complete backups (`scripts/patch-search2.py`)

Craig's picks 1, 2, 3, 4, 7 and 8 from the improvement list
(14 Dec 2026). Applied by `scripts/patch-search2.py` (snippets
`scripts/snippets/search2.js` and `search2.css`); idempotent, fails
loudly on a missing or ambiguous anchor. The server-side parts are
ordinary source files: `lib/search-cache.ts`, caching in the
search/scores/barcode routes, and (phone app only)
`app/api/cron/backup/route.ts`.

- **Match picker (1):** `runFormLookup` is now a wrapper: apply any
  learned alias, rank candidates, and when there is a real choice
  show the picker sheet (`ov-match`, best match highlighted, producer
  · region · country, vintage, thumbnail or serif monogram, source)
  for Craig to tap, with a "None of these — enter manually" escape.
  The old lookup runs unchanged as `runFormLookupDirect` for the
  chosen identity. A single exact match (or no candidates) goes
  straight through, so the common case costs no extra tap; otherwise
  adding a wine costs one tap in exchange for not silently pulling
  another wine's details. Scan in the shop, the wine-list scanner,
  recommendations and the tonight picker do not use the picker;
  search-as-you-type picks pass `skipPicker` (already chosen).
  Barcode and label-scan flows reach the picker through
  `runFormLookup`, as does manual Auto-fill.
- **Ranking (2):** `candidateQueries` searches producer+name+vintage,
  name+region and an accent-folded variant (third phrasing only when
  the first two found little); `scoreCandidate` scores name match
  (40), producer match (30), exact vintage (+25; a different vintage
  scores −10 and is flagged on the candidate, an unconfirmed vintage
  is flagged without penalty), region match (+10), and a small bonus
  for wines already in the cellar or the catalogue. Candidates under
  25 are dropped; the top five show. `lookupWine` also accent-folds
  its first query and appends the region to its second.
- **Fuzzy + aliases (3):** `editDistance` / `fuzzyTokenMatch`
  (1 edit for tokens of 4–7 letters, 2 for 8+) now feed
  search-as-you-type scoring, the relevance producer/name checks and
  candidate ranking, so shorthand and misread labels still match
  (the producer safeguard is loosened only to a near-spelling of the
  same producer, never to a different one). Correcting the
  producer/name after a lookup — in the picker choice or on save —
  records an alias `{from, producer, name}` in the synced envelope
  (`cellarAliases`, capped at 100); `applyAlias` rewrites the typed
  or scanned identity before searching.
- **Search caching (4):** frontend `searchWeb` now POSTs to the
  server's `/api/search` first and falls back to the direct
  DuckDuckGo/Brave route (`searchWebDirect`) on any failure, so
  behaviour is unchanged when the server search is unreachable. The
  server caches in Postgres (`search_cache` table, created on first
  use; in-memory only in local dev without a database), keyed by
  kind + normalised query, never caching failures or empty search
  results. TTLs: price-flavoured search queries 30 minutes (no
  stale-price risk), general search 6 hours, critic scores 7 days,
  barcode resolutions 30 days (not-found 1 day). Both apps share the
  database, so they share the cache.
- **Deletion tombstones (7):** deleting a wine records
  `{id, deletedAt}` (`cellarTombstones` in the envelope, pruned
  after 90 days, capped at 500). `mergeSnapshots` union-merges
  tombstones and aliases alongside wines: a wine whose newest copy
  comes from a snapshot saved before its tombstone is dropped, so a
  deleted wine cannot reappear from another device's older copy; a
  copy saved after the deletion (re-added, or edited on a device
  that had not seen the deletion yet) survives. The union-merge
  rescue for non-deleted wines is unchanged.
- **Complete backups (8):** Export backup writes version 2 —
  `{app, version, exportedAt, wines, tombstones, aliases, extras}`
  (extras: recEnrichment, watchAuto, recDismissed and any
  serverExtras such as the price-watch summary) — and Import restores
  all of it; version-1 exports and bare wine arrays still import
  exactly as before. The phone app adds `GET /api/cron/backup`,
  authenticated by `Authorization: Bearer <CRON_SECRET>` or the
  cellar auth cookie, returning the same export JSON as a download,
  so a weekly Muse scheduled job can fetch it and email it to Craig
  via his connected Gmail. No new service or API key is involved.
- Verification: see the commit message / task report for the jsdom
  and unit test results (picker render + selection, ranking order +
  vintage flag, fuzzy Errazuriz typo, alias learn/apply, cache hit
  with a mocked store, tombstone merge vs union rescue, old-backup
  import). Not verified on a real phone/iPad.
## Robustness fixes (14 Dec 2026 extensive test)

Craig asked for an extensive test of both apps. Three test streams
(server/API, client jsdom 133 assertions x2, UI/layout) found and
this change fixes, in both apps unless stated: failed server load no
longer overwrites the cellar with a device copy/seed (sync suppressed
until a load succeeds, retry on reconnect); sync PUTs serialised with
retry/backoff and 409 reload-merge; server rejects stale snapshots
(409), validates wine objects, keeps last-10 snapshot history in
Postgres; price-watch cron (phone) re-reads and merges only price
fields so edits during the run survive; auth rate-limiting (8 fails /
10 min per IP) + timing-safe compares + Origin check on mutations;
fetch-blob SSRF guard (private hosts, manual https redirects,
streaming cap, magic-byte sniff); /api/fetch inner-URL validation and
port restriction; streaming size caps in fetchText; middleware body
size raised to 50 MB; all-null scores no longer cached 7 days;
drinkers cached 1 day; barcode miss not cached on upstream failure,
not-wine cached; cache keys hashed (no collisions), currency price
detection fixed; null JSON bodies no longer 500; malformed cookie no
longer 500; generic upstream error messages; security headers;
login open-redirect fixed, network-failure wedge fixed, Suspense
fallback + title; real manifest.webmanifest (cream theme) and iPad
icon files added (were 404 live); data-URL icons dropped (~40-90 KB
smaller HTML); OCR parser junk checks run on raw lines ("Product of
Italy" no longer becomes the wine name) and browser-chrome vocabulary
rejected; import/load core sanitisation (ids, qty, list); match
picker requires a name match; tombstone/alias caps keep newest;
per-wine updatedAt so unrelated saves don't resurrect deletions;
edit-save rollback; cellar search accent/token aware; ascending
sorts put missing last; drink button hidden at qty 0; search
debounced and feature sections only re-render when wines change;
enrichment burst deferred to idle; dialog focus trap/restore; card
title wrap, sort-select CSS, 44px tap targets, lazy thumbnails;
fmtDate validation, Damerau transpositions, strict barcode digits,
vintage validation.

## Scan & search speed/errors (14 Dec 2026)

Craig reported bottle scanning/searching slow with errors. Measured
locally before: healthy search 1.7-3.8s but a 429 cost fixed 3s
sleeps + retries on both engines (worst case 106s, past the 60s
function limit); scores 17-22s all-null; drinkers 10-16s re-run
every refresh; Auto-fill 4-5 sequential searches before scores;
label OCR created/destroyed a Tesseract worker per pass on up to
4.6MP interpolated PNGs.

Server: 9s search attempts, no blind retry on 429/4xx (other engine
instead), max 3 concurrent upstream searches per instance (the app
was rate-limiting itself), typed upstream errors + honest "search is
busy" message, browser-like headers + optional JINA_API_KEY env,
results capped/trimmed; scores stagger 300ms + 22s per-source
deadline (partial return), all-null cached 12h not 7 days (found =
actual score, not sourceUrl — a rate-limited lookup had locked in
"No score published" for a week); drinkers 3 queries not 4, parallel
page fetches, empty cached 12h; empty search cached 1h; cache L1
memory + 1.5s DB-read timeout + non-blocking writes; barcode OFF
fields= + 404=missing, web hit must mention the barcode digits and
not be a homepage (invented code previously resolved to a retailer
homepage, cached 30 days), web hits cached 7 days.

Client: one warm Tesseract worker reused across passes, preloaded
when the photo chooser opens, 35s pass timeout, CDN load timeout +
fail-fast (no 3x retry then blaming the label), OCR prep capped at
2.2MP, parse-based early stop after a plausible read with
vintage/grape/region, TextDetector-empty falls through to Tesseract;
lookup queries parallel (800ms delay dropped), scores/drinkers start
at lookup start not after image mining, picker candidate queries
parallel, Auto-fill seq guard; searchWeb 22s server timeout and an
OK-but-empty result no longer triggers the slow direct chain;
direct fallback 10s/no 429 retry; timed fetches for
scores/drinkers/barcode; barcode native detection reschedules after
a bad checksum, ZXing hints (EAN/UPC + TRY_HARDER) + camera-denial
message, double-tap guard.

Measured after (local): search exact 1.9s, typo 3.7s, cache ~10ms;
scores Errazuriz 4.6s then 10ms; drinkers 1.5s then 6ms; invented
barcode correctly not-found; Jam Shed barcode 0.5s. Remaining limit:
anonymous Jina/Brave per-IP rate limits (429s observed under load);
a free JINA_API_KEY set in both Vercel projects would raise them.
## Label OCR accuracy (14 Dec 2026, Estevez misread)

Craig scanned Estevez Pinot Noir Reserva, Valle de Casablanca 2025
and got producer "Frees", name "Pinot Nor Reserva Valle de Cas".
Root causes: the 2.2MP prep cap downscaled a 12MP phone photo 2.4x,
shrinking small label print below OCR legibility; and the speed
round's parse-based early stop accepted the garbled-but-plausible
first pass (a vintage was found), so the band-crop pass — which
reads small-in-frame bottles far better — never ran. Also
relevance() rejected every search result when the garbled producer
was absent, poisoning the lookup.

Fixes (`scripts/patch-ocr-accuracy.py`, both apps): prep cap raised
to 4.6MP + high-quality smoothing; pass order whole -> band ->
whole-Otsu -> band-Otsu; early stop only on a clean parse (plausible
+ vintage/grape/region + no corrections/suspicious tokens, thin
grape-only parses never stop); OCR token post-correction against
grape/region/label vocabulary (NOR->NOIR, CAS->CASABLANCA in valley
context; producer names like Baron/Prima/Catena untouched);
merged-lines parse candidate across passes; region alias phrases
stripped from the name (bare Frascati/Chianti/Rioja kept); producer
miss is a relevance penalty, not a rejection, when the name matches;
producer-free candidate queries (name+vintage, grape+region+vintage)
and lookup second query drops the producer.

Verified: parser harness reproduces Craig's exact garbled parse
before (plausible, would early-stop) and after (Pinot Noir Reserva,
Casablanca Valley, Pinot Noir, corrections=2, suspicious=true so
extra passes run); 12 parser cases pass incl. Prima Luna, Errazuriz,
Baron de Ley, San Marzano, gibberish rejected. Real tesseract.js
A/B on synthetic small-in-frame labels: whole-photo passes garble/
drop text, band pass reads Estevez/Errazuriz/Prima Luna cleanly.
Relevance: Estevez result vs garbled producer now scores 9 (was -1).
Remaining limits: a producer garbled beyond vocabulary recognition
("Frees") can only be fixed by a better OCR pass or Craig editing
it — search now succeeds despite it; curved-label truncation of
non-vocabulary words remains possible.

## Label OCR fragments (14 Dec 2026, Estevez re-scan)

Craig re-scanned the Estevez after the accuracy fix and got a hard
failure: "I could make out: ail RESER · VALLE DE CASABLANCA" and the
app gave up. Causes: the photo was shrunk to the stored 900px before
OCR, starving a small-in-frame dark label; the whole-photo PSM6 pass
floods the parse with background junk; passes were chosen by raw
word score and the merged-lines candidate let junk poison the parse;
an implausible parse discarded usable fragments instead of searching.

Fixes (`scripts/patch-ocr-fragments.py`, both apps): OCR reads a
separate 1800px copy (stored photo stays 900px, never saved/synced);
pass order band -> band inverted+sharpened (light-on-dark) -> whole
-> band-Otsu; passes chosen by parse quality; merged candidate only
from strong lines and only when measurably better; RESER -> RESERVA
prefix correction (reserva/reserve tie resolved to Reserva) and lone
3-letter fragment lines ("ail") dropped; candidateFromResult region
fields fixed (hit is an object, was hit[0]). Fragment fallback: an
implausible parse with grape/region/reserva/vintage signals pre-fills
vintage/region/country/grapes/style and runs the match picker with
fragment queries ("Reserva Valle de Casablanca wine") instead of
giving up — in the add form, main Scan and shop scan. Only no usable
fragments, or search finding nothing, shows "didn't read clearly".
Shop re-read button bug fixed (passed the result object as text).

Verified: jsdom 34/34 across both apps (Craig's exact fragments parse
to RESERVA + Casablanca Valley, fragment identity + queries built,
Estevez candidate ranks 50 for fragments, wrong wine rejected, clean
Estevez/Prima Luna/Errazuriz plausible, gibberish no fragment).
Tesseract.js harness on synthetic small-in-frame tilted/blurred
labels: at 900px whole-photo PSM6 floods junk and band reads are
partial; at 1800px band + inverted/sharpened reads Estevez,
Errazuriz and Prima Luna cleanly incl. vintage. Confirming test is
Craig re-scanning the Estevez bottle.

## Label OCR grape context (14 Dec 2026, Estevez re-scan 3)

Craig re-scanned the Estevez after the fragment fix: no longer a
hard failure, but producer "Ping", name "Noir Reserva", searching
"Ping Noir Reserva 2025". PINOT had been OCR'd as "Ping" — edit
distance 2 from Pinot, beyond the vocabulary corrector's distance-1
limit for short words — the grape split across lines, ESTEVEZ was
not in the winning pass, and the parser took the first line as the
producer.

Fixes (`scripts/patch-ocr-grape.py`, both apps): grape-context
correction over the whole text including line breaks — a token
beside Noir/Blanc/Grigio/Sauvignon/Franc/etc. within edit distance
2 of the grape's first word with a shared 3-letter prefix is
corrected (Ping/Pino/Pinof Noir -> Pinot Noir, Sauvignom Blanc,
Cabernrt Sauvignon/Franc, Chenim Blanc); single-word grapes
corrected on one edit with Reserva/Crianza/Estate context beside
them (Malbce, Chardonnau, Tempranilo, Shirax). Producer names are
protected outright, Pingus above all (a real producer, never
Pinot), plus Baron/Prima/Catena/Marzano/Estevez/Errazuriz. Parser:
a grape split across candidate lines is merged into one name line;
a grape-led first line is the name, never the producer (also fixes
"Chardonnay / Reserva" -> producer Chardonnay); a later
single-token line is promoted to producer (merged candidate appends
in pass order, so ESTEVEZ can land after the grape lines); a short
all-caps line is kept despite low word confidence (small producer
print). Merged-pass parse quality values a producer at 12 (was 5)
and the merged read needs only a +2 margin, so a producer only one
pass read is not discarded. candidateQueries runs a
corrected-grape phrasing early ("Pinot Noir Reserva 2025 wine",
with region when read) within the picker's first three queries.
Also fixed: editDistance transposition used the wrong row, so
"malbce"->"malbec" cost 2; fragment region phrase no longer builds
"Valle de Ribera del Duero"; no "Rioja Reserva Rioja" query.

Verified (parser harness, both apps identical): Craig's three
failures — (a) Frees/Pinot Nor Reserva Valle de Cas -> Pinot Noir
Reserva, Casablanca Valley, grape queries in first three;
(b) ail/RESER/VALLE DE CASABLANCA -> fragment identity, Reserva
Valle de Casablanca queries; (c) Ping/Noir Reserva/2025 -> producer
blank, name Pinot Noir Reserva, grapes Pinot Noir, first query
"Pinot Noir Reserva 2025 wine", Estevez candidate ranks first
(65 vs 52 for a literal Ping candidate). Clean Estevez/Errazuriz/
Prima Luna unchanged; Pingus/Baron de Ley/San Marzano/Catena
protected; gibberish and "Product of Italy" still implausible;
low-confidence ESTEVEZ line kept as producer; full-page JS syntax
checked. No live cellar writes. Confirming test is Craig
re-scanning the Estevez bottle.

## UI-chrome OCR rejection + image relevance (14 Dec 2026, Estevez re-scan 4)

Craig re-scanned the Estevez and got producer "Take photo", name
"Remove photo label photo Lakes the bottle easy la...", vintage
2025, and an "official image" from takeoffwipe.com. The OCR input
contained a screenshot of the add form (its buttons/help text,
"makes" misread as "Lakes"); real-word UI lines passed the
plausibility gate, auto-fill searched the nonsense, and the image
scorer counted generic words (photo/label/bottle/easy) as identity
evidence, so a label-removing wipe passed as the bottle shot.

Fixes (`scripts/patch-ocr-ui-chrome.py`, both apps): UI/browser
chrome lines dropped before vocabulary correction (correction had
turned the field label "Vintage" into the grape "Pinotage") and
from the merged-lines candidate; sentence-like names and UI
verb-phrase producers implausible; mostly-UI reads flagged
screenshotLike — real fragments still go to the match picker,
otherwise Craig is told it looks like a screenshot. Auto-fill,
lookupWine and image search refuse implausible identities; a fresh
photo clears UI nonsense (and any image pulled for it) and
re-reads. Official image needs distinctive evidence: producer or
distinctive name words in title/URL/host, and with a known
producer an unrelated host must name the producer (trusted
producer/retailer og/JSON-LD images with opaque filenames kept);
wide shots penalised harder. Web-title candidates and shop OCR
line buttons reject UI/sentence text.

Verified (jsdom harness, both apps, 31/31): Craig's four failures
— (a) Frees/Pinot Nor, (b) fragments, (c) Ping/Noir, (d) UI
chrome + takeoffwipe image rejected, lookup/image search refuse
the nonsense identity; screenshot+bottle text now parses cleanly
as Estevez Pinot Noir Reserva; clean Estevez/Errazuriz/Prima Luna
unchanged, Pingus protected, Aldi/Vivino/small-retailer bottle
images still accepted. No live cellar writes.
