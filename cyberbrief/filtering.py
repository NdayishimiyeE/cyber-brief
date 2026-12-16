"""Deduplication and watchlist matching. Pure functions, easy to test."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .models import Article

_TRACKING_PREFIXES = ("utm_", "mc_", "fbclid", "gclid")
_WORD_RE = re.compile(r"[a-z0-9]+")


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query)
        if not k.lower().startswith(_TRACKING_PREFIXES)
    ]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower().removeprefix("www."), path, urlencode(query), "")
    )


def _title_key(title: str) -> str:
    return " ".join(_WORD_RE.findall(title.lower()))


def deduplicate(articles: list[Article], threshold: float = 0.85) -> list[Article]:
    """Merge exact URL duplicates and near-identical titles across sources.

    The first (highest-weight) copy is kept; other sources are recorded in
    `also_covered_by`, which is a useful "this is a big story" signal.
    """
    ordered = sorted(articles, key=lambda a: -a.weight)
    kept: list[Article] = []
    seen_urls: dict[str, Article] = {}

    for art in ordered:
        nurl = normalize_url(art.url)
        if nurl in seen_urls:
            _merge(seen_urls[nurl], art)
            continue
        key = _title_key(art.title)
        match = next(
            (k for k in kept if SequenceMatcher(None, key, _title_key(k.title)).ratio() >= threshold),
            None,
        )
        if match:
            _merge(match, art)
            seen_urls[nurl] = match
            continue
        kept.append(art)
        seen_urls[nurl] = art

    # Re-number ids so they are contiguous for the LLM step
    for i, art in enumerate(kept):
        art.id = i
    return kept


def _merge(primary: Article, dup: Article) -> None:
    if dup.source != primary.source and dup.source not in primary.also_covered_by:
        primary.also_covered_by.append(dup.source)


def tag_watchlist(articles: list[Article], terms: list[str]) -> None:
    """Record which watchlist terms appear in each article (whole-word, case-insensitive)."""
    patterns = [(t, re.compile(rf"\b{re.escape(t)}\b", re.IGNORECASE)) for t in terms if t.strip()]
    for art in articles:
        text = f"{art.title} {art.summary}"
        art.watchlist_hits = [t for t, p in patterns if p.search(text)]


def final_rank(art: Article) -> float:
    """LLM relevance score adjusted by deterministic signals."""
    score = art.score * art.weight
    if art.watchlist_hits:
        score += 2.0
    score += min(len(art.also_covered_by), 3) * 0.5  # widely covered = likely important
    return score
