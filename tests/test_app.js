/*
File: tests/test_app.js
Version: 1.0.0
Created: 2026-12-14T22:46:19-04:00
Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created)
Version history:
  1.0.0  2026-12-14T22:46:19-04:00  First release: checks ranking, settings upgrade and chart series.
Run: node tests/test_app.js
*/
"use strict";
const assert = require("node:assert/strict");                       // built-in assertions
const path = require("node:path");                                  // paths
const data = require(path.join(__dirname, "..", "data", "products.json"));   // generated data
const app = require(path.join(__dirname, "..", "site", "assets", "app.js")); // page logic (pure parts)

// Defaults come from the parameter list.
const def = app.defaultSettings(data);
assert.equal(def.topN, 10);                                          // use case 2.1: base page shows 10
assert.ok(def.params.SSD.length >= 3 && def.params.GPU.length >= 3);

// An old (0.x) settings file without a version is upgraded.
const old = app.migrateSettings({ selectedParams: { SSD: ["price_per_tb", "not_a_param"] }, top: 20, category: "GPU" }, data);
assert.equal(old.data_format_version, "1.0.0");
assert.equal(old.topN, 20);
assert.deepEqual(old.params.SSD, ["price_per_tb"]);                  // unknown keys dropped
assert.deepEqual(old.params.GPU, def.params.GPU);                    // missing category filled from defaults
assert.equal(app.migrateSettings("junk", data).topN, 10);            // unreadable input gives defaults

// Ranking: top N, best first, scores between 0 and 10.
const keys = def.params.SSD;
const ranked = app.rankProducts(data, "SSD", keys, { topN: 3 });
assert.equal(ranked.length, 3);
for (let i = 1; i < ranked.length; i++) assert.ok(ranked[i - 1].score >= ranked[i].score);
ranked.forEach(r => assert.ok(r.score >= 0 && r.score <= 10));
assert.equal(app.rankProducts(data, "GPU", data.params.GPU.map(p => p.key), { topN: 0 }).length,
  data.products.filter(p => p.category === "GPU").length);           // "All" shows every product

// Chart series stays inside the window and ends with the current price.
const p = data.products[0];
const s = app.seriesFor(p, 365, data.analysis_date);
assert.ok(s.every(pt => pt[0] >= "2025-12-14" && pt[0] <= data.analysis_date));
assert.equal(app.seriesFor(p, 0, data.analysis_date).length, p.points.length * 2 + 1);

// CSV export has a header and one line per row.
assert.equal(app.rankingCsv(ranked).trim().split("\n").length, 4);
console.log("test_app.js: all checks passed");
/* Last updated: 2026-12-14T22:46:19-04:00 | Version 1.0.0 | Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created) */
