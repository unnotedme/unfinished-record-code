// Jurisdiction map: recolour the tiles by the chosen status and show details on hover or focus.
// Without this script each tile is a plain link showing how many laws and agencies are listed.
(function () {
  var map = document.querySelector(".jmap");
  if (!map) return;
  var modes = map.querySelector(".jmap-modes");
  var tiles = Array.prototype.slice.call(map.querySelectorAll(".tile"));
  var legends = Array.prototype.slice.call(map.querySelectorAll(".jmap-legend"));
  var detail = map.querySelector(".jmap-detail");
  modes.hidden = false;
  var params = new URLSearchParams(location.search);
  var start = params.get("show");
  if (start && modes.querySelector('input[value="' + CSS.escape(start) + '"]')) modes.querySelector('input[value="' + CSS.escape(start) + '"]').checked = true;

  function apply() {
    var mode = modes.querySelector("input:checked").value;
    tiles.forEach(function (a) {
      a.setAttribute("class", "tile st-" + a.getAttribute("data-st-" + mode));
      var val = a.querySelector(".t-val");   // tiles show a status word; the real map shows codes only
      if (val) val.textContent = a.getAttribute("data-val-" + mode);
    });
    legends.forEach(function (l) { l.hidden = l.getAttribute("data-mode") !== mode; });
    var q = new URLSearchParams(location.search);
    if (mode === (map.getAttribute("data-start") || "listed")) q.delete("show"); else q.set("show", mode);
    history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q : "") + location.hash);
  }

  // the details box repeats each tile's label for sighted readers; screen readers already hear it as the link name
  function show(a) {
    detail.textContent = "";
    var h = document.createElement("strong");
    h.textContent = a.getAttribute("data-name");
    var p = document.createElement("span");
    p.textContent = a.getAttribute("data-summary").replace(a.getAttribute("data-name") + ". ", "");
    detail.appendChild(h); detail.appendChild(p);
    detail.hidden = false;
  }
  function hide() { detail.hidden = true; }
  tiles.forEach(function (a) {
    a.addEventListener("mouseenter", function () { show(a); });
    a.addEventListener("focus", function () { show(a); });
    a.addEventListener("mouseleave", hide);
    a.addEventListener("blur", hide);
  });
  modes.addEventListener("change", apply);
  apply();
})();
