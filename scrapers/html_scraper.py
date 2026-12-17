"""Listing and article extraction. Deliberately generic so layout changes break less."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from processing.normalizer import normalize

RECRUIT = [normalize(w) for w in (
    "توظيف", "توظف", "مسابقة", "مسابقات", "مناصب", "منصب", "مهندس", "recrutement", "concours", "recrute", "poste")]
SKIP = [normalize(w) for w in ("نتائج", "résultats", "جميع مسابقات", "امتحان مهني", "دكتوراه")]
NOISE = re.compile(r"related|sidebar|comment|share|widget|menu|breadcrumb|footer|newsletter|yarpp|jp-relatedposts|tags?-", re.I)


@dataclass
class Link:
    url: str
    title: str


@dataclass
class Article:
    title: str
    text: str
    published: str = ""
    pdf_links: list[str] = field(default_factory=list)


def canonical_url(url: str) -> str:
    p = urlsplit(url)
    query = "&".join(q for q in p.query.split("&") if q and not q.startswith(("utm_", "fbclid")))
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), unquote(p.path).rstrip("/") or "/", query, ""))


def parse_listing(html: str | bytes, base_url: str) -> list[Link]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["nav", "footer", "aside", "script", "style"]):
        tag.decompose()
    host = urlsplit(base_url).netloc.removeprefix("www.")
    found: dict[str, Link] = {}
    for a in soup.find_all("a", href=True):
        url = urljoin(base_url, a["href"])
        title = " ".join((a.get_text(" ", strip=True) or a.get("title", "")).split())
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or parts.netloc.removeprefix("www.") != host:
            continue
        if len(title) < 15 or re.search(r"/(category|tag|page|author|wilaya)/", parts.path):
            continue
        norm = normalize(title)
        if not any(w in norm for w in RECRUIT) or any(w in norm for w in SKIP):
            continue
        found.setdefault(canonical_url(url), Link(url.split("#")[0], title))
    return list(found.values())


def parse_article(html: str | bytes, url: str) -> Article:
    soup = BeautifulSoup(html, "html.parser")
    meta = soup.find("meta", property="article:published_time")
    published = meta.get("content", "")[:10] if meta else ""
    if not published and (t := soup.find("time", datetime=True)):
        published = t["datetime"][:10]
    og = soup.find("meta", property="og:title")
    heading = soup.find("h1") or soup.title
    title = (og.get("content", "") if og else "") or (heading.get_text(" ", strip=True) if heading else "")
    body = (soup.select_one(".entry-content, .post-content, .post-body, .article-content")
            or soup.find("article") or soup.find("main") or soup.body or soup)
    for tag in body.find_all(["nav", "footer", "aside", "script", "style", "form", "iframe"]):
        tag.decompose()
    total = len(body.get_text(strip=True))
    for tag in body.find_all(class_=NOISE):
        # Page builders reuse words like "widget" for real content: never drop the bulk of the text.
        if not tag.decomposed and len(tag.get_text(strip=True)) <= total / 2:
            tag.decompose()
    pdfs = [urljoin(url, a["href"]) for a in body.find_all("a", href=True)
            if urlsplit(a["href"]).path.lower().endswith(".pdf")]
    for tag in body.find_all(["p", "li", "tr", "h2", "h3", "h4", "div", "br"]):
        tag.append("\n")
    lines = (" ".join(l.split()) for l in body.get_text(" ").split("\n"))
    return Article(title, "\n".join(l for l in lines if l), published, list(dict.fromkeys(pdfs))[:4])
