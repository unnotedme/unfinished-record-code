// Filter long lists as you type. Without this script every row stays visible.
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
  function fold(s) { return s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  var timer;
  input.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      var words = fold(input.value).split(/\s+/).filter(Boolean);
      var shown = 0;
      rows.forEach(function (r) {
        var hay = r.getAttribute("data-search");
        var ok = words.every(function (w) { return hay.indexOf(w) !== -1; });
        r.hidden = !ok;
        if (ok) shown++;
      });
      count.textContent = template.replace("{n}", shown.toLocaleString(lang === "fr" ? "fr-CA" : "en-CA"));
    }, 150);
  });
})();
