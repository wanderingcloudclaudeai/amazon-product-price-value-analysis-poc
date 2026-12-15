/*
File: assets/app.js
Version: 1.0.0
Data format version: 1.0.0
Created: 2026-12-14T22:46:19-04:00
Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created)
Version history:
  1.0.0  2026-12-14T22:46:19-04:00  First release: ranking filter, settings with export and import,
                                     price history charts, spider graphs, compare page.
Purpose: all page behaviour for the Amazon product value comparison site. No outside libraries,
so the pages work from GitHub Pages and from a local folder.
*/
(function (root) {
  "use strict";                                                     // catch common mistakes

  var SETTINGS_KEY = "apvc.settings";                                // localStorage key for saved settings
  var DATA_FORMAT_VERSION = "1.0.0";                                 // settings layout version this code writes
  var COLORS = ["#1f6feb", "#cf222e", "#1a7f37", "#9a6700", "#8250df", "#bf3989"]; // line colours, distinct for colour-blind users
  var SVGNS = "http://www.w3.org/2000/svg";                          // SVG namespace for createElementNS

  // ---------------------------------------------------------------------------
  // Pure helpers (no page access). These are tested by tests/test_app.js.
  // ---------------------------------------------------------------------------

  // Default settings built from the parameter list in the data file.
  function defaultSettings(data) {
    var params = {};                                                  // category -> list of ticked keys
    Object.keys(data.params).forEach(function (cat) {
      params[cat] = data.params[cat].filter(function (p) { return p.default; }).map(function (p) { return p.key; });
    });
    return { data_format_version: DATA_FORMAT_VERSION, category: "SSD", topN: 10, params: params, theme: "auto" };
  }

  // Upgrade a settings object from an older data format version, then fill any gaps from defaults.
  function migrateSettings(obj, data) {
    var def = defaultSettings(data);                                  // fresh defaults
    if (!obj || typeof obj !== "object") return def;                  // nothing usable: use defaults
    var out = JSON.parse(JSON.stringify(obj));                        // work on a copy
    if (!out.data_format_version) {                                   // files from before versioning (0.x)
      if (out.selectedParams && !out.params) out.params = out.selectedParams; // old key name
      if (out.top && !out.topN) out.topN = out.top;                   // old key name
      out.data_format_version = DATA_FORMAT_VERSION;
    }
    var allowedTop = [0, 10, 20, 30, 50];                              // values the dropdown offers
    out.topN = allowedTop.indexOf(Number(out.topN)) >= 0 ? Number(out.topN) : def.topN;
    out.category = data.params[out.category] ? out.category : def.category;
    out.theme = ["auto", "light", "dark"].indexOf(out.theme) >= 0 ? out.theme : def.theme;
    var params = {};                                                  // keep only parameter keys that exist now
    Object.keys(data.params).forEach(function (cat) {
      var known = data.params[cat].map(function (p) { return p.key; });
      var given = (out.params && Array.isArray(out.params[cat])) ? out.params[cat].filter(function (k) { return known.indexOf(k) >= 0; }) : null;
      params[cat] = given && given.length ? given : def.params[cat];
    });
    out.params = params;
    out.data_format_version = DATA_FORMAT_VERSION;
    return out;
  }

  // Average of the 0-10 scores on the chosen keys. Missing scores are skipped.
  function valueScore(product, keys) {
    var vals = keys.map(function (k) { return product.scores[k]; }).filter(function (v) { return v !== null && v !== undefined; });
    if (!vals.length) return null;
    return Math.round(100 * vals.reduce(function (a, b) { return a + b; }, 0) / vals.length) / 100;
  }

  // Rank the products of one category by value score, best first, with optional filters.
  function rankProducts(data, category, keys, opts) {
    opts = opts || {};
    var list = data.products.filter(function (p) {
      if (p.category !== category) return false;
      if (opts.iface && p.interface !== opts.iface) return false;     // interface filter
      if (opts.maxPrice && p.measures.price_usd > opts.maxPrice) return false; // price ceiling
      return true;
    }).map(function (p) { return { product: p, score: valueScore(p, keys) }; });
    list.sort(function (a, b) {                                       // best score first, then cheaper first
      var sa = a.score === null ? -1 : a.score, sb = b.score === null ? -1 : b.score;
      return sb - sa || a.product.measures.price_usd - b.product.measures.price_usd;
    });
    var n = Number(opts.topN || 0);
    return n > 0 ? list.slice(0, n) : list;
  }

  // Turn listed price changes into chart points: each change gives the price before and after.
  function seriesFor(product, days, analysisDate) {
    var pts = [];
    product.points.forEach(function (c) { pts.push([c[0], c[1]]); pts.push([c[0], c[2]]); });
    if (product.measures.price_usd !== null) pts.push([product.as_of, product.measures.price_usd]);
    if (days > 0) {
      var end = new Date(analysisDate + "T00:00:00Z").getTime();
      var start = end - days * 86400000;
      pts = pts.filter(function (p) { var t = new Date(p[0] + "T00:00:00Z").getTime(); return t >= start && t <= end; });
    }
    return pts;
  }

  // CSV text for the ranking table.
  function rankingCsv(rows) {
    var q = function (s) { return '"' + String(s).replace(/"/g, '""') + '"'; };
    var lines = ["rank,id,brand,model,price_usd,low_1y_usd,value_score"];
    rows.forEach(function (r, i) {
      var p = r.product;
      lines.push([i + 1, p.id, q(p.brand), q(p.model), p.measures.price_usd, p.window_1y.low || "", r.score === null ? "" : r.score].join(","));
    });
    return lines.join("\n") + "\n";
  }

  // ---------------------------------------------------------------------------
  // Page helpers (need a browser).
  // ---------------------------------------------------------------------------

  function $(id) { return document.getElementById(id); }              // short element lookup
  function money(v) { return v === null || v === undefined ? "n/a" : "$" + Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function svgEl(tag, attrs, text) {                                  // create an SVG element
    var e = document.createElementNS(SVGNS, tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

  function loadSettings(data) {                                       // read saved settings, upgrading if needed
    var raw = null;
    try { raw = JSON.parse(root.localStorage.getItem(SETTINGS_KEY) || "null"); } catch (e) { raw = null; }
    return migrateSettings(raw, data);
  }
  function saveSettings(s) { root.localStorage.setItem(SETTINGS_KEY, JSON.stringify(s)); }
  function applyTheme(s) { document.documentElement.setAttribute("data-theme", s.theme || "auto"); }

  function download(name, text, type) {                               // offer a file download
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: type }));
    a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
  }

  function checkboxes(fieldset, params, ticked, prefix, onChange) {   // draw parameter checkboxes
    Array.prototype.slice.call(fieldset.querySelectorAll("label")).forEach(function (l) { l.remove(); });
    params.forEach(function (p) {
      var id = prefix + p.key;
      var lab = document.createElement("label");
      var box = document.createElement("input");
      box.type = "checkbox"; box.id = id; box.value = p.key; box.checked = ticked.indexOf(p.key) >= 0;
      box.addEventListener("change", onChange);
      lab.appendChild(box);
      lab.appendChild(document.createTextNode(" " + p.label + (p.dir === "low" ? " (lower is better)" : "")));
      fieldset.appendChild(lab);
    });
  }
  function tickedIn(fieldset) {
    return Array.prototype.slice.call(fieldset.querySelectorAll("input:checked")).map(function (b) { return b.value; });
  }

  // Line chart of one or more price series.
  function drawLines(svg, series, title) {
    clear(svg);
    var W = 720, H = 320, L = 64, R = 16, T = 16, B = 40;                // size and margins
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    var all = [];
    series.forEach(function (s) { s.points.forEach(function (p) { all.push(p); }); });
    if (!all.length) { svg.appendChild(svgEl("text", { x: W / 2, y: H / 2, "text-anchor": "middle", "class": "axis" }, "No recorded prices in this range")); return; }
    var ts = all.map(function (p) { return Date.parse(p[0] + "T00:00:00Z"); });
    var ps = all.map(function (p) { return p[1]; });
    var t0 = Math.min.apply(null, ts), t1 = Math.max.apply(null, ts);
    var p0 = Math.min.apply(null, ps), p1 = Math.max.apply(null, ps);
    if (t1 === t0) t1 = t0 + 86400000;
    var pad = (p1 - p0) * 0.08 || 10; p0 = Math.max(0, p0 - pad); p1 = p1 + pad;
    var x = function (t) { return L + (W - L - R) * (t - t0) / (t1 - t0); };
    var y = function (p) { return T + (H - T - B) * (1 - (p - p0) / (p1 - p0)); };
    svg.appendChild(svgEl("title", {}, title));
    for (var i = 0; i <= 4; i++) {                                    // horizontal grid lines with price labels
      var pv = p0 + (p1 - p0) * i / 4, yy = y(pv);
      svg.appendChild(svgEl("line", { x1: L, x2: W - R, y1: yy, y2: yy, "class": "grid" }));
      svg.appendChild(svgEl("text", { x: L - 6, y: yy + 4, "text-anchor": "end", "class": "axis" }, "$" + Math.round(pv)));
    }
    for (var j = 0; j <= 4; j++) {                                    // date labels along the bottom
      var tv = t0 + (t1 - t0) * j / 4;
      svg.appendChild(svgEl("text", { x: x(tv), y: H - 14, "text-anchor": "middle", "class": "axis" }, new Date(tv).toISOString().slice(0, 7)));
    }
    series.forEach(function (s, k) {
      if (!s.points.length) return;
      var d = s.points.map(function (p, n) { return (n ? "L" : "M") + x(Date.parse(p[0] + "T00:00:00Z")).toFixed(1) + " " + y(p[1]).toFixed(1); }).join(" ");
      svg.appendChild(svgEl("path", { d: d, fill: "none", stroke: s.color || COLORS[k % COLORS.length], "stroke-width": 2, "stroke-dasharray": k % 2 ? "6 3" : "" }));
      var low = s.points.reduce(function (a, b) { return b[1] < a[1] ? b : a; });   // mark the lowest price
      var dot = svgEl("circle", { cx: x(Date.parse(low[0] + "T00:00:00Z")), cy: y(low[1]), r: 5, fill: s.color || COLORS[k % COLORS.length] });
      dot.appendChild(svgEl("title", {}, s.name + " lowest " + money(low[1]) + " on " + low[0]));
      svg.appendChild(dot);
    });
  }

  // Spider (radar) graph of 0-10 scores.
  function drawRadar(svg, labels, values, name) {
    clear(svg);
    var S = 420, C = S / 2, Rad = 140, n = labels.length;
    svg.setAttribute("viewBox", "0 0 " + S + " " + S);
    svg.appendChild(svgEl("title", {}, "Spider graph for " + name));
    if (n < 3) { svg.appendChild(svgEl("text", { x: C, y: C, "text-anchor": "middle", "class": "axis" }, "Tick at least 3 parameters")); return; }
    var pt = function (i, v) { var a = -Math.PI / 2 + 2 * Math.PI * i / n; return [C + Rad * v / 10 * Math.cos(a), C + Rad * v / 10 * Math.sin(a)]; };
    [2, 4, 6, 8, 10].forEach(function (ring) {                        // rings at 2, 4, 6, 8 and 10
      var d = labels.map(function (_, i) { var q = pt(i, ring); return (i ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1); }).join(" ") + "Z";
      svg.appendChild(svgEl("path", { d: d, "class": "grid", fill: "none" }));
    });
    labels.forEach(function (lab, i) {                                // spokes and labels
      var e = pt(i, 10), t = pt(i, 11.8);
      svg.appendChild(svgEl("line", { x1: C, y1: C, x2: e[0], y2: e[1], "class": "grid" }));
      svg.appendChild(svgEl("text", { x: t[0], y: t[1], "text-anchor": t[0] < C - 5 ? "end" : (t[0] > C + 5 ? "start" : "middle"), "class": "axis" }, lab));
    });
    var d = values.map(function (v, i) { var q = pt(i, v === null ? 0 : v); return (i ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1); }).join(" ") + "Z";
    svg.appendChild(svgEl("path", { d: d, fill: COLORS[0], "fill-opacity": 0.25, stroke: COLORS[0], "stroke-width": 2 }));
  }

  function table(container, head, rows) {                             // simple accessible data table
    var h = "<table><thead><tr>" + head.map(function (c) { return '<th scope="col">' + c + "</th>"; }).join("") + "</tr></thead><tbody>";
    rows.forEach(function (r) { h += "<tr>" + r.map(function (c) { return "<td>" + c + "</td>"; }).join("") + "</tr>"; });
    container.innerHTML = h + "</tbody></table>";
  }
  function escHtml(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

  // ---------------------------------------------------------------------------
  // Page set-up
  // ---------------------------------------------------------------------------

  function initIndex(data, s) {
    var qs = new URLSearchParams(root.location.search);
    if (qs.get("category") && data.params[qs.get("category")]) s.category = qs.get("category");
    $("category").value = s.category; $("topn").value = String(s.topN);
    function fillIface() {                                            // interface choices for the category
      var sel = $("iface"); sel.length = 1;
      var seen = {};
      data.products.forEach(function (p) { if (p.category === $("category").value && !seen[p.interface]) { seen[p.interface] = 1; sel.add(new Option(p.interface, p.interface)); } });
    }
    function draw() {
      var cat = $("category").value;
      var keys = tickedIn($("params"));
      var rows = rankProducts(data, cat, keys, { topN: Number($("topn").value), iface: $("iface").value, maxPrice: Number($("maxprice").value) || 0 });
      var tb = $("ranking").tBodies[0]; tb.innerHTML = "";
      rows.forEach(function (r, i) {
        var p = r.product, tr = tb.insertRow();
        tr.innerHTML = "<td>" + (i + 1) + '</td><td><a href="' + p.page + '">' + escHtml(p.brand + " " + p.model) + "</a>" +
          (p.stale ? ' <span class="badge">older price</span>' : "") + '<br><span class="muted">' + escHtml(p.interface) + "</span></td><td>" +
          money(p.measures.price_usd) + "</td><td>" + money(p.window_1y.low) + "</td><td>" + (r.score === null ? "n/a" : r.score.toFixed(2)) + "</td>";
      });
      $("count").textContent = "Showing " + rows.length + " of " + data.products.filter(function (p) { return p.category === cat; }).length +
        " products, ranked on " + keys.length + " parameters.";
      root._lastRows = rows;
    }
    function onCat() { checkboxes($("params"), data.params[$("category").value], s.params[$("category").value], "p-", draw); fillIface(); draw(); }
    ["topn", "iface"].forEach(function (id) { $(id).addEventListener("change", draw); });
    $("maxprice").addEventListener("input", draw);
    $("category").addEventListener("change", onCat);
    $("dl-json").addEventListener("click", function () { download("products_v" + data.version + ".json", JSON.stringify(data, null, 1), "application/json"); });
    $("dl-csv").addEventListener("click", function () { download("ranking_" + $("category").value + ".csv", rankingCsv(root._lastRows || []), "text/csv"); });
    onCat();
  }

  function initProduct(data, s) {
    var id = document.querySelector("[data-product]").getAttribute("data-product");
    var p = data.products.filter(function (q) { return q.id === id; })[0];
    function hist() {
      var days = Number($("range").value);
      var pts = seriesFor(p, days, data.analysis_date);
      drawLines($("history"), [{ name: p.model, points: pts, color: COLORS[0] }], "Price history for " + p.brand + " " + p.model);
      var rows = p.points.slice().reverse().filter(function (c) { return days === 0 || pts.some(function (q) { return q[0] === c[0]; }); })
        .map(function (c) { return [c[0], money(c[1]), money(c[2])]; });
      table($("history-table"), ["Date", "Price before", "Price after"], rows);
    }
    var params = data.params[p.category];
    function spider() {
      var keys = tickedIn($("spider-params"));
      var chosen = params.filter(function (q) { return keys.indexOf(q.key) >= 0; });
      drawRadar($("spider"), chosen.map(function (q) { return q.label; }), chosen.map(function (q) { return p.scores[q.key]; }), p.model);
      table($("spider-table"), ["Parameter", "Value", "Score (0-10)"], chosen.map(function (q) {
        var v = p.measures[q.key]; return [q.label, v === null || v === undefined ? "n/a" : v + " " + q.unit, p.scores[q.key] === null ? "n/a" : p.scores[q.key].toFixed(1)];
      }));
    }
    checkboxes($("spider-params"), params, s.params[p.category], "sp-", spider);
    $("range").addEventListener("change", hist);
    hist(); spider();
  }

  function initCompare(data, s) {
    $("c-category").value = s.category;
    function boxes() {
      var cat = $("c-category").value, f = $("c-products");
      Array.prototype.slice.call(f.querySelectorAll("label")).forEach(function (l) { l.remove(); });
      data.products.filter(function (p) { return p.category === cat; }).forEach(function (p, i) {
        var lab = document.createElement("label"), box = document.createElement("input");
        box.type = "checkbox"; box.value = p.id; box.checked = i < 3;
        box.addEventListener("change", function () { if (tickedIn(f).length > 6) box.checked = false; draw(); });
        lab.appendChild(box); lab.appendChild(document.createTextNode(" " + p.brand + " " + p.model)); f.appendChild(lab);
      });
      draw();
    }
    function draw() {
      var ids = tickedIn($("c-products")), days = Number($("c-range").value);
      var chosen = data.products.filter(function (p) { return ids.indexOf(p.id) >= 0; });
      var series = chosen.map(function (p, k) { return { name: p.brand + " " + p.model, points: seriesFor(p, days, data.analysis_date), color: COLORS[k % COLORS.length] }; });
      drawLines($("compare"), series, "Price history comparison");
      table($("c-table"), ["Line", "Product", "Lowest in range", "Date", "Current"], series.map(function (sr, k) {
        var low = sr.points.length ? sr.points.reduce(function (a, b) { return b[1] < a[1] ? b : a; }) : [null, null];
        return ['<span class="swatch" style="background:' + sr.color + '"></span>' + (k % 2 ? "dashed" : "solid"), escHtml(sr.name), money(low[1]), low[0] || "n/a", money(chosen[k].measures.price_usd)];
      }));
    }
    $("c-category").addEventListener("change", boxes);
    $("c-range").addEventListener("change", draw);
    boxes();
  }

  function initSettings(data, s) {
    function fill(st) {
      $("s-category").value = st.category; $("s-topn").value = String(st.topN); $("s-theme").value = st.theme;
      Object.keys(data.params).forEach(function (cat) { checkboxes($("s-params-" + cat), data.params[cat], st.params[cat], "s-" + cat + "-", function () {}); });
    }
    function read() {
      var st = { data_format_version: DATA_FORMAT_VERSION, category: $("s-category").value, topN: Number($("s-topn").value), theme: $("s-theme").value, params: {} };
      Object.keys(data.params).forEach(function (cat) { st.params[cat] = tickedIn($("s-params-" + cat)); });
      return migrateSettings(st, data);
    }
    $("settings").addEventListener("submit", function (e) { e.preventDefault(); var st = read(); saveSettings(st); applyTheme(st); $("s-status").textContent = "Settings saved in this browser."; });
    $("s-reset").addEventListener("click", function () { var st = defaultSettings(data); saveSettings(st); fill(st); applyTheme(st); $("s-status").textContent = "Settings reset to defaults."; });
    $("s-export").addEventListener("click", function () { download("apvc_settings_" + DATA_FORMAT_VERSION + ".json", JSON.stringify(read(), null, 1), "application/json"); });
    $("s-import").addEventListener("change", function (e) {
      var f = e.target.files[0]; if (!f) return;
      f.text().then(function (txt) {
        var st = migrateSettings(JSON.parse(txt), data); saveSettings(st); fill(st); applyTheme(st);
        $("s-status").textContent = "Settings imported and saved.";
      }).catch(function () { $("s-status").textContent = "That file could not be read as a settings file."; });
    });
    fill(s);
  }

  function start() {
    var data = root.PRODUCT_DATA;
    var s = loadSettings(data); applyTheme(s);
    var pageId = document.body.getAttribute("data-page");
    if (pageId === "index") initIndex(data, s);
    else if (pageId === "product") initProduct(data, s);
    else if (pageId === "compare") initCompare(data, s);
    else if (pageId === "settings") initSettings(data, s);
  }

  var api = { defaultSettings: defaultSettings, migrateSettings: migrateSettings, valueScore: valueScore, rankProducts: rankProducts, seriesFor: seriesFor, rankingCsv: rankingCsv };
  if (typeof module !== "undefined" && module.exports) module.exports = api;   // for node tests
  else { root.APVC = api; if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start(); }
})(typeof window !== "undefined" ? window : globalThis);
/* Last updated: 2026-12-14T22:46:19-04:00 | Version 1.0.0 | Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created) */
