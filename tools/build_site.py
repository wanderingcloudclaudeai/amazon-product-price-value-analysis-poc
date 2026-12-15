# =============================================================================
# File:     tools/build_site.py
# Version:  1.0.0
# Created:  2026-12-14T22:46:19-04:00
# Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created)
#
# Version history:
#   1.0.0  2026-12-14T22:46:19-04:00  First release. Reads data/raw/*.csv, works out
#                                      price statistics, 0-10 scores and a best-value
#                                      outlook, then writes data/products.json and the
#                                      static site in site/.
#
# Purpose:
#   Build the Amazon product value comparison site from the raw data files.
#   Run from the repository root:   python3 tools/build_site.py
#   Output:
#     data/products.json                     machine-readable data (data format version)
#     site/assets/products_data.js           same data, loadable by the pages offline
#     site/index.html                        best-value filter page (base page, top 10)
#     site/settings.html                     saved selections and parameters
#     site/price_history_compare.html        compare price histories of several products
#     site/product_comparison_NNN_CAT.html   one page per product (brief item 1.10)
# =============================================================================

import csv                      # read the raw CSV files
import json                     # write products.json and the JS data file
import math                     # log10 for review counts
import statistics               # median for the outlook
import html                     # escape text placed into HTML
from datetime import date, timedelta   # date arithmetic for the one-year window
from pathlib import Path        # file paths that work on Windows and Linux

ROOT = Path(__file__).resolve().parent.parent          # repository root folder
RAW = ROOT / "data" / "raw"                            # raw input folder
SITE = ROOT / "site"                                   # generated site folder
VERSION_INFO = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))  # version record
VERSION = VERSION_INFO["version"]                      # site version, for example 1.0.0
DATA_FORMAT_VERSION = VERSION_INFO["data_format_version"]  # version of the data layout
RELEASED = VERSION_INFO["released"]                    # ISO date and time of this release
ANALYSIS_DATE = date.fromisoformat(VERSION_INFO["analysis_date"])  # end of the one-year window
COPYRIGHT = VERSION_INFO["copyright"]                  # copyright label from brief section 10.1
HISTORY = VERSION_INFO["history"]                      # list of releases for file headers

# -----------------------------------------------------------------------------
# Parameter definitions. Each parameter has a key, a label, a unit, a direction
# ("high" = bigger is better, "low" = smaller is better) and whether it is ticked
# by default on the spider graph and the filter page.
# -----------------------------------------------------------------------------
PARAMS = {
    "SSD": [
        {"key": "price_per_tb", "label": "Price per TB", "unit": "USD/TB", "dir": "low", "default": True},
        {"key": "seq_read_mbs", "label": "Read speed", "unit": "MB/s", "dir": "high", "default": True},
        {"key": "seq_write_mbs", "label": "Write speed", "unit": "MB/s", "dir": "high", "default": True},
        {"key": "tbw_per_tb", "label": "Endurance (TBW per TB)", "unit": "TBW/TB", "dir": "high", "default": True},
        {"key": "rating_10", "label": "Rating", "unit": "/10", "dir": "high", "default": True},
        {"key": "price_vs_1y_low", "label": "Price vs 1-year low", "unit": "x", "dir": "low", "default": True},
        {"key": "capacity_gb", "label": "Capacity", "unit": "GB", "dir": "high", "default": False},
        {"key": "price_usd", "label": "Price", "unit": "USD", "dir": "low", "default": False},
        {"key": "warranty_years", "label": "Warranty", "unit": "years", "dir": "high", "default": False},
        {"key": "review_count_log", "label": "Number of reviews (log)", "unit": "log10", "dir": "high", "default": False},
        {"key": "discount_pct", "label": "Discount off list", "unit": "%", "dir": "high", "default": False},
        {"key": "has_dram", "label": "DRAM cache", "unit": "yes=1", "dir": "high", "default": False},
    ],
    "GPU": [
        {"key": "perf_per_100usd", "label": "Performance per $100", "unit": "index/$100", "dir": "high", "default": True},
        {"key": "perf_index", "label": "Performance (estimate)", "unit": "RTX 5080=100", "dir": "high", "default": True},
        {"key": "vram_gb", "label": "Video memory", "unit": "GB", "dir": "high", "default": True},
        {"key": "board_power_w", "label": "Board power", "unit": "W", "dir": "low", "default": True},
        {"key": "rating_10", "label": "Rating", "unit": "/10", "dir": "high", "default": True},
        {"key": "price_vs_1y_low", "label": "Price vs 1-year low", "unit": "x", "dir": "low", "default": True},
        {"key": "price_usd", "label": "Price", "unit": "USD", "dir": "low", "default": False},
        {"key": "mem_bus_bits", "label": "Memory bus", "unit": "bits", "dir": "high", "default": False},
        {"key": "boost_mhz", "label": "Boost clock", "unit": "MHz", "dir": "high", "default": False},
        {"key": "warranty_years", "label": "Warranty", "unit": "years", "dir": "high", "default": False},
        {"key": "review_count_log", "label": "Number of reviews (log)", "unit": "log10", "dir": "high", "default": False},
        {"key": "discount_pct", "label": "Discount off list", "unit": "%", "dir": "high", "default": False},
    ],
}
CATEGORY_NAMES = {"SSD": "Solid state drives", "GPU": "Video cards (PCIe x16)"}  # display names


def read_csv(path):
    """Read a CSV file, skipping lines that start with '#' (header and footer comments)."""
    with open(path, encoding="utf-8", newline="") as fh:                 # open as UTF-8 text
        lines = [ln for ln in fh if not ln.startswith("#")]              # drop comment lines
    return list(csv.DictReader(lines))                                    # rows as dictionaries


def num(value):
    """Turn a CSV cell into a float, or None when it is empty or not a number."""
    try:
        return float(value) if value not in (None, "") else None          # empty cell -> None
    except ValueError:
        return None                                                       # text such as 'n/a'


def window_stats(points, current, as_of):
    """Price statistics for the 365 days that end on ANALYSIS_DATE.

    points  : list of (date, old_price, new_price) sorted oldest first
    current : current price from the tracker page
    as_of   : date of the tracker page
    Returns a dict with low, high, average, their dates and the number of observations.
    """
    start = ANALYSIS_DATE - timedelta(days=365)                           # first day of the window
    obs = []                                                              # (date, price) observations
    for d, old, new in points:                                            # each listed price change
        if start <= d <= ANALYSIS_DATE:                                   # only inside the window
            obs.append((d, old))                                          # price just before the change
            obs.append((d, new))                                          # price after the change
    if current is not None and start <= as_of <= ANALYSIS_DATE:
        obs.append((as_of, current))                                      # the tracker's current price
    if not obs:                                                           # nothing in the window
        return {"n": 0}
    low = min(obs, key=lambda o: (o[1], o[0]))                            # lowest price, earliest date on ties
    high = max(obs, key=lambda o: (o[1], o[0]))                           # highest price
    avg = sum(p for _, p in obs) / len(obs)                               # average of recorded prices
    return {"n": len(obs), "low": round(low[1], 2), "low_date": low[0].isoformat(),
            "high": round(high[1], 2), "high_date": high[0].isoformat(), "avg": round(avg, 2)}


def outlook(points, current, as_of):
    """Best-value outlook from price history (brief use cases 2.2 and 2.3).

    Method (a heuristic, not a guarantee):
      1. Trend: least-squares slope of recorded prices over the last 120 days.
      2. Drop months: months where a listed drop was 10% or more, counted over all history.
      3. Next window: the next calendar month after the analysis date that appears in the
         most common drop months; expected price = current price less the median size of
         those drops, but never below the lowest price of the last year (a drop that only
         undoes a short price spike would otherwise give an unrealistically low figure).
    Returns a dict that the product page shows as text.
    """
    recent = [(d, p) for d, o, n in points for p in (o, n) if (ANALYSIS_DATE - d).days <= 120]
    if current is not None:
        recent.append((as_of, current))                                   # include the current price
    slope_month = None                                                    # USD change per 30 days
    if len(recent) >= 3:
        xs = [(d - ANALYSIS_DATE).days for d, _ in recent]                # days relative to analysis date
        ys = [p for _, p in recent]                                       # prices
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)                     # means
        den = sum((x - mx) ** 2 for x in xs)                              # variance term
        if den:
            slope_month = 30 * sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    drops = [(d, (o - n) / o) for d, o, n in points if o and o > 0 and (o - n) / o >= 0.10]
    months = {}                                                           # month number -> list of drop sizes
    for d, pct in drops:
        months.setdefault(d.month, []).append(pct)
    next_month, expected, median_drop = None, None, None
    if months:
        ranked = sorted(months.items(), key=lambda kv: (-len(kv[1]), kv[0]))   # most drops first
        top = [m for m, v in ranked if len(v) == len(ranked[0][1])]       # all months tied for most drops
        after = sorted(top, key=lambda m: (m - ANALYSIS_DATE.month) % 12)  # next one in calendar order, this month first
        next_month = after[0]
        median_drop = statistics.median(months[next_month])               # typical drop size that month
        if current is not None:
            floor = window_stats(points, current, as_of).get("low") or 0  # lowest price of the last year
            expected = round(max(current * (1 - median_drop), floor), 2)  # typical drop, bounded by the 1-year low
    if slope_month is None:
        trend = "not enough recent data"
    elif current and abs(slope_month) / current < 0.02:
        trend = "flat"
    else:
        trend = "rising" if slope_month > 0 else "falling"
    label = None                                                          # for example "January 2027"
    if next_month:
        yr = ANALYSIS_DATE.year + (1 if next_month < ANALYSIS_DATE.month else 0)  # this month counts as upcoming
        label = f"{['January','February','March','April','May','June','July','August','September','October','November','December'][next_month - 1]} {yr}"
    n_points = len(points)
    confidence = "low" if n_points < 15 else ("medium" if n_points < 50 else "fair")
    return {"trend": trend, "slope_usd_per_30d": None if slope_month is None else round(slope_month, 2),
            "drop_months": {str(m): len(v) for m, v in sorted(months.items())},
            "next_window_month": next_month, "next_window_label": label, "median_drop_pct": None if median_drop is None else round(100 * median_drop, 1),
            "expected_price": expected, "confidence": confidence, "change_points": n_points}


def build_products():
    """Read the raw CSV files and return the list of product dictionaries."""
    rows = read_csv(RAW / "products.csv")                                 # one row per product
    pts = read_csv(RAW / "price_points.csv")                              # one row per price change
    by_id = {}                                                            # product id -> list of points
    for r in pts:
        by_id.setdefault(r["product_id"], []).append(
            (date.fromisoformat(r["date"]), float(r["old_price_usd"]), float(r["new_price_usd"])))
    products = []
    for r in rows:
        pid = f'{r["category"]}-{r["item_number"]}'                       # for example SSD-001
        points = sorted(by_id.get(pid, []))                               # oldest first
        cur = num(r["current_price_usd"])                                 # current price
        lst = num(r["list_price_usd"])                                    # list price
        as_of = date.fromisoformat(r["as_of"])                            # tracker page date
        w = window_stats(points, cur, as_of)                              # one-year statistics
        p = {
            "id": pid, "item_number": r["item_number"], "category": r["category"],
            "asin": r["asin"], "brand": r["brand"], "model": r["model"], "title": r["title"],
            "interface": r["interface"], "form_factor": r["form_factor"], "pcie": r["pcie"],
            "amazon_url": f'https://www.amazon.com/dp/{r["asin"]}',      # product page on Amazon US
            "image_url": r["image_url"] or None, "price_source_url": r["price_source_url"],
            "spec_source": r["spec_source"], "notes": r["notes"], "as_of": r["as_of"],
            "stale": (ANALYSIS_DATE - as_of).days > 30,                    # tracker page older than 30 days
            "page": f'product_comparison_{r["item_number"]}_{r["category"]}.html',  # brief item 1.10
            "raw": {k: num(r[k]) for k in ("capacity_gb", "seq_read_mbs", "seq_write_mbs", "tbw", "warranty_years",
                                            "vram_gb", "mem_bus_bits", "boost_mhz", "board_power_w", "perf_index",
                                            "current_price_usd", "list_price_usd", "high_price_usd", "low_price_usd",
                                            "avg_price_usd", "days_tracked", "rating_10", "review_count")},
            "text": {"nand_type": r["nand_type"], "dram": r["dram"], "memory_type": r["memory_type"]},
            "tracker": {"high": num(r["high_price_usd"]), "high_date": r["high_date"], "low": num(r["low_price_usd"]),
                        "low_date": r["low_date"], "avg": num(r["avg_price_usd"]), "days": num(r["days_tracked"])},
            "window_1y": w,
            "outlook": outlook(points, cur, as_of),
            "points": [[d.isoformat(), o, n] for d, o, n in points],
        }
        raw = p["raw"]
        m = {}                                                            # derived measures used for scoring
        m["price_usd"] = cur
        m["discount_pct"] = round(100 * (lst - cur) / lst, 2) if lst and cur and lst > cur else 0.0
        m["rating_10"] = raw["rating_10"]
        m["review_count_log"] = round(math.log10(raw["review_count"]), 3) if raw["review_count"] else None
        m["warranty_years"] = raw["warranty_years"]
        m["price_vs_1y_low"] = round(cur / w["low"], 3) if w.get("low") and cur else None
        if p["category"] == "SSD":
            tb = raw["capacity_gb"] / 1000 if raw["capacity_gb"] else None  # capacity in TB
            m["capacity_gb"] = raw["capacity_gb"]
            m["price_per_tb"] = round(cur / tb, 2) if tb and cur else None
            m["seq_read_mbs"], m["seq_write_mbs"] = raw["seq_read_mbs"], raw["seq_write_mbs"]
            m["tbw_per_tb"] = round(raw["tbw"] / tb, 1) if raw["tbw"] and tb else None
            m["has_dram"] = 1.0 if r["dram"].startswith("yes") else (0.0 if r["dram"].startswith("no") else None)
        else:
            m["perf_index"] = raw["perf_index"]
            m["perf_per_100usd"] = round(100 * raw["perf_index"] / cur, 3) if raw["perf_index"] and cur else None
            for k in ("vram_gb", "board_power_w", "mem_bus_bits", "boost_mhz"):
                m[k] = raw[k]
        p["measures"] = m
        products.append(p)
    return products


def score(products):
    """Add 0-10 scores. Each measure is scaled across its category: the worst product
    gets 0 and the best gets 10. Missing values stay None and are skipped in averages."""
    for cat, params in PARAMS.items():
        group = [p for p in products if p["category"] == cat]
        for prm in params:
            vals = [p["measures"].get(prm["key"]) for p in group if p["measures"].get(prm["key"]) is not None]
            lo, hi = (min(vals), max(vals)) if vals else (None, None)
            for p in group:
                v = p["measures"].get(prm["key"])
                if v is None:
                    s = None                                              # no data for this product
                elif hi == lo:
                    s = 10.0                                              # everyone equal: full marks
                else:
                    s = 10 * (v - lo) / (hi - lo)                         # 0 at the minimum, 10 at the maximum
                    if prm["dir"] == "low":
                        s = 10 - s                                        # smaller is better: flip
                p.setdefault("scores", {})[prm["key"]] = None if s is None else round(s, 2)
        for p in group:
            sel = [p["scores"][x["key"]] for x in params if x["default"] and p["scores"][x["key"]] is not None]
            p["default_value_score"] = round(sum(sel) / len(sel), 2) if sel else None


def header_comment(name, kind):
    """Version header placed at the start of every generated file (brief 4.4, 10.2)."""
    hist = "\n".join(f"  {h['version']}  {h['date']}  {h['summary']}" for h in HISTORY)
    body = (f"File: {name}\nVersion: {VERSION}\nData format version: {DATA_FORMAT_VERSION}\n"
            f"Created: {RELEASED}\n{COPYRIGHT}\nVersion history:\n{hist}\n"
            "Generated by tools/build_site.py. Edit the generator, not this file.")
    return f"<!--\n{body}\n-->\n" if kind == "html" else "/*\n" + body + "\n*/\n"


def footer_comment(kind):
    """Closing comment placed at the end of every generated file (brief 4.4, 10.2)."""
    body = f"Last updated: {RELEASED} | Version {VERSION} | {COPYRIGHT}"
    return f"\n<!-- {body} -->\n" if kind == "html" else f"\n/* {body} */\n"


def esc(s):
    """Escape text for safe use inside HTML."""
    return html.escape("" if s is None else str(s), quote=True)


def page(name, title, body, page_id):
    """Wrap page body in the shared layout: head, skip link, navigation and footer."""
    nav = [("index.html", "Best value"), ("price_history_compare.html", "Compare prices"), ("settings.html", "Settings")]
    links = "".join(f'<li><a href="{h}"{" aria-current=\"page\"" if h == name else ""}>{t}</a></li>' for h, t in nav)
    return (header_comment(name, "html") +
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>{esc(title)} | Amazon product value comparison</title>\n"
            "<link rel=\"stylesheet\" href=\"assets/style.css\">\n</head>\n"
            f"<body data-page=\"{page_id}\">\n<a class=\"skip\" href=\"#main\">Skip to content</a>\n"
            f"<header class=\"site\"><p class=\"brand\">Amazon product value comparison <span class=\"ver\">v{VERSION}</span></p>"
            f"<nav aria-label=\"Main\"><ul>{links}</ul></nav></header>\n"
            f"<main id=\"main\">\n{body}\n</main>\n"
            f"<footer class=\"site\"><p>{esc(COPYRIGHT)}</p>"
            f"<p>Version {VERSION}, released {RELEASED}. Data format version {DATA_FORMAT_VERSION}. "
            "Prices and ratings come from a public Amazon US price tracker (pricehistory.app) and may be out of date; check Amazon before buying. "
            "Amazon is a trademark of Amazon.com, Inc. This site is not affiliated with Amazon.</p></footer>\n"
            "<script src=\"assets/products_data.js\"></script>\n<script src=\"assets/app.js\"></script>\n"
            "</body>\n</html>" + footer_comment("html"))


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def product_page(p):
    """HTML for one product page: image, specs, price summary, price history, spider graph, outlook."""
    m, w, o, t = p["measures"], p["window_1y"], p["outlook"], p["tracker"]
    usd = lambda v: "n/a" if v is None else f"${v:,.2f}"                  # money format
    specs = []                                                            # rows of the specs table
    if p["category"] == "SSD":
        r = p["raw"]
        specs = [("Interface", p["interface"]), ("Form factor", p["form_factor"]), ("Capacity", f'{r["capacity_gb"]:.0f} GB'),
                 ("Sequential read", f'{r["seq_read_mbs"]:.0f} MB/s'), ("Sequential write", f'{r["seq_write_mbs"]:.0f} MB/s'),
                 ("Endurance", f'{r["tbw"]:.0f} TBW' if r["tbw"] else "not published"), ("Flash type", p["text"]["nand_type"]),
                 ("DRAM cache", p["text"]["dram"]), ("Warranty", f'{r["warranty_years"]:.0f} years'), ("Price per TB", usd(m["price_per_tb"]))]
    else:
        r = p["raw"]
        specs = [("Interface", p["interface"]), ("Cooler", p["form_factor"]), ("Video memory", f'{r["vram_gb"]:.0f} GB {p["text"]["memory_type"]}'),
                 ("Memory bus", f'{r["mem_bus_bits"]:.0f}-bit'), ("Boost clock", f'{r["boost_mhz"]:.0f} MHz'),
                 ("Board power", f'{r["board_power_w"]:.0f} W'), ("Performance (estimate)", f'{r["perf_index"]:.0f} (RTX 5080 = 100)'),
                 ("Performance per $100", f'{m["perf_per_100usd"]:.2f}'), ("Warranty", f'{r["warranty_years"]:.0f} years')]
    spec_rows = "".join(f"<tr><th scope=\"row\">{esc(a)}</th><td>{esc(b)}</td></tr>" for a, b in specs)
    img = (f'<img src="{esc(p["image_url"])}" alt="{esc(p["brand"] + " " + p["model"])}" width="320" height="320" loading="lazy" '
           'onerror="this.replaceWith(Object.assign(document.createElement(\'p\'),{className:\'noimg\',textContent:\'Image not available\'}))">'
           if p["image_url"] else '<p class="noimg">Image not available</p>')
    stale = (f'<p class="warn" role="note">The tracker page for this product was last updated on {esc(p["as_of"])}, '
             "so the current price may have changed.</p>") if p["stale"] else ""
    nm = o["next_window_month"]
    if nm:
        out_txt = (f'Listed drops of 10% or more happened most often in {MONTHS[nm - 1]}. '
                   f'The next likely best-value window is {o["next_window_label"]}, when a typical drop of {o["median_drop_pct"]}% '
                   f'would bring the price to about {usd(o["expected_price"])}.')
    else:
        out_txt = "The history shows no drops of 10% or more, so there is no seasonal pattern to go by."
    best = (f'The lowest recorded price in the year to {ANALYSIS_DATE.isoformat()} was {usd(w.get("low"))} on {esc(w.get("low_date"))}.'
            if w.get("n") else "No prices were recorded in the last year.")
    body = f"""
<article class="product" data-product="{esc(p["id"])}">
<p class="crumb"><a href="index.html?category={p["category"]}">{esc(CATEGORY_NAMES[p["category"]])}</a> / item {esc(p["item_number"])}</p>
<h1>{esc(p["brand"])} {esc(p["model"])}</h1>
<p class="sub">{esc(p["title"])}</p>
{stale}
<div class="grid2">
<figure class="pimg">{img}<figcaption><a href="{esc(p["amazon_url"])}" rel="noopener">View on Amazon (ASIN {esc(p["asin"])})</a></figcaption></figure>
<section aria-labelledby="price-h"><h2 id="price-h">Price</h2>
<dl class="kv">
<dt>Current price</dt><dd>{usd(m["price_usd"])} <span class="muted">(tracker page dated {esc(p["as_of"])})</span></dd>
<dt>List price</dt><dd>{usd(p["raw"]["list_price_usd"])}</dd>
<dt>Discount off list</dt><dd>{m["discount_pct"]:.1f}%</dd>
<dt>1-year low</dt><dd>{usd(w.get("low"))} on {esc(w.get("low_date", "n/a"))}</dd>
<dt>1-year high</dt><dd>{usd(w.get("high"))} on {esc(w.get("high_date", "n/a"))}</dd>
<dt>1-year average of recorded prices</dt><dd>{usd(w.get("avg"))}</dd>
<dt>All-time low (tracker)</dt><dd>{usd(t["low"])} on {esc(t["low_date"])}</dd>
<dt>Rating</dt><dd>{p["raw"]["rating_10"]:.1f} / 10 from {p["raw"]["review_count"]:,.0f} reviews <span class="muted">(tracker score)</span></dd>
</dl></section>
</div>
<section aria-labelledby="hist-h"><h2 id="hist-h">Price history</h2>
<div class="controls"><label for="range">Show</label>
<select id="range"><option value="365" selected>Last 12 months</option><option value="730">Last 24 months</option><option value="0">All recorded</option></select></div>
<figure><svg id="history" class="chart" role="img" aria-labelledby="hist-cap"></svg>
<figcaption id="hist-cap">Amazon US price changes listed by the tracker. Lines between listed changes are straight-line joins, not recorded prices.</figcaption></figure>
<details><summary>Price change table</summary><div id="history-table" class="tablewrap"></div></details>
</section>
<section aria-labelledby="best-h"><h2 id="best-h">Best value timing</h2>
<p>{best}</p>
<p>Recent trend (last 120 days): <strong>{esc(o["trend"])}</strong>{"" if o["slope_usd_per_30d"] is None else f' ({usd(o["slope_usd_per_30d"])} per 30 days)'}.</p>
<p>{out_txt}</p>
<p class="muted">This outlook is worked out from {o["change_points"]} listed price changes ({esc(o["confidence"])} confidence). It is a pattern from past prices, not a promise.</p>
</section>
<section aria-labelledby="spider-h"><h2 id="spider-h">Spider graph (0 to 10)</h2>
<p class="muted">Each value is scaled across the products in this category: 0 is the weakest, 10 the best. Tick parameters to add or remove them.</p>
<fieldset id="spider-params" class="checks"><legend>Parameters</legend></fieldset>
<figure><svg id="spider" class="chart spider" role="img" aria-labelledby="spider-cap"></svg><figcaption id="spider-cap">Spider graph of the ticked parameters.</figcaption></figure>
<div id="spider-table" class="tablewrap"></div>
</section>
<section aria-labelledby="spec-h"><h2 id="spec-h">Specifications</h2>
<table class="specs"><tbody>{spec_rows}</tbody></table>
<p class="muted">Sources: price and ratings from <a href="{esc(p["price_source_url"])}" rel="noopener">the tracker page</a>; specs from the {esc(p["spec_source"])}.{(" " + esc(p["notes"])) if p["notes"] else ""}</p>
</section>
</article>"""
    return page(p["page"], f'{p["brand"]} {p["model"]}', body, "product")


def index_page():
    """Best-value filter page (brief 1.8 and use case 2.1)."""
    body = """
<h1>Best value products</h1>
<p>Pick a category and the parameters that matter to you. Products are ranked by the average of their 0 to 10 scores on the ticked parameters.</p>
<form id="filter" class="panel" aria-describedby="filter-help">
<p id="filter-help" class="muted">Your choices are kept in this browser when you save them on the Settings page.</p>
<div class="row"><label for="category">Category</label>
<select id="category"><option value="SSD">Solid state drives</option><option value="GPU">Video cards (PCIe x16)</option></select>
<label for="topn">Show top</label>
<select id="topn"><option>10</option><option>20</option><option>30</option><option>50</option><option value="0">All</option></select></div>
<fieldset id="params" class="checks"><legend>Parameters</legend></fieldset>
<div class="row"><label for="iface">Interface</label><select id="iface"><option value="">Any</option></select>
<label for="maxprice">Max price (USD)</label><input id="maxprice" type="number" min="0" step="1" inputmode="numeric"></div>
</form>
<p id="count" role="status" aria-live="polite"></p>
<div class="tablewrap"><table id="ranking" class="rank"><caption>Ranking</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Product</th><th scope="col">Price</th><th scope="col">1-year low</th><th scope="col">Value score</th></tr></thead><tbody></tbody></table></div>
<p><button type="button" id="dl-json">Download data (JSON)</button> <button type="button" id="dl-csv">Download ranking (CSV)</button></p>
"""
    return page("index.html", "Best value", body, "index")


def settings_page():
    """Settings page (brief 3.1): saves selections in this browser, with export and import."""
    body = """
<h1>Settings</h1>
<form id="settings" class="panel">
<div class="row"><label for="s-category">Default category</label>
<select id="s-category"><option value="SSD">Solid state drives</option><option value="GPU">Video cards (PCIe x16)</option></select>
<label for="s-topn">Default top</label><select id="s-topn"><option>10</option><option>20</option><option>30</option><option>50</option><option value="0">All</option></select></div>
<fieldset id="s-params-SSD" class="checks"><legend>SSD parameters</legend></fieldset>
<fieldset id="s-params-GPU" class="checks"><legend>Video card parameters</legend></fieldset>
<div class="row"><label for="s-theme">Theme</label><select id="s-theme"><option value="auto">Match device</option><option value="light">Light</option><option value="dark">Dark</option></select></div>
<p><button type="submit">Save settings</button> <button type="button" id="s-reset">Reset to defaults</button></p>
</form>
<section class="panel"><h2>Back up or move your settings</h2>
<p><button type="button" id="s-export">Export settings file</button></p>
<p><label for="s-import">Import a settings file</label> <input id="s-import" type="file" accept="application/json,.json"></p>
<p class="muted">Settings files carry a data format version. Older files are upgraded when you import them.</p></section>
<p id="s-status" role="status" aria-live="polite"></p>
"""
    return page("settings.html", "Settings", body, "settings")


def compare_page():
    """Compare price histories of several products (use case 2.2)."""
    body = """
<h1>Compare price histories</h1>
<form class="panel"><div class="row"><label for="c-category">Category</label>
<select id="c-category"><option value="SSD">Solid state drives</option><option value="GPU">Video cards (PCIe x16)</option></select>
<label for="c-range">Show</label><select id="c-range"><option value="365" selected>Last 12 months</option><option value="730">Last 24 months</option><option value="0">All recorded</option></select></div>
<fieldset id="c-products" class="checks"><legend>Products (up to 6)</legend></fieldset></form>
<figure><svg id="compare" class="chart" role="img" aria-labelledby="c-cap"></svg><figcaption id="c-cap">Price histories of the ticked products. A dot marks each product's lowest price in the range.</figcaption></figure>
<div id="c-table" class="tablewrap"></div>
"""
    return page("price_history_compare.html", "Compare prices", body, "compare")


def main():
    products = build_products()                                           # read and compute
    score(products)                                                       # 0-10 scores
    data = {"data_format_version": DATA_FORMAT_VERSION, "version": VERSION, "released": RELEASED,
            "analysis_date": ANALYSIS_DATE.isoformat(), "copyright": COPYRIGHT,
            "categories": CATEGORY_NAMES, "params": PARAMS, "products": products}
    (ROOT / "data" / "products.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    js = header_comment("assets/products_data.js", "js") + "window.PRODUCT_DATA = " + json.dumps(data, ensure_ascii=False) + ";" + footer_comment("js")
    (SITE / "assets" / "products_data.js").write_text(js, encoding="utf-8")
    pages = {"index.html": index_page(), "settings.html": settings_page(), "price_history_compare.html": compare_page()}
    for p in products:
        pages[p["page"]] = product_page(p)
    for name, text in pages.items():
        (SITE / name).write_text(text, encoding="utf-8")
    print(f"Built {len(pages)} pages for {len(products)} products, version {VERSION}")


if __name__ == "__main__":
    main()

# =============================================================================
# Last updated: 2026-12-14T22:46:19-04:00
# Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created)
# =============================================================================
