<!--
File: CHANGELOG.md | Version: 1.0.0 | Created: 2026-12-14T22:46:19-04:00
Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created)
Version history: 1.0.0 2026-12-14T22:46:19-04:00 First change log entry.
-->
# Change log

All notable changes to this project. Versions follow MAJOR.MINOR.PATCH. The data format has its own version (`data_format_version`) so older exported settings still import (brief 4.10).

## 1.0.0 (2026-12-14T22:46:19-04:00)

First slice for review. Not published yet.

- Added 6 SSDs (PCIe M.2, SATA 2.5", USB external) and 6 PCIe x16 video cards, with specs, current price, list price, 1-year high/low/average, rating and review count.
- Added about 384 Amazon US price change points taken from public pricehistory.app tracker pages (source and page date kept per product).
- Added a summary page per category with a 0-10 value score, parameter checkboxes and a Top 10/20/30/50/All dropdown (use case 2.1).
- Added one page per product: image, specs, 1-year price chart, spider graph with checkbox parameters, and a "next likely low" outlook (use case 2.3).
- Added a price history comparison page for up to 6 products, with the date of each lowest price (use case 2.2).
- Added a settings page that saves choices in the browser, with export and import (brief 3.1).
- Added automated checks (Python and Node) and a GitHub Actions workflow that runs them on every pull request and deploys to GitHub Pages only after a merge to main.
- Phone-first layout, light and dark themes, skip link, keyboard focus and 44px touch targets (brief 4.11).

Known gaps: no SATA M.2 drive and no Samsung T7 yet; two products' tracker pages are over 30 days old and are flagged "stale" on the pages.

<!-- Last updated: 2026-12-14T22:46:19-04:00 | Version 1.0.0 | Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created) -->
