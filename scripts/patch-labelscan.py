#!/usr/bin/env python3
"""Apply the label-scan fix to public/index.html.

Craig's Prima Luna Frascati was read as producer "« Safari", name
"rr Ri Zine", and the app then searched the web for that gibberish.
Root cause, in three parts: (1) one Tesseract pass over the whole
photo, with a contrast stretch that washes out light-coloured print;
(2) the parser trusted the topmost lines as producer + name, so a
neck-capsule misread ("« Safari") became the producer while
"PRIMA LUNA" sat two lines below; (3) nothing checked whether the
read was plausible before auto-filling the form and firing the web
lookup.

The fix (code in scripts/snippets/labelscan.js):
- prepOcrImage gains an Otsu-threshold mode and a 4-element crop.
- Label reading runs several OCR passes (plain, Otsu, bottle-band
  crop at PSM 11), scores each on confident real words + wine
  vocabulary, and keeps the best; a strong early read stops early.
- parseLabelText strips junk tokens, scores lines, keeps descriptor
  lines out of the name, and skips a leading junk line when a
  stronger line follows.
- labelReadPlausible gates the auto-fill + auto-lookup: a weak or
  nonsensical read leaves the form blank and tells Craig to type the
  name, instead of searching for gibberish. The wine-list reader is
  untouched (still plain-text, two half-columns).

Style: same as scripts/patch-drinkers.py — idempotent, fail loudly on
a missing or ambiguous anchor. Function bodies are replaced by
brace-matching so the patch does not depend on pasting them.

Usage: python3 scripts/patch-labelscan.py
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(BASE, "public", "index.html")
SNIP = os.path.join(BASE, "scripts", "snippets")


def fail(msg):
    raise SystemExit("patch-labelscan: " + msg)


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


def replace_function(s, name, new_code, label):
    """Replace `function name(...) { ... }` by brace matching."""
    start = s.find("function " + name + "(")
    if start < 0:
        fail("function not found: " + label)
    brace = s.find("{", start)
    if brace < 0:
        fail("no body brace: " + label)
    depth = 0
    i = brace
    while i < len(s):
        ch = s[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    if depth != 0:
        fail("unbalanced braces in: " + label)
    return s[:start] + new_code.rstrip("\n") + s[i + 1:]


def section(snippet, marker):
    """Return the text between /*@@MARKER@@*/ and the next /*@@...@@*/."""
    start = snippet.find("/*@@" + marker + "@@*/")
    if start < 0:
        fail("snippet section missing: " + marker)
    start = snippet.find("\n", start) + 1
    nxt = snippet.find("/*@@", start)
    end = nxt if nxt >= 0 else len(snippet)
    return snippet[start:end].strip("\n")


def main():
    force = "--force" in sys.argv
    s = read(HTML)
    if "readLabelMultiPass" in s and not force:
        print("patch-labelscan: already applied")
        return 0
    snip = read(os.path.join(SNIP, "labelscan.js"))

    # --- prepOcrImage: Otsu mode + 4-element crop (replaces old fn) ---
    s = replace_function(s, "prepOcrImage",
                         section(snip, "PREP"), "prepOcrImage")

    # --- ocrWithTesseractDetailed: right after ocrWithTesseract ---
    s = replace_once(s,
        "function ocrWithTesseract(src, psm){\n"
        "  return loadTesseract().then(function(T){\n"
        "    return T.recognize(src, \"eng\", {\n"
        "      tessedit_pageseg_mode: String(psm || 6),\n"
        "      preserve_interword_spaces: \"1\"\n"
        "    });\n"
        "  }).then(function(r){ return r.data.text || \"\"; });\n}",
        "function ocrWithTesseract(src, psm){\n"
        "  return loadTesseract().then(function(T){\n"
        "    return T.recognize(src, \"eng\", {\n"
        "      tessedit_pageseg_mode: String(psm || 6),\n"
        "      preserve_interword_spaces: \"1\"\n"
        "    });\n"
        "  }).then(function(r){ return r.data.text || \"\"; });\n}\n"
        + section(snip, "DETAILED"),
        "ocrWithTesseractDetailed insert")

    # --- multi-pass helpers, right before readLabelText ---
    s = replace_once(s,
        "function readLabelText(photo, opts){",
        section(snip, "MULTIPASS") + "\nfunction readLabelText(photo, opts){",
        "multi-pass helpers insert")

    # --- readLabelText: multi-pass label branch (replaces old fn) ---
    s = replace_function(s, "readLabelText",
                         section(snip, "READLABEL"), "readLabelText")

    # --- parseLabelText: defensive parsing + plausibility (replaces old fn) ---
    s = replace_function(s, "parseLabelText",
                         section(snip, "PARSE"), "parseLabelText")

    # --- Frascati is a DOC region: add it so the label's region is found ---
    s = replace_once(s,
        '  ["Chianti","Italy"],["Barolo","Italy"],',
        '  ["Chianti","Italy"],["Frascati","Italy"],["Barolo","Italy"],',
        "REGIONS Frascati")

    # --- Scan button: gate the auto-fill + auto-lookup on plausibility ---
    s = replace_once(s,
        "    readLabelText(d).then(function(text){\n"
        "      if (seq !== formState.lookupSeq) return;\n"
        "      var parsed = parseLabelText(text);\n"
        "      var f = $(\"#wine-form\");\n"
        "      [\"name\",\"producer\",\"vintage\",\"region\",\"country\",\"grapes\"].forEach(function(k){\n"
        "        if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];\n"
        "      });\n"
        "      if (parsed.style && formState.styleAuto){\n"
        "        f.elements.style.value = parsed.style; paintFormPhoto();\n"
        "      }\n"
        "      if (!parsed.name){\n"
        "        paintFormPulled(\"The label could not be read clearly — type the name and producer, then tap Auto-fill from the web.\");\n"
        "        return;\n"
        "      }\n"
        "      toast(\"Label read: \" + [parsed.producer, parsed.name, parsed.vintage].filter(Boolean).join(\" \") + \".\");\n"
        "      return runFormLookup();\n"
        "    }).catch(function(){",
        "    readLabelText(d).then(function(result){\n"
        "      if (seq !== formState.lookupSeq) return;\n"
        "      var parsed = parseLabelText(result.text, result);\n"
        "      if (!labelReadPlausible(parsed, result)){\n"
        "        paintFormPulled(\"The label didn't read clearly\" + (parsed.lines && parsed.lines.length ? \" — I could make out: \" + parsed.lines.slice(0, 3).join(\" · \") + \".\" : \".\") + \" Type the name and producer, then tap Auto-fill from the web.\");\n"
        "        return;\n"
        "      }\n"
        "      var f = $(\"#wine-form\");\n"
        "      [\"name\",\"producer\",\"vintage\",\"region\",\"country\",\"grapes\"].forEach(function(k){\n"
        "        if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];\n"
        "      });\n"
        "      if (parsed.style && formState.styleAuto){\n"
        "        f.elements.style.value = parsed.style; paintFormPhoto();\n"
        "      }\n"
        "      toast(\"Label read: \" + [parsed.producer, parsed.name, parsed.vintage].filter(Boolean).join(\" \") + \".\");\n"
        "      return runFormLookup();\n"
        "    }).catch(function(){",
        "scan button gate")

    # --- Add-photo on the form: same gate ---
    s = replace_once(s,
        "  readLabelText(d).then(function(text){\n"
        "    if (seq !== formState.lookupSeq) return;\n"
        "    var parsed = parseLabelText(text);\n"
        "    var f = $(\"#wine-form\");\n"
        "    [\"name\",\"producer\",\"vintage\",\"region\",\"country\",\"grapes\"].forEach(function(k){\n"
        "      if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];\n"
        "    });\n"
        "    if (parsed.style && formState.styleAuto){\n"
        "      f.elements.style.value = parsed.style; paintFormPhoto();\n"
        "    }\n"
        "    if (!parsed.name){\n"
        "      paintFormPulled(\"The label could not be read clearly — type the name and producer, then tap Auto-fill from the web.\");\n"
        "      return;\n"
        "    }\n"
        "    return runFormLookup();\n"
        "  }).catch(function(){",
        "  readLabelText(d).then(function(result){\n"
        "    if (seq !== formState.lookupSeq) return;\n"
        "    var parsed = parseLabelText(result.text, result);\n"
        "    if (!labelReadPlausible(parsed, result)){\n"
        "      paintFormPulled(\"The label didn't read clearly\" + (parsed.lines && parsed.lines.length ? \" — I could make out: \" + parsed.lines.slice(0, 3).join(\" · \") + \".\" : \".\") + \" Type the name and producer, then tap Auto-fill from the web.\");\n"
        "      return;\n"
        "    }\n"
        "    var f = $(\"#wine-form\");\n"
        "    [\"name\",\"producer\",\"vintage\",\"region\",\"country\",\"grapes\"].forEach(function(k){\n"
        "      if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];\n"
        "    });\n"
        "    if (parsed.style && formState.styleAuto){\n"
        "      f.elements.style.value = parsed.style; paintFormPhoto();\n"
        "    }\n"
        "    return runFormLookup();\n"
        "  }).catch(function(){",
        "form photo gate")

    # --- Scan in the shop: same gate (lines stay tappable to correct) ---
    s = replace_once(s,
        "  readLabelText(d).then(function(text){\n"
        "    if (seq !== shopSeq) return;\n"
        "    var parsed = parseLabelText(text);\n"
        "    shopParsed = parsed;\n"
        "    var f = $(\"#shop-form\");\n"
        "    [\"name\",\"producer\",\"vintage\"].forEach(function(k){\n"
        "      if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];\n"
        "    });\n"
        "    paintShop();\n"
        "    applyOcrText(text, true);\n"
        "    if (!shopValues().name){\n"
        "      paintShopPulled(\"The label could not be read clearly — type the name and producer, then tap Look it up.\");\n"
        "      return;\n"
        "    }\n"
        "    toast(\"Label read: \" + [parsed.producer, parsed.name, parsed.vintage].filter(Boolean).join(\" \") + \".\");\n"
        "    return runShopLookup();\n"
        "  }).catch(function(){",
        "  readLabelText(d).then(function(result){\n"
        "    if (seq !== shopSeq) return;\n"
        "    var parsed = parseLabelText(result.text, result);\n"
        "    shopParsed = parsed;\n"
        "    paintShop();\n"
        "    applyOcrText(result.text, true);\n"
        "    if (!labelReadPlausible(parsed, result)){\n"
        "      paintShopPulled(\"The label didn't read clearly — tap the right lines above to set the name and producer, then tap Look it up.\");\n"
        "      return;\n"
        "    }\n"
        "    var f = $(\"#shop-form\");\n"
        "    [\"name\",\"producer\",\"vintage\"].forEach(function(k){\n"
        "      if (parsed[k] && !f.elements[k].value.trim()) f.elements[k].value = parsed[k];\n"
        "    });\n"
        "    paintShop();\n"
        "    toast(\"Label read: \" + [parsed.producer, parsed.name, parsed.vintage].filter(Boolean).join(\" \") + \".\");\n"
        "    return runShopLookup();\n"
        "  }).catch(function(){",
        "shop photo gate")

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(s)
    print("patch-labelscan: applied to public/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
