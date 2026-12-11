/* ---------- iPad shell (this app only) ----------
   Persistent sidebar navigation + master–detail behaviour for the
   wine detail panel. Runs once, after the dashboard's own script
   (this block is inserted after it, before </body>). Below 768px the
   sidebar is hidden by CSS and the detail stays a normal overlay,
   so the phone layout is untouched. */
(function(){
  if (document.getElementById("ipad-nav")) return;

  var NAV = [
    { group: "Cellar" },
    { label: "All wines", filter: "all" },
    { label: "In the cellar", filter: "cellar" },
    { label: "Wishlist", filter: "wishlist" },
    { label: "Finished", filter: "finished" },
    { group: "Add a wine" },
    { label: "Scan a bottle", click: "btn-scan" },
    { label: "Scan barcode", click: "btn-barcode" },
    { label: "Scan in the shop", click: "btn-shop" },
    { label: "Scan a wine list", click: "btn-winelist" },
    { group: "Explore" },
    { label: "Open tonight", scroll: "tonight-h" },
    { label: "Bottles you may like", scroll: "recs-h" },
    { label: "Tasting history", scroll: "timeline-h" },
    { label: "Cellar value", scroll: "value-h" },
    { label: "Price watch", scroll: "watch-h" },
    { group: "App" },
    { label: "Backup", scroll: "backup-h" }
  ];

  var nav = document.createElement("nav");
  nav.id = "ipad-nav";
  nav.setAttribute("aria-label", "Wine cellar sections");
  var html = '<p class="ipad-brand">\uD83C\uDF77 Wine Cellar</p>'
    + '<p class="ipad-sub">iPad \u00B7 same cellar as your phone</p>'
    + '<p class="ipad-counts" id="ipad-counts">Loading your cellar\u2026</p>';
  NAV.forEach(function(item, i){
    if (item.group) { html += '<p class="ipad-group">' + item.group + '</p>'; return; }
    html += '<button type="button" class="ipad-link" data-ipad-nav="' + i + '">' + item.label + '</button>';
  });
  html += '<p class="ipad-foot">One shared cellar \u2014 wines you add here show up on your phone too, once the database is connected.</p>';
  nav.innerHTML = html;
  document.body.insertBefore(nav, document.body.firstChild);

  function setCurrent(btn){
    var links = nav.querySelectorAll(".ipad-link");
    for (var i = 0; i < links.length; i++) links[i].removeAttribute("aria-current");
    if (btn) btn.setAttribute("aria-current", "true");
  }
  function scrollToId(id){
    var el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  NAV.forEach(function(item, i){
    if (item.group) return;
    var btn = nav.querySelector('[data-ipad-nav="' + i + '"]');
    if (!btn) return;
    btn.addEventListener("click", function(){
      if (item.filter) {
        var chip = document.querySelector('#chips .chip[data-filter="' + item.filter + '"]');
        if (chip) chip.click();
        setCurrent(btn);
        scrollToId("wine-grid");
      } else if (item.click) {
        var target = document.getElementById(item.click);
        if (target) target.click();
      } else if (item.scroll) {
        setCurrent(btn);
        scrollToId(item.scroll);
      }
    });
  });

  /* Cellar counts in the sidebar, kept in step with the stats. */
  var countsEl = document.getElementById("ipad-counts");
  function updateCounts(){
    var b = document.getElementById("st-bottles");
    var w = document.getElementById("st-wish");
    if (!countsEl || !b || !w) return;
    countsEl.innerHTML = "<b>" + (b.textContent || "\u2013") + "</b> in the cellar \u00B7 <b>"
      + (w.textContent || "\u2013") + "</b> on the wishlist";
  }
  updateCounts();
  var stats = document.querySelector(".stats");
  if (stats && window.MutationObserver) {
    new MutationObserver(updateCounts).observe(stats, { childList: true, characterData: true, subtree: true });
  }

  /* Master–detail: while the detail panel is open on a tablet, the
     bottle list beside it must stay scrollable. openOv() locks the
     body scroll (right for full-screen sheets); undo that only when
     the detail is the only sheet open. Any other open sheet keeps
     the lock, as it should. */
  var detail = document.getElementById("ov-detail");
  function wideEnough(){
    return window.matchMedia ? window.matchMedia("(min-width:768px)").matches : window.innerWidth >= 768;
  }
  function fixBodyScroll(){
    if (!detail) return;
    var otherOpen = false;
    var open = document.querySelectorAll(".overlay.open");
    for (var i = 0; i < open.length; i++) if (open[i].id !== "ov-detail") otherOpen = true;
    if (detail.classList.contains("open") && !otherOpen && wideEnough()) {
      document.body.style.overflow = "";
    }
  }
  if (detail && window.MutationObserver) {
    var ovs = document.querySelectorAll(".overlay");
    for (var j = 0; j < ovs.length; j++) {
      new MutationObserver(fixBodyScroll).observe(ovs[j], { attributes: true, attributeFilter: ["class"] });
    }
  }
  if (window.matchMedia) {
    var mq = window.matchMedia("(min-width:768px)");
    if (mq.addEventListener) mq.addEventListener("change", fixBodyScroll);
    else if (mq.addListener) mq.addListener(fixBodyScroll);
  }
})();
