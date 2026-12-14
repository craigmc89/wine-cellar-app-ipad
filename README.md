# Wine Cellar — iPad version

Craig McCallum's wine dashboard, optimised for iPad. It is the same
cellar as the phone app (`wine-cellar-app`) — the same wines, the same
password, the same database — with a tablet layout: a persistent left
sidebar, a 2–3 column bottle grid, and the wine detail opening as a
side panel beside the list instead of a full-screen overlay.

## What it is

- **Frontend:** the phone app's single-file dashboard
  (`public/index.html`, warm tasting-notebook design — linen
  background, burgundy accents, serif bottle names), with the iPad
  layout layered on top at tablet widths (min-width: 768px). See
  `PATCHES.md` for the iPad patch; every other patch from the phone
  app (server adapter, scores, drinkers, barcode, price chart,
  notebook restyle) is carried over unchanged.
- **Backend:** Next.js 15 App Router (thin shell around that page).
- **Database:** the SAME Vercel Postgres database as the phone app.
  One row holds the whole cellar snapshot as JSONB (`cellar_state`,
  id `main`) — wines, drink log, wishlist, prices, recommendation
  cache and tasting timeline together. Because both apps read and
  write that same row, a wine added on the iPad appears on the phone
  and vice versa. If the database is not connected yet, the app shows
  the honest "couldn't sync to the server" warning and keeps wines on
  the device only — it never pretends the two apps are sharing.
- **Privacy:** a single-password gate, the same password as the phone
  app. No accounts, no public browsing. The password comes from the
  `WINE_APP_PASSWORD` env var and is never in the code.

## The iPad layout

- **Sidebar (always visible):** Cellar / Wishlist / Finished filters,
  Scan a bottle / Scan barcode / Scan in the shop / Scan a wine list,
  and jumps to Open tonight, Bottles you may like, Tasting history,
  Cellar value, Price watch and Backup. It also shows the live cellar
  counts ("2 in the cellar · 1 on the wishlist").
- **Bottle grid:** 2 columns in portrait, 3 in landscape. Cards go
  vertical — a bigger 3:4 bottle thumbnail on top, vintage + name,
  producer · region and rating below.
- **Master–detail:** tapping a bottle docks its page as a panel on
  the right (480px in landscape, 44% of the width in portrait). The
  list stays visible and usable beside it — tap another bottle and
  the panel switches to it. The close button and Escape still close
  it. Other sheets (add/edit, shop scan, log-a-drink, wine list)
  stay centred, just wider.
- **Touch targets:** buttons at least 48px tall, chips and stepper
  buttons 44px.
- Below 768px the layout is exactly the phone layout — the iPad
  rules only apply at tablet widths.

## Features (all carried over from the phone app)

Scan a bottle by photo or camera roll (label reading, HEIC → JPEG).
The label reader runs several OCR passes (plain, Otsu-thresholded,
bottle-band crop) and only fills the form and looks the wine up when
the read is plausible — a screenshot of a bottle in Safari no longer
turns the browser chrome into a producer name. Add by hand with
search-as-you-type suggestions, auto-pull of name /
producer / vintage / region / country / grapes / style plus blend
percentages, alcohol, ageing, food pairing, critic & community scores
and tasting notes with source links, official bottle image pull, drink
log with ratings out of 10, cellar / wishlist / finished lists,
where-bought field, Scan in the shop (lookup without adding),
restaurant wine-list scanner with mark-up verdicts, serving notes
(temperature / decanting), "What should I open tonight?" picker,
cellar value with web price updates, wishlist price watch, "Bottles
you may like" recommendations from a taste profile built on Craig's
ratings, tasting history timeline, search & filters, export / import
backup. Quick-log form with flavour chips and acidity / tannin / body
1–5 steppers. Scores from trusted sources (CellarTracker, Decanter,
Wine Spectator, Wine Enthusiast, James Suckling, Wine-Searcher) and a
"What drinkers say" community-reviews section when no critic score
exists. Barcode scanner (camera, photo or typed digits) and a price
history chart on each wine's page.

Ported from the phone app on 14 Dec 2026:
- **Design improvements, round 2:** bottle-page hero (big photo,
  large serif vintage, rating with filled glasses), catalogue photo
  treatment (one cream backdrop + gentle shadow on every bottle
  photo), stats visuals (bottles by style as bars, average rating
  as a gauge), card quick actions (log a drink / wishlist toggle
  without opening the detail page), tasting history as a journal,
  ratings as filled wine glasses with the number alongside, and a
  sort control (rating, vintage, price, date added) next to the
  search. Applied by `scripts/patch-design2.py`; see `PATCHES.md`.
- **Re-add a favourite:** a sixth button in the "Scan & add" grid
  (clean 3×2 grid) opens a sheet of finished bottles, most recently
  finished first; tapping one adds a bottle back into the cellar.
  Applied by `scripts/patch-readd.py`; see `PATCHES.md`.
- **Merge on load:** opening the app union-merges the server cellar
  with the on-device copies by wine id (newest copy of each wine
  wins), then pushes the merged cellar back up — a fuller on-device
  cellar can never be overwritten by a thinner server copy.
  Applied by `scripts/patch-merge.py`; see `PATCHES.md`.



The price watch here checks prices when the app is opened and when
"Check wishlist prices now" is tapped. There is no daily background
cron in this app — the phone app owns the 07:00 daily price-watch
cron, and its results are in the shared cellar, so the iPad app sees
them too.

## Deploy on Vercel (dashboard import — no CLI needed)

1. In Vercel, **Add New → Project → Import** this repo
   (`craigmc89/wine-cellar-app-ipad`). Framework preset: Next.js.
   Leave the build settings as detected (`npm run build`, output
   handled by Next).
2. **Environment variables** (Settings → Environment Variables,
   all environments):
   - `WINE_APP_PASSWORD` — **the same password as the phone app.**
     The two apps share one cellar, so they share one password.
     Required. If it is not set, the app shows a setup message
     instead of the login form.
   - `POSTGRES_URL` — set automatically when the database is
     connected (step 3). Do not type it by hand.
3. **Database — connect the SAME database as the phone app:**
   in the Vercel dashboard, **Storage**, open the Postgres database
   already created for `wine-cellar-app`, and connect it to this
   project too (a Vercel Postgres database can be connected to more
   than one project). Vercel injects `POSTGRES_URL` itself. If the
   phone app's database does not exist yet, create it first
   (**Storage → Create Database → Postgres**, free Hobby plan) and
   connect it to BOTH projects. No tables to create by hand: the app
   creates `cellar_state` on first use, and every write replaces the
   single `main` row.
4. **Deploy.** The first deploy builds in a couple of minutes.
5. Open the Vercel URL, enter the same cellar password as the phone
   app, and the same cellar opens.

No credit card is needed at any point: Vercel Hobby and Vercel
Postgres Hobby are both free tiers, and the app uses no paid service.

One note on sharing: both apps write the whole cellar at once, so if
the phone and the iPad are edited at the exact same moment, the last
save wins — the same as editing from two phones. In normal use
(open one, save, open the other) there is no conflict.

## API routes

Identical to the phone app, same state contract — `GET/PUT
/api/state` reads and replaces the same `cellar_state` row:

| Route | What it does |
| --- | --- |
| `GET/PUT /api/state` | Read / replace the whole cellar envelope (auth cookie required). |
| `POST /api/auth` | Check the password, set the `wc_auth` cookie (30 days). `DELETE` signs out. |
| `POST /api/search` | Server-side web search (DuckDuckGo via Jina Reader, Brave fallback). |
| `POST /api/scores` | Score lookup across trusted sources only — CellarTracker (community), Decanter, Wine Spectator, Wine Enthusiast, James Suckling, Wine-Searcher. One entry per source, `score: null` when nothing is published. |
| `POST /api/drinkers` | "What drinkers say": community & customer reviews for a wine — retailer customer reviews, CellarTracker community tasting notes, and best-effort Vivino ratings from search snippets. Shown on the wine's page only when every trusted critic score is empty. |
| `GET /api/fetch?url=…` | Server text proxy for lookup pages (allowlisted hosts, 5 MB cap). |
| `GET /api/fetch-blob?url=…` | Server image proxy, returns a base64 data URL (image only, 2.5 KB–12 MB). |
| `POST /api/barcode` | Resolve a bottle barcode (EAN-8 / UPC-A / EAN-13) to a wine identity via Open Food Facts, with a web-search fallback. Returns the wine or an honest miss (`not-wine` / `not-found` / `invalid`) — never a guess. |

There is deliberately no `/api/cron/*` route here. All routes except
`/login` and `/api/auth` require the auth cookie; the middleware
redirects to `/login` without one.

## Environment variables (summary)

| Variable | Where it comes from | Required |
| --- | --- | --- |
| `WINE_APP_PASSWORD` | Set by hand in Vercel — same value as the phone app | Yes |
| `POSTGRES_URL` | Auto-injected when the shared Postgres database is connected | Yes (set up in step 3) |

- **Smarter search, tombstones, complete backups:** identifying a
  wine for the add/edit form shows a ranked match picker (top 3–5
  candidates from several search phrasings, vintage mismatches
  flagged) instead of silently auto-picking; fuzzy matching tolerates
  typos and misread labels, and producer/name corrections are
  remembered as synced aliases. Web search goes through the server's
  Postgres-backed cache (price queries 30 minutes, general search
  6 hours, scores 7 days, barcodes 30 days) with the direct route as
  fallback. Deleted wines leave tombstones (90 days) so they cannot
  reappear from another device's older copy. Backup export is now
  complete (wines, tombstones, aliases, extras; old exports still
  import). Applied by `scripts/patch-search2.py`; see `PATCHES.md`.

## Run locally

```bash
npm install
cp .env.example .env.local   # fill in WINE_APP_PASSWORD
npm run dev                  # http://localhost:3000
```

Without `POSTGRES_URL`, local dev keeps the cellar in a file under the
OS temp dir (`wine-cellar-dev-state.json`) — dev only. In production
(`NODE_ENV=production`) a missing database is a loud 503, never a
silent fallback.

## Why a separate app (architecture note)

The phone app and this app are the same code with a different layout
layer, in separate repos and separate Vercel projects, because Craig
asked for a separate iPad app rather than a responsive change to the
phone app. The layout is a patch (`scripts/patch-ipad.py`, snippets
in `scripts/snippets/`) applied to the phone app's served page, so a
future phone-app change can be carried over by copying the phone
app's `public/index.html` and re-running the patch (it is idempotent
and refuses to apply twice). The shared state is the database row,
not the code — either app works alone if the other is never deployed.

## Verified

`npm run build` passes (Next.js 15.5.29). Verified 11 Dec 2026
against a local dev server with a stock Chromium at real iPad
viewports: 1180×820 landscape and 820×1180 portrait, logged in with
the test password and a seeded 3-wine cellar. Sidebar visible with
live counts and all sections; grid 3 columns landscape / 2 portrait
with vertical cards; tapping a wine docks its page as a right-hand
panel (480px landscape, 44vw portrait) with no dimmed backdrop, the
list staying visible and scrollable beside it, and the panel
switching when another bottle is tapped; sidebar Wishlist / All
wines filters work; buttons ≥48px and chips ≥44px tall; every
feature marker present (scan, barcode, shop scanner, wine-list
scanner, open tonight, recommendations, timeline, cellar value,
price watch, scores, drinkers, price chart, backup, notebook
styling); `GET /api/state` returns the seeded cellar. Not verified:
the look on a real iPad in Safari, and live shared-cellar sync —
that needs the Postgres database Craig has not created yet.

## Limits worth knowing

- The cellar is one JSONB row (50 MB cap). Photos are downscaled on
  capture, so a personal cellar is nowhere near that.
- Web lookups depend on public search (DuckDuckGo / Brave) and on
  producer & retailer pages being reachable; a bot-walled page falls
  back to the next source, and if nothing is published the app says so
  rather than guessing.
- The iPad app does not run the daily price-watch cron; the phone
  app does, and the results are shared through the database.
