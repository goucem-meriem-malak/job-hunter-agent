"""Source registry. `research_status` records what was checked while building the
project; live status is recorded in the database on every run (`main.py status`).

research_status:
  page-read     : page content was read with a research tool (the scraper itself has NOT been run on it)
  link-seen     : URL was found on a page that was read, the page itself was not opened
  unreachable   : the research tool could not read it (robots.txt or server error)
  manual        : not automated (login wall, social network or no public listing)
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    url: str
    kind: str                 # "html", "rss" or "manual"
    official: bool
    coverage: str             # "tebessa" or "national"
    languages: str
    priority: int             # 1 = highest
    research_status: str
    notes: str = ""
    enabled: bool = True
    frequency: str = "every 3 hours"


_J4 = "https://www.jobs4dz.com/"

SOURCES: list[Source] = [
    Source("univ-tebessa-jobs", "University of Tébessa - employment category",
           "https://www.univ-tebessa.dz/arab/category/توظيف/", "html", True, "tebessa", "ar", 1, "link-seen",
           "Official. Teacher recruitment uses a separate platform."),
    Source("univ-tebessa-news", "University of Tébessa - news",
           "https://www.univ-tebessa.dz/arab/news/", "html", True, "tebessa", "ar", 2, "link-seen"),
    Source("dgfp", "DGFP - competitions page", "https://www.dgfp.gov.dz/ar/concours.asp",
           "html", True, "national", "ar/fr", 1, "unreachable",
           "robots.txt unreadable during research; retried on every run."),
    Source("wilaya-tebessa", "Wilaya of Tébessa website", "http://wilaya-tebessa.dz/",
           "html", True, "tebessa", "ar/fr", 2, "unreachable", "robots.txt unreadable during research."),
    Source("jobs4dz-tebessa", "jobs4dz - Tébessa page",
           _J4 + "%D8%A7%D9%84%D8%AA%D9%88%D8%B8%D9%8A%D9%81-%D8%AD%D8%B3%D8%A8-%D8%A7%D9%84%D9%88%D9%84%D8%A7%D9%8A%D8%A7%D8%AA/%D8%AA%D8%A8%D8%B3%D8%A9",
           "html", False, "tebessa", "ar", 1, "page-read", "Also lists national competitions."),
    Source("jobs4dz-public", "jobs4dz - public service",
           _J4 + "%d8%a7%d9%84%d9%88%d8%b8%d9%8a%d9%81-%d8%a7%d9%84%d8%b9%d9%85%d9%88%d9%85%d9%8a/",
           "html", False, "national", "ar", 2, "link-seen"),
    Source("sfnemploi-tebessa", "SFN Emploi - Tébessa", "https://sfnemploi.com/wilaya/tebessa/",
           "html", False, "tebessa", "ar", 1, "page-read"),
    Source("tawothifdz", "Tawothif DZ", "https://tawothifdz.com/", "html", False, "national", "ar", 3,
           "link-seen", "An article on this site was read; the home listing was not."),
    Source("concours-algerie", "Concours Algérie", "https://concours-algerie.com/", "html", False,
           "national", "ar", 3, "unreachable", "Server error during research.", enabled=False),
    Source("mfa", "Ministry of Foreign Affairs announcements",
           "https://mfa.gov.dz/ar/unpublished-articles/recruitment-announcement-engineers-in-it-1",
           "manual", True, "national", "ar", 4, "unreachable", "Single article, no listing found.", enabled=False),
    Source("fb-wilaya", "Wilaya of Tébessa Facebook page", "https://www.facebook.com/WilayaTebessa00012/",
           "manual", True, "tebessa", "ar", 2, "manual", "Facebook terms forbid automated collection.",
           enabled=False, frequency="manual"),
]


def enabled_sources() -> list[Source]:
    return sorted((s for s in SOURCES if s.enabled and s.kind != "manual"), key=lambda s: s.priority)
