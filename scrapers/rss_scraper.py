"""Minimal RSS 2.0 / Atom listing parser (no registered source exposed a feed at build time)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from scrapers.html_scraper import Link


def parse_feed(body: bytes) -> list[Link]:
    if b"<!DOCTYPE" in body[:2000] or b"<!ENTITY" in body:
        raise ValueError("feed with DTD rejected")
    root = ET.fromstring(body)
    atom = "{http://www.w3.org/2005/Atom}"
    links: list[Link] = []
    for item in [*root.iter("item"), *root.iter(atom + "entry")]:
        title = item.findtext("title") or item.findtext(atom + "title") or ""
        url = item.findtext("link") or ""
        if not url and (node := item.find(atom + "link")) is not None:
            url = node.get("href", "")
        if url.startswith("http"):
            links.append(Link(url.strip(), title.strip()))
    return links
