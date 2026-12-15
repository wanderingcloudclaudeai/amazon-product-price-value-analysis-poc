<!--
File: CHANGELOG.md | Version: 1.0.1 | Created: 2026-12-14T22:46:19-04:00
Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created)
Version history: 1.0.0 2026-12-14T22:46:19-04:00 First change log entry. 1.0.1 2026-12-15T07:27:26-04:00 Price refresh entry.
-->
# Change log

All notable changes to this project. Versions follow MAJOR.MINOR.PATCH. The data format has its own version (`data_format_version`) so older exported settings still import (brief 4.10).

## 1.0.1 (2026-12-15T07:27:26-04:00)

Price refresh. Not published yet.

- Amazon could not be read in either browser, so current prices were checked on basketprice.com, which lists Amazon US prices with a verified time.
- Samsung 990 EVO Plus 2TB: $362.00 to $379.99 (verified 2026-12-14, sold by Amazon.com).
- WD_BLACK SN850X 1TB: $234.90 (March 2026) to $284.95 (verified 2026-12-15, third-party seller). No longer marked stale.
- GIGABYTE RX 9070 XT Gaming OC: $994.99 to $1,034.99 (verified 2026-12-15, sold by Amazon.com).
- Samsung 990 PRO 2TB: confirmed at $379.74 (verified 2026-12-14).
- Not listed on basketprice.com, so unchanged: Samsung 870 EVO 1TB, WD Blue SA510 2TB, SanDisk Extreme Portable 2TB (its listing there was older than ours), and five video cards. ASUS TUF RTX 5070 Ti stays marked stale (July 2026).
- Analysis date moved to 2026-12-15.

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

<!-- Last updated: 2026-12-15T07:27:26-04:00 | Version 1.0.1 | Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created) -->
