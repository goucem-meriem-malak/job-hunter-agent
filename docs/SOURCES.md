# Source coverage

Checked on 16 December 2026. **No scraper has yet been run against a live site**: the build
environment could not open network connections to them. "Page read" means a research tool could
read the page, which shows the site is public but does not prove the parser works on its HTML.
Run `python main.py probe` (or the workflow with command `probe`) to get the real status.

| Source | Type | Coverage | Read during research | Automated | Live-tested | Main risk |
|---|---|---|---|---|---|---|
| jobs4dz, Tébessa page | secondary | Tébessa + national | page read | yes | no | layout change; secondary summaries |
| SFN Emploi, Tébessa | secondary | Tébessa | page read | yes | no | low posting frequency |
| jobs4dz, public service | secondary | national | link only | yes | no | high volume |
| Tawothif DZ (home) | secondary | national | one article read | yes | no | home page may not list everything |
| University of Tébessa, employment | official | Tébessa | link only | yes | no | titles without recruitment words are skipped |
| University of Tébessa, news | official | Tébessa | link only | yes | no | same |
| DGFP competitions page | official | national | **no** (robots.txt unreadable) | retried each run | no | may block foreign servers |
| wilaya-tebessa.dz | official | Tébessa | **no** (robots.txt unreadable) | retried each run | no | may be down |
| concours-algerie.com | secondary | national | no (server error) | disabled | no | - |
| mfa.gov.dz article | official | national | no (server error) | disabled | no | no listing page |
| Wilaya of Tébessa Facebook | official | Tébessa | not opened | **manual** | no | automated collection not permitted |

Frequency for automated sources: every 3 hours (GitHub may delay runs).

## Not covered
Facebook pages, newspaper-only notices, noticeboards, concours-fonction-publique.gov.dz (the
research tool did not open it and no public listing was confirmed), ANEM/Wassit, and the websites
of individual hospitals and directorates (no stable listing page was found). Aggregators are relied
on to republish these, so **a notice can be missed**.

## Adding a source
Add a `Source(...)` line in `sources/registry.py` (`kind="html"` or `"rss"`), then run `probe`.
