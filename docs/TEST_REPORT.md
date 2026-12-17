# Test report (17 December 2026, Linux, Python 3.13)

`pytest`: **67 passed, 0 failed**. `actionlint`: workflow passes. All sample announcements are invented.

| Requirement | Result | Kind of test |
|---|---|---|
| Matching Tébessa notice detected; other wilaya and unrelated title rejected | passed | unit |
| Arabic, French, title variants | passed | unit |
| Master's (Information Systems) and ambiguous eligibility | passed | unit |
| Missing deadline / positions | passed | unit |
| Duplicates sent once; update alert; failed source; retry of unsent alerts | passed | mock integration |
| State kept between runs | passed | mock + local git remote (not GitHub) |
| PDF text; French and Arabic OCR | passed | real tools, generated files (clean scans) |
| Telegram formatting, retry, token not leaked, owner-only commands | passed | mock |
| Git ignore rules | passed | real git |
| Workflow definition | passed | static check (not executed) |
| Unreachable sites do not crash a real run | passed | `run --dry-run` with all 8 sites blocked |

## Not tested
| Item | Why |
|---|---|
| Any scraper against a live website | build environment had no access to these sites |
| Real Telegram delivery | no bot token; api.telegram.org not reachable |
| GitHub Actions run, secrets, state push | needs your GitHub account |
| Windows / PowerShell commands | no Windows machine |
| Poor-quality real scans, complex PDF tables | no real samples |
