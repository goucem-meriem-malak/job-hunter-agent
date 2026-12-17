# Tébessa Job Hunter

![Python](https://img.shields.io/badge/python-3.11%2B-blue) ![License](https://img.shields.io/badge/license-MIT-green) ![Cost](https://img.shields.io/badge/cost-free%20tier-brightgreen)

Watches public recruitment announcements for IT grades (مهندس دولة في الإعلام الآلي and related)
in the Wilaya of Tébessa, Algeria, checks the diploma conditions, and sends Arabic alerts to Telegram.

[Features](#features) · [Architecture](#architecture) · [Sources](#sources) · [Eligibility](#eligibility) · [Deployment](#deployment) · [Limitations](#known-limitations)

## Objectives
- Replace manual checking of many sites with one alert channel.
- Never hide a possible opportunity, and never assume a diploma equivalence.
- Run at no cost, without a personal computer switched on.



## Features
- Arabic and French normalisation, title variants, typo tolerance
- HTML, RSS/Atom and PDF reading, with Tesseract OCR for scans
- Location check: assignment, institution, several wilayas, national, or elsewhere
- Extraction of positions, deadline, qualification excerpt, conditions
- Duplicate detection across sites, update alerts, deadline reminders, daily summary, source-failure alerts
- Commands `/start /help /status /latest /test`, answered at the next scheduled run

## Architecture
```
registry -> fetcher (robots.txt, rate limit, retries) -> HTML / RSS / PDF+OCR
         -> classifier -> eligibility -> deduplication -> SQLite -> Telegram Bot API
GitHub Actions (cron) runs it; the database lives on a one-commit `monitor-state` branch.
```
Stack: Python, requests, BeautifulSoup, pdfplumber, Poppler, Tesseract, SQLite, GitHub Actions. No AI service.

## Sources
Official and secondary sites are listed with their verification status in [docs/SOURCES.md](docs/SOURCES.md).
A source in the registry is **not** proof that it works: check with `python main.py probe`.

## Monitoring and filtering logic
1. Listing links are filtered by recruitment words; result lists and round-ups are skipped.
2. Each new page (and attached PDF) is read. Known announcements are re-checked about once a day.
3. Pages without an IT grade are dropped, as are those clearly assigned to another wilaya.
4. National notices that do not name a wilaya are kept and labelled for verification.
5. Announcements older than `MAX_AGE_DAYS` or past a stated deadline are stored silently.

## Eligibility
Profile: Master's degree in Computer Science, Information Systems (rules in `processing/eligibility.py`).

| Result | Meaning |
|---|---|
| `ELIGIBLE` | A Master in computer science, or in information systems, is explicitly accepted |
| `POTENTIALLY_ELIGIBLE` | Only an engineer diploma "or equivalent" is named, or conditions are unclear |
| `NOT_ELIGIBLE` | Internal competition, technician-only grade, or a Master restricted to other specialties |

The result is an automated reading, not a legal opinion.

## Example notification (fictional data)
```
🚨 إعلان توظيف جديد — ولاية تبسة
🏛 المؤسسة: مديرية اختبارية لولاية تبسة
💼 الرتبة: مهندس دولة في الإعلام الآلي
📊 عدد المناصب: 2
⏳ آخر أجل لإيداع الملفات: غير محدد
مدى توافق الشهادة: ✅ مؤهلة (ELIGIBLE)
🔗 المصدر: https://example.org/announcement
```

## Usage
```bash
pip install -r requirements.txt
cp .env.example .env              # fill in your own values
python main.py probe              # which sources respond
python main.py run --dry-run      # print alerts, send nothing
python main.py test-telegram
python main.py classify notice.pdf
python main.py run
```
Other commands: `sources`, `status`, `summary`. OCR needs `tesseract` (with `ara`, `fra`) and `poppler-utils`.

Settings (environment): `REMINDER_DAYS`, `MAX_AGE_DAYS`, `MAX_ITEMS_PER_SOURCE`, `OCR_ENABLED`, `DB_PATH`.

## Deployment
| Option | Verdict |
|---|---|
| GitHub Actions cron, private repo | **Chosen**: no server, no card, secrets store included |
| Always-on free hosting | Often needs a card or sleeps when idle |
| Actions artifacts / cache for state | Expire or get evicted |

- Schedule: `17 */3 * * *` (UTC). Scheduled runs can be delayed or occasionally dropped; this is not real time.
- GitHub Free includes a monthly allowance for private repositories (about 2,000 standard Linux minutes). At 8 runs a day and a few minutes each, expected use is well below it. Without a payment method, runs stop when the allowance is used up.
- State: `scripts/state.sh` force-pushes a single commit holding `state.db`; a concurrency group prevents overlapping runs. This is practical persistence, not a backup.
- Add repository secrets `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`, then run the workflow manually once.

## Project layout
```
main.py  config.py  pipeline.py
sources/  scrapers/  processing/  notifications/  storage/
scripts/state.sh   tests/   docs/   .github/workflows/monitor.yml
```

## Security
- Secrets come only from the environment; the token is never written to logs or errors.
- Keep the repository **private**: the state branch holds your history. The workflow refuses to run in a public repository.
- Commands from other chats are ignored. Downloads are size and time limited. No login, CAPTCHA or access-control bypass.

## Known limitations
- Live scraping must be verified after deployment; layouts change and some sites may block GitHub's servers.
- Facebook, newspaper-only and noticeboard announcements are not covered.
- Extraction is rule-based. Tables, unusual wording and OCR can produce mistakes, so read the official notice.
- Deadlines marked تقديري are computed from the web publication date and ignore public holidays.
- The municipality list is editable in `processing/geography.py`; names that are also common words need "بلدية" before them.

## Contributing
Add a test with a short sample for every parsing change, and run `pip install -r requirements-dev.txt && pytest`.

## License
MIT, see [LICENSE](LICENSE).
