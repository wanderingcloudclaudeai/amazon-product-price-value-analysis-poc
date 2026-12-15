<!--
File: README.md | Version: 1.0.0 | Created: 2026-12-14T22:46:19-04:00
Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created)
Version history: 1.0.0 2026-12-14T22:46:19-04:00 Added how to build, test and publish.
-->
# amazon-product-price-value-analysis-poc
Amazon Product price and value Comparison with quality, price history, graphs, spider graphs

## What is here
| Path | What it holds |
|---|---|
| `data/raw/products.csv` | One row per product: specs, prices, rating, source links |
| `data/raw/price_points.csv` | Price changes per product (date, old price, new price) |
| `tools/build_site.py` | Builds `data/products.json` and every page in `site/` |
| `site/` | The static site (opens straight from the folder, no server needed) |
| `tests/` | Checks that run before anything is uploaded |
| `version.json` | App version, data format version and history |

## Build and test
```bash
python3 tools/build_site.py                 # rebuild data and pages
python3 -m unittest discover -s tests -v    # data, file and page checks
node tests/test_app.js                      # page logic checks
```

## Pages
- `site/index.html` summary and filter page (add `?category=GPU` for video cards)
- `site/product_comparison_[ItemNumber]_[SSD|GPU].html` one page per product
- `site/price_history_compare.html` price histories side by side
- `site/settings.html` saved choices, export and import

## Publishing
The workflow in `.github/workflows/pages.yml` runs the checks on every pull request and deploys `site/` to GitHub Pages only after a merge to `main`. In the repository settings, Pages must have Source set to GitHub Actions.

## Data sources
Prices and history come from public pricehistory.app pages that track Amazon US listings; each product keeps its source link and page date. Amazon is not affiliated with this project. Specs are from manufacturer data sheets.

<!-- Last updated: 2026-12-14T22:46:19-04:00 | Version 1.0.0 | Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created) -->
