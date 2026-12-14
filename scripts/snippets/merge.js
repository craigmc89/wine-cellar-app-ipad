/* ---------- merge on load (data safety) ---------- */
/* The cellar can exist in three snapshots at once: the server copy
   (/api/state), the IndexedDB copy and the localStorage copy. The old
   load let the server snapshot overwrite both device copies before
   they were even read, so a fuller on-device cellar (for example
   wines added before the database existed) was destroyed by opening
   the app. Now the snapshots are union-merged by wine id instead:
   every wine present in any copy survives, and where the same id
   exists in more than one copy, the copy from the snapshot with the
   newest savedAt wins (ties go to the server, then IndexedDB, then
   localStorage — the order the snapshots are passed in). Wines with
   no id cannot be matched across copies, so they are taken only from
   the newest snapshot rather than duplicated. After merging, save()
   pushes the merged cellar back to the server and rewrites the
   device copies, so all three converge. Known trade-off: a wine
   deleted on one device can reappear if another device still holds
   an older copy containing it — keeping bottles is preferred over
   propagating deletions. */
var serverSnapshot = null; /* {savedAt, wines} from /api/state, if any */
function mergeSnapshots(snapshots){
  var sources = snapshots.filter(function(s){ return s && Array.isArray(s.wines); });
  if (!sources.length) return null;
  var ordered = sources.slice().sort(function(a, b){
    return (+b.savedAt || 0) - (+a.savedAt || 0);
  });
  var byIdMap = {}, order = [], noId = [];
  ordered.forEach(function(src, srcIdx){
    src.wines.forEach(function(w){
      if (!w || typeof w !== "object") return;
      if (w.id == null || w.id === ""){ if (srcIdx === 0) noId.push(w); return; }
      if (!Object.prototype.hasOwnProperty.call(byIdMap, w.id)){
        byIdMap[w.id] = w;
        order.push(w.id);
      }
    });
  });
  return {
    wines: order.map(function(id){ return byIdMap[id]; }).concat(noId),
    savedAt: +ordered[0].savedAt || 0
  };
}
