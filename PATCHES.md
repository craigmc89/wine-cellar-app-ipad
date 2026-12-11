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
- **Actions row:** three across in portrait, five in landscape
  (the shop note spans the full width).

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
