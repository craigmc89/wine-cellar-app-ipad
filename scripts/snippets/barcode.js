
/* ---------- premium: barcode scanner ----------
   Reads a bottle barcode (EAN-8 / UPC-A / EAN-13) and looks the wine
   up on the server (/api/barcode), then opens the normal add form
   prefilled and runs the usual auto-fill for details, scores, the
   official image and price. Nothing is saved until Craig taps Save.
   Camera reading: the browser's own BarcodeDetector where it exists
   (Chrome / Edge); otherwise ZXing, loaded lazily from the same CDN
   the label reader already uses. If the camera can't be used at all,
   a photo of the barcode or typing the digits works instead. */
function eanCheck(code){
  code = String(code || "").replace(/\D/g, "");
  if (!/^\d{8}$|^\d{12}$|^\d{13}$/.test(code)) return false;
  var digits = code.split("").map(Number);
  var check = digits.pop();
  var sum = 0;
  for (var i = digits.length - 1, pos = 1; i >= 0; i--, pos++){
    sum += digits[i] * (pos % 2 === 1 ? 3 : 1);
  }
  return (10 - (sum % 10)) % 10 === check;
}
var barcodeStream = null, barcodeRaf = 0, barcodeReader = null,
    barcodeActive = false, barcodeDetector = null, zxingPromise = null;
function barcodeStatus(msg){ var el = $("#barcode-status"); if (el) el.textContent = msg || ""; }
function stopBarcodeCamera(){
  barcodeActive = false;
  if (barcodeRaf){ cancelAnimationFrame(barcodeRaf); barcodeRaf = 0; }
  if (barcodeReader){ try { barcodeReader.reset(); } catch(e){} barcodeReader = null; }
  if (barcodeStream){ barcodeStream.getTracks().forEach(function(t){ t.stop(); }); barcodeStream = null; }
  var v = $("#barcode-video"); if (v) v.srcObject = null;
  var view = $("#barcode-view"); if (view) view.classList.add("off");
}
/* Every way out of the sheet runs through closeOv, so wrap it once
   and the camera can never be left running behind the sheet. */
if (typeof closeOv === "function" && !closeOv.__barcodeWrapped){
  var _closeOvBarcode = closeOv;
  var _closeOvWrapped = function(id){
    if (id === "ov-barcode") stopBarcodeCamera();
    return _closeOvBarcode(id);
  };
  _closeOvWrapped.__barcodeWrapped = true;
  closeOv = _closeOvWrapped;
}
function loadZxing(){
  if (window.ZXing && ZXing.BrowserMultiFormatReader) return Promise.resolve();
  if (zxingPromise) return zxingPromise;
  zxingPromise = new Promise(function(resolve, reject){
    var s = document.createElement("script");
    s.src = "https://cdn.jsdelivr.net/npm/@zxing/library@0.21.3/umd/index.min.js";
    s.onload = function(){
      if (window.ZXing && ZXing.BrowserMultiFormatReader) resolve();
      else { zxingPromise = null; reject(new Error("barcode reader unavailable")); }
    };
    s.onerror = function(){ zxingPromise = null; reject(new Error("barcode reader download failed")); };
    document.head.appendChild(s);
  });
  return zxingPromise;
}
function resolveBarcode(code){
  barcodeStatus("Barcode " + code + " — looking it up…");
  return fetch("/api/barcode", { method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code: code })
  }).then(function(r){ return r.json(); }).then(function(j){
    if (j && j.ok && j.name){
      closeOv("ov-barcode");
      openForm(null, { list: "cellar",
        name: j.name || "", producer: j.producer || "", vintage: j.vintage || "",
        region: j.region || "", country: j.country || "", grapes: j.grapes || "",
        style: j.style || "" });
      toast("Barcode matched: " + [j.producer, j.name, j.vintage].filter(Boolean).join(" ") + " — details are being pulled in.");
      runFormLookup();
      return;
    }
    if (j && j.reason === "not-wine"){
      barcodeStatus("That barcode is " + (j.name || "a product") + " — not a wine. Try scanning the label instead, or add the wine by hand.");
      return;
    }
    barcodeStatus(j && j.message
      ? j.message
      : "No wine found for barcode " + code + " — try scanning the label, or add the wine by hand.");
  }).catch(function(){
    barcodeStatus("The barcode lookup could not reach the server — check the connection and try again.");
  });
}
function onBarcodeRead(raw){
  var code = String(raw || "").replace(/\D/g, "");
  if (!eanCheck(code)){
    barcodeStatus("That didn't read as a valid barcode — hold the bottle steady and try again.");
    return;
  }
  stopBarcodeCamera();
  resolveBarcode(code);
}
function scanBarcodeNative(video){
  function tick(){
    if (!barcodeActive) return;
    if (video.readyState >= 2 && barcodeDetector){
      barcodeDetector.detect(video).then(function(codes){
        if (!barcodeActive) return;
        if (codes && codes.length) { onBarcodeRead(codes[0].rawValue); return; }
        barcodeRaf = requestAnimationFrame(tick);
      }).catch(function(){
        if (barcodeActive) barcodeRaf = requestAnimationFrame(tick);
      });
    } else if (barcodeActive){
      barcodeRaf = requestAnimationFrame(tick);
    }
  }
  barcodeRaf = requestAnimationFrame(tick);
}
function startBarcodeCamera(){
  var view = $("#barcode-view");
  view.classList.remove("off");
  barcodeStatus("Starting the camera — point it at the barcode on the back of the bottle…");
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia){
    view.classList.add("off");
    barcodeStatus("This browser can't open the camera here — choose a photo of the barcode, or type the number below.");
    return;
  }
  /* Native detector first (Chrome / Edge): it reads straight off the
     live video. iPhone Safari has no native detector, so ZXing takes
     over there and opens the camera itself. */
  var useNative = false;
  try {
    if ("BarcodeDetector" in window){
      barcodeDetector = new BarcodeDetector({ formats: ["ean_13", "ean_8", "upc_a", "upc_e"] });
      useNative = true;
    }
  } catch(e){ barcodeDetector = null; }
  if (useNative){
    navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false }).then(function(stream){
      if (!barcodeActive){ stream.getTracks().forEach(function(t){ t.stop(); }); return; }
      barcodeStream = stream;
      var v = $("#barcode-video"); v.srcObject = stream;
      return v.play().then(function(){ scanBarcodeNative(v); });
    }).catch(function(e){
      view.classList.add("off");
      barcodeStatus(e && e.name === "NotAllowedError"
        ? "Camera access was blocked — allow the camera for this site, or choose a photo of the barcode / type the number instead."
        : "The camera couldn't be opened — choose a photo of the barcode, or type the number below.");
    });
    return;
  }
  loadZxing().then(function(){
    if (!barcodeActive) return;
    barcodeReader = new ZXing.BrowserMultiFormatReader();
    barcodeStatus("Point the camera at the barcode on the back of the bottle…");
    barcodeReader.decodeFromVideoDevice(null, "barcode-video", function(result, err){
      if (!barcodeActive) return;
      if (result) onBarcodeRead(result.getText());
      /* err is set on most frames while nothing is in view yet; ignore it. */
    });
  }).catch(function(){
    view.classList.add("off");
    barcodeStatus("The live barcode reader couldn't load — choose a photo of the barcode, or type the number below.");
  });
}
function decodeBarcodePhoto(file){
  if (!file) return;
  barcodeStatus("Reading the barcode from the photo…");
  var url = URL.createObjectURL(file);
  function done(){ URL.revokeObjectURL(url); }
  function fail(){
    done();
    barcodeStatus("No barcode could be read from that photo — try a closer, sharper photo, or type the number below.");
  }
  if ("BarcodeDetector" in window){
    var det = null;
    try { det = new BarcodeDetector({ formats: ["ean_13", "ean_8", "upc_a", "upc_e"] }); } catch(e){}
    if (det){
      var src = window.createImageBitmap ? createImageBitmap(file) : Promise.reject(new Error("no bitmap"));
      Promise.resolve(src).then(function(bmp){
        return det.detect(bmp).then(function(codes){
          if (bmp.close) bmp.close();
          done();
          if (codes && codes.length) onBarcodeRead(codes[0].rawValue);
          else fail();
        });
      }).catch(fail);
      return;
    }
  }
  loadZxing().then(function(){
    var reader = new ZXing.BrowserMultiFormatReader();
    return reader.decodeFromImageUrl(url).then(function(result){
      done();
      onBarcodeRead(result.getText());
    }).catch(fail);
  }).catch(fail);
}
function openBarcodeSheet(){
  barcodeActive = true;
  var wrap = $("#barcode-manual-wrap"); if (wrap) wrap.hidden = true;
  var input = $("#barcode-manual"); if (input) input.value = "";
  barcodeStatus("");
  openOv("ov-barcode");
  startBarcodeCamera();
}
$("#btn-barcode").addEventListener("click", function(){
  if (!ensureReady()) return;
  openBarcodeSheet();
});
$("#btn-barcode-photo").addEventListener("click", function(){
  stopBarcodeCamera();
  $("#file-barcode").click();
});
$("#file-barcode").addEventListener("change", function(){
  var f = this.files && this.files[0];
  this.value = "";
  if (f) decodeBarcodePhoto(f);
});
$("#btn-barcode-manual").addEventListener("click", function(){
  stopBarcodeCamera();
  var wrap = $("#barcode-manual-wrap");
  wrap.hidden = false;
  barcodeStatus("Type the digits printed under the barcode.");
  var input = $("#barcode-manual");
  if (input) input.focus();
});
$("#btn-barcode-lookup").addEventListener("click", function(){
  var code = ($("#barcode-manual").value || "").replace(/\D/g, "");
  if (!eanCheck(code)){
    barcodeStatus("That doesn't look like a valid barcode number — check the digits and try again.");
    return;
  }
  resolveBarcode(code);
});
$("#barcode-manual").addEventListener("keydown", function(e){
  if (e.key === "Enter"){ e.preventDefault(); $("#btn-barcode-lookup").click(); }
});
