#!/usr/bin/env python3
"""UI-chrome OCR rejection + official-image relevance (14 Dec 2026).

Craig re-scanned the Estevez and the form filled with app UI text:
producer "Take photo", name "Remove photo label photo Lakes the
bottle easy la...", vintage 2025 — and auto-fill attached an
"official image" from takeoffwipe.com (a cleaning-wipe site). The
OCR input at that moment contained a screenshot of the add form
(the text is the form's own buttons and help text, "makes" misread
as "Lakes"); the parser accepted it as a plausible wine because the
lines are made of real words, searched the nonsense, and the image
scorer counted generic words (photo/label/bottle/easy) as identity
evidence, so a label-removing wipe passed as the bottle shot.

Fixes, both apps:

- UI-chrome lines ("take photo", "camera roll", "label photo",
  "makes the bottle", "auto-fill", "in the cellar", "official
  image", "your rating", browser/status chrome, field labels...)
  are dropped before parsing, in every pass and in the merged-lines
  candidate. A parse that is mostly UI text is implausible: real
  wine fragments (grape/region/vintage read from the bottle in the
  screenshot) still go to the fragment match picker, otherwise Craig
  is told it looks like a screenshot and asked for a photo of the
  bottle itself. Sentence-like names and UI verb-phrase producers
  ("Take photo") are rejected by the plausibility gate too.
- Auto-fill / lookup / image search refuse an implausible identity
  outright, so nonsense can never pull in details or an image.
  Picking a fresh photo while the form holds UI nonsense re-reads
  the label and clears the junk (and any image pulled for it)
  instead of keeping it because the name field is non-empty.
- Official image: identity evidence must be distinctive. Generic
  words (photo/label/bottle/easy/remove/take) no longer count; an
  image needs the producer, or distinctive name words, and — when
  the producer is known — either the producer in its title/URL/host
  or a producer/retailer host. takeoffwipe.com can never pass for
  Estevez Pinot Noir. Wide lifestyle shots are penalised harder
  and very wide downloads rejected. No confident image = no image.
- Match-picker candidates from web titles reject UI/sentence
  titles, and the shop OCR line buttons no longer offer UI lines.
"""
import pathlib
import sys

HELPER = r'''
/* UI chrome must never become a wine. A screenshot of this app (or
   Safari) OCRs beautifully — real words, high confidence — and the
   old plausibility gate waved it through: Craig's Estevez scan
   filled producer "Take photo" and name "Remove photo label photo
   Lakes the bottle easy la..." (the form's buttons and help text,
   "makes" misread), then auto-fill searched that nonsense and
   attached a cleaning-wipe "official image". Lines containing app
   or browser UI phrases are dropped before parsing; a name that
   reads as a sentence, or a producer that is a UI verb phrase, is
   implausible however real its words are. */
var LABEL_UI_PHRASES = ["take photo", "remove photo", "camera roll",
  "label photo", "makes the bottle", "bottle easy", "easy to spot",
  "spot later", "auto fill", "autofill", "in the cellar",
  "add a wine", "edit wine", "official image", "remove official",
  "official bottle image", "details serving", "serving scores",
  "scores reviews", "reviews image", "your rating", "tap up to",
  "flavours tap", "flavors tap", "finding the best matches",
  "best matches for", "pulled in the", "check anything",
  "looks wrong before saving", "type the name", "read clearly",
  "only read in part", "searching the web", "looking up",
  "scan a bottle", "scan another", "look it up", "save wine",
  "save changes", "bottle image is saved", "saved with the wine",
  "pulled from the web", "choose a photo", "take or choose",
  "cellar wishlist", "wishlist cellar", "reading the label",
  "label reader", "details above are yours", "fill in the",
  "tap the right", "tap a line", "no match chosen", "best match",
  "safari", "bookmarks", "reading list", "accept cookies",
  "privacy policy", "terms and conditions", "vercel app"];
function labelLineIsUi(line){
  var f = fold(line);
  if (!f) return false;
  if (/^(producer|vintage|wine name|flavours|flavors|your rating|qty|quantity|price|notes|wishlist|cellar|tonight|more|scan|4g|5g|lte|wifi)$/.test(f))
    return true;
  return LABEL_UI_PHRASES.some(function(p){ return hasPhrase(f, p); });
}
/* A wine name is a name, not a sentence: many words held together
   by function words ("...makes the bottle easy to spot later")
   is prose — help text or a web-page title — not a label. */
function wineNameLooksLikeSentence(name){
  var words = fold(name).split(" ").filter(Boolean);
  if (words.length < 5) return false;
  var func = {the:1,a:1,an:1,to:1,of:1,and:1,or:1,is:1,are:1,
    makes:1,make:1,easy:1,later:1,also:1,can:1,your:1,you:1,
    tap:1,photo:1,please:1,before:1,after:1,with:1,for:1,this:1,
    that:1,it:1,its:1,will:1,when:1,then:1,into:1,from:1};
  var n = words.filter(function(w){ return func[w]; }).length;
  return (words.length >= 8 && n >= 2) ||
    (words.length >= 7 && n >= 3) ||
    (words.length >= 5 && n >= 4);
}
function producerLooksLikeUi(producer){
  var f = fold(producer);
  if (!f) return false;
  if (labelLineIsUi(producer)) return true;
  var words = f.split(" ");
  return words.length <= 4 &&
    /^(take|remove|add|scan|choose|select|tap|look|search|finding|pulled|check|type|save|edit|open|close)$/.test(words[0]) &&
    words.slice(1).some(function(w){
      return /^(photo|image|wine|bottle|label|name|producer|it|up|in|the|a)$/.test(w);
    });
}
/* The identity gate for auto-fill, lookup and image search: UI
   text or a sentence must never be searched or have details and
   an "official image" attached to it. Fragment identities built
   from grape/region/reserva pass this by construction. */
function identityPlausibleForLookup(identity){
  if (!identity || !identity.name) return false;
  if (labelLineIsUi(identity.name) || labelLineIsUi(identity.producer))
    return false;
  if (wineNameLooksLikeSentence(identity.name)) return false;
  if (producerLooksLikeUi(identity.producer)) return false;
  return true;
}
'''

EDITS = [
    # Helper block + plausibility gate guards.
    (
        "function labelReadPlausible(parsed, meta){\n"
        "  if (!parsed || !parsed.name) return false;",
        HELPER +
        "function labelReadPlausible(parsed, meta){\n"
        "  if (!parsed || !parsed.name) return false;\n"
        "  if (labelLineIsUi(parsed.name) || labelLineIsUi(parsed.producer))\n"
        "    return false;\n"
        "  if (wineNameLooksLikeSentence(parsed.name)) return false;\n"
        "  if (producerLooksLikeUi(parsed.producer)) return false;",
    ),
    # Merged-lines candidate must not resurrect UI lines.
    (
        "            if (!clean || (labelLineScore(clean) < 4 && !singleCaps)) return;",
        "            if (!clean || labelLineIsUi(clean) ||\n"
        "                (labelLineScore(clean) < 4 && !singleCaps)) return;",
    ),
    # Drop UI lines BEFORE vocabulary correction (correction turned
    # the field label "Vintage" into the grape "Pinotage", which
    # then looked like label text), and count them for screenshot
    # detection.
    (
        "function parseLabelText(text, meta){\n"
        "  var corrected = correctLabelText(String(text||\"\"));",
        "function parseLabelText(text, meta){\n"
        "  var rawLines = String(text||\"\").split(/\\n+/);\n"
        "  var uiLineCount0 = rawLines.filter(function(l){\n"
        "    return labelLineIsUi(l);\n"
        "  }).length;\n"
        "  var corrected = correctLabelText(rawLines.filter(function(l){\n"
        "    return !labelLineIsUi(l);\n"
        "  }).join(\"\\n\"));",
    ),
    (
        "  var seen = {}, uniq = [];",
        "  var uiLineCount = uiLineCount0 + lines.filter(function(l){\n"
        "    return labelLineIsUi(l);\n"
        "  }).length;\n"
        "  var seen = {}, uniq = [];",
    ),
    # Drop UI / prose lines from the scored candidates.
    (
        "  }).filter(function(o){ return o.score >= 2; })",
        "  }).filter(function(o){ return o.score >= 2; })\n"
        "  .filter(function(o){\n"
        "    /* App/browser UI lines and prose sentences are not label\n"
        "       text, however confidently they read. */\n"
        "    if (labelLineIsUi(o.line) || labelLineIsUi(o.raw || \"\")) return false;\n"
        "    if (wineNameLooksLikeSentence(o.line) &&\n"
        "        !grapesInText(o.line).length) return false;\n"
        "    return true;\n"
        "  })",
    ),
    # UI chrome makes a parse suspicious (extra passes, no early stop)
    # and is reported to the caller for the screenshot message.
    (
        "  var suspicious = corrected.corrections > 0;",
        "  var suspicious = corrected.corrections > 0 || uiLineCount > 0;",
    ),
    (
        "    corrections: corrected.corrections, suspicious: suspicious,\n"
        "    lines: scored.map(function(o){ return o.line; })",
        "    corrections: corrected.corrections, suspicious: suspicious,\n"
        "    uiChrome: uiLineCount, screenshotLike: uiLineCount >= 2,\n"
        "    lines: scored.map(function(o){ return o.line; })",
    ),
    # Fragment identity: never build queries from a UI name, and do
    # not search a long junk line verbatim.
    (
        "  var reserva = /\\b(reser\\w*|riserva|gran reserva|crianza)\\b/i\n"
        "    .test(linesText + \" \" + (parsed.name || \"\"));",
        "  var reserva = /\\b(reser\\w*|riserva|gran reserva|crianza)\\b/i\n"
        "    .test(linesText + \" \" +\n"
        "      (identityPlausibleForLookup(parsed) ? (parsed.name || \"\") : \"\"));",
    ),
    (
        "  addQuery([linesText, parsed.vintage, \"wine\"]);",
        "  if (linesText.split(/\\s+/).filter(Boolean).length <= 6)\n"
        "    addQuery([linesText, parsed.vintage, \"wine\"]);",
    ),
    # Official image: distinctive identity evidence only.
    (
        """  var bottleWord = /\\b(bottle|packshot|product)\\b/.test(hay);
  /* Image-search results must prove identity in their title: the producer,
     or at least two name words, or a name word plus the grape. A lone
     "Malbec" title could be anyone's bottle. */
  if (c.kind === "imagesearch"){
    var producerHit = tokens(identity.producer).some(function(t){
      return hasPhrase(altFold, t) || hasPhrase(urlFold, t);
    });
    var grapeHit = knownGrapes.some(function(g){ return hasPhrase(hay, g); });
    if (!producerHit && altHits + urlHits < 2 && !(altHits + urlHits >= 1 && grapeHit))
      return -1;
    if (knownGrapes.length && !grapeHit && altHits < 2) return -1;
  }
  /* No identity evidence at all (a generic vineyard photo on the producer
     page, say) is not this wine's bottle, however official the page is. */
  if (!altHits && !urlHits && c.kind === "page" && !bottleWord) return -1;""",
        """  var bottleWord = /\\b(bottle|packshot|product)\\b/.test(hay);
  /* Identity evidence must be DISTINCTIVE. Generic words — photo,
     label, bottle, easy, remove, take — once counted as name hits,
     so a cleaning-wipe image from takeoffwipe.com ("remove wine
     labels easily") passed as the official bottle shot for a scan
     whose name was app UI text. Now: the producer, or distinctive
     name words, must appear in the title/URL/host; when the
     producer is known, an image from an unrelated host must name
     the producer. No confident image means no image. */
  var genericImg = {photo:1,label:1,bottle:1,easy:1,remove:1,take:1,
    wine:1,wines:1,red:1,white:1,rose:1,estate:1,selected:1,
    specially:1,gran:1};
  var distinctive = nameTokens.filter(function(t){ return !genericImg[t]; });
  var distinctiveAltHits = distinctive.filter(function(t){
    return hasPhrase(altFold, t); }).length;
  var distinctiveUrlHits = distinctive.filter(function(t){
    return hasPhrase(urlFold, t); }).length;
  var distinctiveHits = distinctive.filter(function(t){
    return hasPhrase(altFold, t) || hasPhrase(urlFold, t); }).length;
  var producerTokensImg = tokens(identity.producer).filter(function(t){
    return !genericImg[t]; });
  var hostText = (hostOf(c.page.url) + " " + hostOf(c.url))
    .replace(/[^a-z0-9]/g, "");
  var producerHit = producerTokensImg.some(function(t){
    return hasPhrase(hay, t) || hostText.indexOf(t) !== -1;
  });
  var grapeHit = knownGrapes.some(function(g){ return hasPhrase(hay, g); });
  var pageHost = hostOf(c.page.url), imgHost = hostOf(c.url);
  var trustedHost = isProducerHost(c.page.url, identity) ||
    isProducerHost(c.url, identity) ||
    BOTTLE_HOSTS.some(function(h){
      return pageHost === h || pageHost.slice(-h.length - 1) === "." + h ||
        imgHost === h || imgHost.slice(-h.length - 1) === "." + h;
    });
  if (!distinctive.length && !producerTokensImg.length) return -1;
  /* An og/JSON-LD image on a trusted exact-product page may have an
     opaque file name; that page match is its identity evidence. */
  var exactPageImage = (c.kind === "og" || c.kind === "jsonld") &&
    trustedHost && (c.pageScore || 0) >= 20;
  if (!producerHit && !distinctiveHits && !exactPageImage) return -1;
  if (producerTokensImg.length && !producerHit && !trustedHost)
    return -1;
  if (!producerTokensImg.length && !trustedHost && distinctiveHits < 2 &&
      !(distinctiveHits >= 1 && grapeHit)) return -1;
  if (c.kind === "imagesearch" && knownGrapes.length && !grapeHit &&
      distinctiveHits < 2 && !producerHit) return -1;""",
    ),
    # Score on distinctive hits, not generic ones.
    (
        "  score += altHits * 14 + urlHits * 8;",
        "  score += distinctiveAltHits * 14 + distinctiveUrlHits * 8;",
    ),
    # Wide lifestyle shots penalised harder; very wide downloads cut.
    (
        "    else if (dw > dh * 1.5) score -= 40;",
        "    else if (dw > dh * 1.3) score -= 40;",
    ),
    (
        "        if (w < 100 || h < 140 || w / h > 2.2 || h / w > 6) throw new Error(\"shape\");",
        "        if (w < 100 || h < 140 || w / h > 2.0 || h / w > 6) throw new Error(\"shape\");",
    ),
    # Image search and lookup refuse implausible identities.
    (
        "function findBraveImageDetailed(identity, maxQueries, opts){\n"
        "  var base = [identity.producer, identity.name].filter(Boolean).join(\" \");",
        "function findBraveImageDetailed(identity, maxQueries, opts){\n"
        "  if (!identityPlausibleForLookup(identity))\n"
        "    return Promise.resolve({ official: null, searched: false,\n"
        "      candidateCount: 0 });\n"
        "  var base = [identity.producer, identity.name].filter(Boolean).join(\" \");",
    ),
    (
        "function lookupWine(identity, opts){\n"
        "  opts = opts || {};",
        "function lookupWine(identity, opts){\n"
        "  opts = opts || {};\n"
        "  /* Never search UI text or a sentence, and never attach\n"
        "     details or an image to one. */\n"
        "  if (!identityPlausibleForLookup(identity))\n"
        "    return Promise.resolve({ fields: {}, facts: [], findings: [],\n"
        "      officialPhoto: null, officialSource: null,\n"
        "      officialSourceUrl: null, officialLabel: null,\n"
        "      lookupAt: todayISO(), resultCount: 0, implausible: true });",
    ),
    # Form: screenshot-aware messages.
    (
        """    var frag = labelFragmentIdentity(parsed);
    if (frag){
      paintFormPulled("The label only read in part — I could make out: " +
        frag.fragmentLines.join(" · ") + ". Searching with that…");
      return runFormLookup(false, { identity: frag, forcePicker: true });
    }
    paintFormPulled("The label didn't read clearly" + (parsed.lines && parsed.lines.length ? " — I could make out: " + parsed.lines.slice(0, 3).join(" · ") + "." : ".") + " Type the name and producer, then tap Auto-fill from the web.");""",
        """    var frag = labelFragmentIdentity(parsed);
    if (frag){
      paintFormPulled((parsed.screenshotLike
        ? "That looks like a screenshot of the app rather than the bottle, but I could make out: "
        : "The label only read in part — I could make out: ") +
        frag.fragmentLines.join(" · ") + ". Searching with that…");
      return runFormLookup(false, { identity: frag, forcePicker: true });
    }
    paintFormPulled(parsed.screenshotLike
      ? "That looks like a screenshot of the app rather than the bottle. Take or choose a photo of the label itself, or type the name and producer, then tap Auto-fill from the web."
      : "The label didn't read clearly" + (parsed.lines && parsed.lines.length ? " — I could make out: " + parsed.lines.slice(0, 3).join(" · ") + "." : ".") + " Type the name and producer, then tap Auto-fill from the web.");""",
    ),
    # Form: a fresh photo re-reads when the fields hold UI nonsense.
    (
        """  /* A fresh label photo on a blank form is read and looked up automatically,
     just like the main Scan button. */
  if ($("#wine-form").elements.name.value.trim()) return;""",
        """  /* A fresh label photo on a blank form is read and looked up automatically,
     just like the main Scan button. A form holding UI nonsense from
     a screenshot scan is treated as blank: the junk name/producer
     and any image pulled for it are cleared and the new photo is
     read, instead of the nonsense surviving because the name field
     happened to be non-empty. */
  var formEl = $("#wine-form");
  if (formEl.elements.name.value.trim() &&
      identityPlausibleForLookup(formIdentity())) return;
  if (formEl.elements.name.value.trim()){
    formEl.elements.name.value = "";
    if (producerLooksLikeUi(formEl.elements.producer.value) ||
        labelLineIsUi(formEl.elements.producer.value))
      formEl.elements.producer.value = "";
    formState.officialPhoto = null; formState.officialSource = null;
    formState.officialSourceUrl = null; formState.officialLabel = null;
    formState.facts = []; formState.findings = [];
    formState.lookupKey = "";
    paintFormPhoto();
  }""",
    ),
    # Auto-fill guards (form direct + picker route + shop).
    (
        """function runFormLookupDirect(force, presetIdentity){
  var identity = presetIdentity || formIdentity();
  if (!identity.name){""",
        """function runFormLookupDirect(force, presetIdentity){
  var identity = presetIdentity || formIdentity();
  if (identity.name && !identity.fragment &&
      !identityPlausibleForLookup(identity)){
    paintFormPulled("That name looks like app text rather than a wine, so I have not searched it. Correct the name and producer, then tap Auto-fill from the web.");
    $("#wine-form").elements.name.focus();
    return Promise.resolve(null);
  }
  if (!identity.name){""",
    ),
    (
        """  var identity = opts.identity || formIdentity();
  if (!identity.name){
    toast("Add the wine name first, then auto-fill.");""",
        """  var identity = opts.identity || formIdentity();
  if (identity.name && !identity.fragment &&
      !identityPlausibleForLookup(identity)){
    paintFormPulled("That name looks like app text rather than a wine, so I have not searched it. Correct the name and producer, then tap Auto-fill from the web.");
    $("#wine-form").elements.name.focus();
    return Promise.resolve(null);
  }
  if (!identity.name){
    toast("Add the wine name first, then auto-fill.");""",
    ),
    (
        """function runShopLookup(){
  var v = shopValues();
  if (!v.name){""",
        """function runShopLookup(){
  var v = shopValues();
  if (v.name && !identityPlausibleForLookup(v)){
    paintShopPulled("That name looks like app text rather than a wine, so I have not searched it. Correct the name and producer, then tap Look it up.");
    $("#shop-form").elements.name.focus();
    return Promise.resolve(null);
  }
  if (!v.name){""",
    ),
    # Shop: clear UI nonsense before filling from a fresh scan, and
    # screenshot-aware messages.
    (
        """    var parsed = parseLabelText(result.text, result);
    shopParsed = parsed;""",
        """    var parsed = parseLabelText(result.text, result);
    shopParsed = parsed;
    var shopEl = $("#shop-form");
    if (shopEl.elements.name.value.trim() &&
        !identityPlausibleForLookup(shopValues())){
      shopEl.elements.name.value = "";
      if (producerLooksLikeUi(shopEl.elements.producer.value) ||
          labelLineIsUi(shopEl.elements.producer.value))
        shopEl.elements.producer.value = "";
    }""",
    ),
    (
        """      var frag = labelFragmentIdentity(parsed);
      if (frag){
        paintShopPulled("The label only read in part — I could make out: " +""",
        """      var frag = labelFragmentIdentity(parsed);
      if (frag){
        paintShopPulled((parsed.screenshotLike
          ? "That looks like a screenshot of the app rather than the bottle, but I could make out: "
          : "The label only read in part — I could make out: ") +""",
    ),
    (
        """      paintShopPulled("The label didn't read clearly — tap the right lines above to set the name and producer, then tap Look it up.");""",
        """      paintShopPulled(parsed.screenshotLike
        ? "That looks like a screenshot of the app rather than the bottle. Take or choose a photo of the label itself, or type the name and producer, then tap Look it up."
        : "The label didn't read clearly — tap the right lines above to set the name and producer, then tap Look it up.");""",
    ),
    # Shop OCR line buttons never offer UI lines.
    (
        """  var lines = String(text||"").split(/\\n+/).map(function(s){return s.trim();})
    .filter(function(s){ return s.length>2 && /[A-Za-zÀ-ÿ]/.test(s); });""",
        """  var lines = String(text||"").split(/\\n+/).map(function(s){return s.trim();})
    .filter(function(s){ return s.length>2 && /[A-Za-zÀ-ÿ]/.test(s) &&
      !labelLineIsUi(s); });""",
    ),
    # Web-title candidates reject UI/sentence titles.
    (
        """  if (t.length < 4 || t.length > 64 || t.split(" ").length < 2) return null;""",
        """  if (t.length < 4 || t.length > 64 || t.split(" ").length < 2) return null;
  if (labelLineIsUi(t) || wineNameLooksLikeSentence(t)) return null;""",
    ),
]


def main():
    root = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(".")
    page = root / "public" / "index.html"
    html = page.read_text(encoding="utf-8")
    if "patch-ocr-ui-chrome" in html or "LABEL_UI_PHRASES" in html:
        print(f"{page}: already patched, skipping")
        return 0
    for i, (old, new) in enumerate(EDITS, 1):
        count = html.count(old)
        if count != 1:
            print(f"EDIT {i}: anchor found {count} times, expected 1")
            print(old[:300])
            return 1
        html = html.replace(old, new)
    page.write_text(html, encoding="utf-8")
    print(f"{page}: {len(EDITS)} edits applied")
    return 0


if __name__ == "__main__":
    sys.exit(main())
