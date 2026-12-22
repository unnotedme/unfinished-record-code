// History of rights: filters, decade strip, title search and compact view.
// Without this script every entry stays visible and the decade bars are plain links to each decade.
(function () {
  var form = document.querySelector(".history-filters");
  var list = document.querySelector(".history");
  var strip = document.querySelector(".decade-strip");
  if (!form || !list) return;
  form.hidden = false;
  var each = function (xs, f) { Array.prototype.forEach.call(xs, f); };
  var selects = form.querySelectorAll("select");
  var search = form.querySelector('input[name="q"]');
  var compact = form.querySelector('input[name="compact"]');
  var decadeSel = form.querySelector('select[name="decade"]');
  var entries = Array.prototype.slice.call(list.querySelectorAll(".ev"));
  var groups = Array.prototype.slice.call(list.querySelectorAll(".decade"));
  var count = document.getElementById("history-count");
  var lang = document.documentElement.lang === "fr" ? "fr-CA" : "en-CA";
  var fold = function (s) { return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); };
  entries.forEach(function (e) { e._title = fold(e.querySelector("h3").textContent); });
  var links = strip ? Array.prototype.slice.call(strip.querySelectorAll("a[data-decade]")) : [];
  if (strip) strip.querySelector(".strip-hint").hidden = false;

  var params = new URLSearchParams(location.search);
  each(selects, function (s) {
    var v = params.get(s.name);
    if (v && s.querySelector('option[value="' + CSS.escape(v) + '"]')) s.value = v;
  });
  if (params.get("q")) search.value = params.get("q");
  if (params.get("view") === "compact") compact.checked = true;

  function matches(e, want, ignoreDecade) {
    return (ignoreDecade || !want.decade || e.getAttribute("data-decade") === want.decade) &&
           (!want.category || (" " + e.getAttribute("data-cats") + " ").indexOf(" " + want.category + " ") !== -1) &&
           (!want.kind || e.getAttribute("data-kind") === want.kind) &&
           (!want.q || e._title.indexOf(want.q) !== -1);
  }

  function apply() {
    var want = { q: fold(search.value.trim()) };
    each(selects, function (s) { want[s.name] = s.value; });
    var shown = 0, perDecade = {};
    entries.forEach(function (e) {
      var ok = matches(e, want, false);
      e.hidden = !ok;
      if (ok) shown++;
      if (matches(e, want, true)) {
        var d = e.getAttribute("data-decade"), c = want.category || (e.getAttribute("data-cats") || "").split(" ")[0];
        perDecade[d] = perDecade[d] || { n: 0, cats: {} };
        perDecade[d].n++;
        perDecade[d].cats[c] = (perDecade[d].cats[c] || 0) + 1;
      }
    });
    groups.forEach(function (g) { g.hidden = !g.querySelector(".ev:not([hidden])"); });
    var empty = document.querySelector(".history-empty");
    if (empty) empty.hidden = shown > 0;
    count.textContent = (shown === 1 ? count.getAttribute("data-template-one") : count.getAttribute("data-template"))
      .replace("{n}", shown.toLocaleString(lang));
    list.classList.toggle("compact", compact.checked);
    // the bars show what the other filters leave, so a decade can be compared with the rest
    var top = 1;
    Object.keys(perDecade).forEach(function (d) { top = Math.max(top, perDecade[d].n); });
    links.forEach(function (a) {
      var d = a.getAttribute("data-decade"), p = perDecade[d] || { n: 0, cats: {} };
      a.querySelector(".dbar").style.height = (p.n ? Math.max(4, Math.round(100 * p.n / top)) : 0) + "%";
      each(a.querySelectorAll(".seg"), function (s) { s.style.flexGrow = p.cats[s.getAttribute("data-cat")] || 0; });
      a.querySelector(".bar-n").textContent = p.n.toLocaleString(lang);
      var label = strip.getAttribute(p.n === 1 ? "data-label-one" : "data-label");
      if (label) a.setAttribute("aria-label", label.replace("{dec}", a.getAttribute("data-dec-label")).replace("{n}", p.n.toLocaleString(lang)));
      a.classList.toggle("empty", !p.n);
      if (want.decade === d) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
    });
    if (strip) strip.classList.toggle("filtered", !!want.decade);
    var q = new URLSearchParams();
    Object.keys(want).forEach(function (k) { if (want[k] && k !== "q") q.set(k, want[k]); });
    if (search.value.trim()) q.set("q", search.value.trim());
    if (compact.checked) q.set("view", "compact");
    history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q : "") + location.hash);
  }

  form.addEventListener("change", apply);
  var timer;
  search.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(apply, 150); });
  form.addEventListener("submit", function (e) { e.preventDefault(); });
  form.querySelector("button").addEventListener("click", function () {
    each(selects, function (s) { s.value = ""; });
    search.value = ""; compact.checked = false;
    apply();
  });

  // decade strip: choose a decade to filter to it, choose it again to show all; arrow keys move along the bars
  links.forEach(function (a, i) {
    a.addEventListener("click", function (ev) {
      ev.preventDefault();
      var d = a.getAttribute("data-decade");
      decadeSel.value = decadeSel.value === d ? "" : d;
      apply();
      list.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    });
    a.addEventListener("keydown", function (ev) {
      var j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: links.length - 1 }[ev.key];
      if (j === undefined) return;
      ev.preventDefault();
      links[Math.max(0, Math.min(links.length - 1, j))].focus();
    });
  });

  apply();
})();
