"""Fetch articles from RSS feeds and new entries from the CISA KEV catalog."""
from __future__ import annotations

import calendar
import html
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import feedparser
import requests

from .models import Article, KevEntry

log = logging.getLogger(__name__)

USER_AGENT = "cyber-brief/1.0 (+https://github.com/; personal news digest)"
TIMEOUT = 20
KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def clean_text(raw: str, limit: int = 600) -> str:
    """Strip HTML tags/entities and collapse whitespace."""
    text = html.unescape(_TAG_RE.sub(" ", raw or ""))
    text = _WS_RE.sub(" ", text).strip()
    return text[:limit]


def _entry_time(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            return datetime.fromtimestamp(calendar.timegm(value), tz=timezone.utc)
    return None


def fetch_feed(feed: dict) -> list[dict]:
    """Return raw entries for one feed; never raises."""
    try:
        resp = requests.get(
            feed["url"], headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT
        )
        resp.raise_for_status()
        parsed = feedparser.parse(resp.content)
    except Exception as exc:  # noqa: BLE001 - one bad feed shouldn't stop the run
        log.warning("Feed failed: %s (%s)", feed.get("name"), exc)
        return []

    entries = []
    for e in parsed.entries:
        url = e.get("link", "")
        if not url.startswith(("http://", "https://")):
            continue
        entries.append(
            {
                "source": feed["name"],
                "weight": float(feed.get("weight", 1.0)),
                "title": clean_text(e.get("title", ""), 300),
                "url": url,
                "summary": clean_text(e.get("summary", "") or e.get("description", "")),
                "published": _entry_time(e),
            }
        )
    log.info("Feed ok: %s (%d entries)", feed["name"], len(entries))
    return entries


def fetch_all_feeds(feeds: list[dict], lookback_hours: int) -> tuple[list[Article], int]:
    """Fetch every feed in parallel; keep entries inside the lookback window.

    Returns (articles, number_of_feeds_that_succeeded).
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(fetch_feed, feeds))

    ok_feeds = sum(1 for r in results if r)
    articles: list[Article] = []
    for entries in results:
        for raw in entries:
            # Entries without a date are kept: some feeds omit it.
            if raw["published"] and raw["published"] < cutoff:
                continue
            articles.append(Article(id=len(articles), **raw))
    return articles, ok_feeds


def fetch_kev(days: int = 1, watch_terms: list[str] | None = None) -> list[KevEntry]:
    """Return KEV entries added in the last `days` days (UTC dates)."""
    try:
        resp = requests.get(KEV_URL, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:  # noqa: BLE001
        log.warning("KEV fetch failed: %s", exc)
        return []

    since = (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()
    terms = [t.lower() for t in (watch_terms or [])]
    entries = []
    for v in data.get("vulnerabilities", []):
        if v.get("dateAdded", "") < since:
            continue
        haystack = f"{v.get('vendorProject', '')} {v.get('product', '')}".lower()
        entries.append(
            KevEntry(
                cve_id=v.get("cveID", ""),
                vendor=v.get("vendorProject", ""),
                product=v.get("product", ""),
                name=v.get("vulnerabilityName", ""),
                description=clean_text(v.get("shortDescription", ""), 400),
                date_added=v.get("dateAdded", ""),
                due_date=v.get("dueDate", ""),
                ransomware_use=v.get("knownRansomwareCampaignUse", "Unknown"),
                watchlist_hit=any(t in haystack for t in terms),
            )
        )
    entries.sort(key=lambda k: (not k.watchlist_hit, k.cve_id))
    log.info("KEV: %d new entries since %s", len(entries), since)
    return entries


def fetch_full_text(url: str, limit: int = 3000) -> str:
    """Best-effort article body extraction; returns '' on failure."""
    try:
        import trafilatura

        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        resp.raise_for_status()
        text = trafilatura.extract(resp.text) or ""
        return _WS_RE.sub(" ", text).strip()[:limit]
    except Exception as exc:  # noqa: BLE001
        log.info("Full text unavailable for %s (%s)", url, exc)
        return ""
