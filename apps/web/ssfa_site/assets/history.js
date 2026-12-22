// Filter the history of rights by decade, category and kind. Without this script every entry stays visible.
(function () {
  var form = document.querySelector(".history-filters");
  var list = document.querySelector(".history");
  if (!form || !list) return;
  form.hidden = false;
  var selects = form.querySelectorAll("select");
  var entries = Array.prototype.slice.call(list.querySelectorAll(".ev"));
  var groups = Array.prototype.slice.call(list.querySelectorAll(".decade"));
  var count = document.getElementById("history-count");
  var template = count.getAttribute("data-template");
  var lang = document.documentElement.lang === "fr" ? "fr-CA" : "en-CA";
  var params = new URLSearchParams(location.search);
  Array.prototype.forEach.call(selects, function (s) {
    var v = params.get(s.name);
    if (v && s.querySelector('option[value="' + CSS.escape(v) + '"]')) s.value = v;
  });
  function apply() {
    var want = {};
    Array.prototype.forEach.call(selects, function (s) { want[s.name] = s.value; });
    var shown = 0;
    entries.forEach(function (e) {
      var ok = (!want.decade || e.getAttribute("data-decade") === want.decade) &&
               (!want.category || (" " + e.getAttribute("data-cats") + " ").indexOf(" " + want.category + " ") !== -1) &&
               (!want.kind || e.getAttribute("data-kind") === want.kind);
      e.hidden = !ok;
      if (ok) shown++;
    });
    groups.forEach(function (g) { g.hidden = !g.querySelector(".ev:not([hidden])"); });
    count.textContent = (shown === 1 ? count.getAttribute("data-template-one") : template).replace("{n}", shown.toLocaleString(lang));
    var q = new URLSearchParams();
    Object.keys(want).forEach(function (k) { if (want[k]) q.set(k, want[k]); });
    history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q : "") + location.hash);
  }
  form.addEventListener("change", apply);
  form.addEventListener("submit", function (e) { e.preventDefault(); });
  form.querySelector("button").addEventListener("click", function () {
    Array.prototype.forEach.call(selects, function (s) { s.value = ""; });
    apply();
  });
  apply();
})();
