// Filter long lists as you type. Without this script every row stays visible.
// A box with data-index searches a JSON index of every record (all pages of "All records"), not only this page.
(function () {
  var box = document.querySelector(".filter");
  var input = document.getElementById("filter");
  var tables = document.querySelectorAll("table[data-filterable]");
  if (!box || !input || !tables.length) return;
  box.hidden = false;
  var rows = [];
  Array.prototype.forEach.call(tables, function (t) { rows = rows.concat(Array.prototype.slice.call(t.tBodies[0].rows)); });
  var count = document.getElementById("filter-count");
  var template = input.getAttribute("data-count-template");
  var lang = input.getAttribute("data-lang");
  var locale = lang === "fr" ? "fr-CA" : "en-CA";
  var indexUrl = input.getAttribute("data-index");
  var limit = parseInt(input.getAttribute("data-limit") || "300", 10);
  var index = null, results = null, pagers = document.querySelectorAll(".pager");
  function fold(s) { return s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  function show(n) { count.textContent = template.replace("{n}", n.toLocaleString(locale)); }
  function cell(tr, text) { var td = document.createElement("td"); td.textContent = text; tr.appendChild(td); return td; }
  function searchAll(words) {
    var body = tables[0].tBodies[0];
    if (!results) { results = document.createElement("tbody"); tables[0].appendChild(results); }
    results.textContent = "";
    if (!words.length) {
      results.hidden = true; body.hidden = false;
      Array.prototype.forEach.call(pagers, function (p) { p.hidden = false; });
      show(rows.length); return;
    }
    var found = index.filter(function (r) { return words.every(function (w) { return r.hay.indexOf(w) !== -1; }); });
    found.slice(0, limit).forEach(function (r) {
      var tr = document.createElement("tr"), td = document.createElement("td"), a = document.createElement("a");
      a.href = r[1]; a.textContent = r[0]; if (r[5]) a.lang = r[5];
      td.appendChild(a); tr.appendChild(td); cell(tr, r[2]); cell(tr, r[3]); cell(tr, r[4]);
      results.appendChild(tr);
    });
    body.hidden = true; results.hidden = false;
    Array.prototype.forEach.call(pagers, function (p) { p.hidden = true; });
    show(found.length);
    if (found.length > limit) count.textContent += " " + input.getAttribute("data-more").replace("{n}", limit.toLocaleString(locale));
  }
  function filterPage(words) {
    var shown = 0;
    rows.forEach(function (r) {
      var ok = words.every(function (w) { return r.getAttribute("data-search").indexOf(w) !== -1; });
      r.hidden = !ok;
      if (ok) shown++;
    });
    show(shown);
  }
  var timer;
  input.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      var words = fold(input.value).split(/\s+/).filter(Boolean);
      if (!indexUrl) return filterPage(words);
      if (index) return searchAll(words);
      fetch(indexUrl).then(function (r) { return r.json(); })
        .then(function (data) {
          data.forEach(function (r) { r.hay = fold(r[0] + " " + r[1] + " " + r[2] + " " + r[4]); });
          index = data; searchAll(fold(input.value).split(/\s+/).filter(Boolean)); })
        .catch(function () { indexUrl = null; filterPage(words); });
    }, 150);
  });
})();
