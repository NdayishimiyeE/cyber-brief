"""Orchestrates fetch -> dedupe -> score -> select -> write -> render -> deliver."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

from .config import ROOT, load_settings
from .deliver import send_email
from .filtering import deduplicate, final_rank, tag_watchlist
from .llm import Summarizer
from .models import Article, Brief, BriefItem
from .render import render_html, render_text
from .sources import fetch_all_feeds, fetch_full_text, fetch_kev

log = logging.getLogger(__name__)

MIN_SCORE = 5  # articles scoring below this (before boosts) are dropped
MAX_SCORING_INPUT = 200  # cap on articles sent to the scorer (cost guard)


def select_top(articles: list[Article], max_items: int) -> list[Article]:
    eligible = [a for a in articles if a.score >= MIN_SCORE or (a.watchlist_hits and a.score >= 3)]
    return sorted(eligible, key=final_rank, reverse=True)[:max_items]


def fallback_items(articles: list[Article], max_items: int) -> list[BriefItem]:
    """Headlines-only brief used when the LLM step fails."""
    ranked = sorted(
        articles,
        key=lambda a: (bool(a.watchlist_hits), len(a.also_covered_by), a.weight),
        reverse=True,
    )[:max_items]
    return [BriefItem(article=a, headline=a.title, summary=a.summary[:300], why_it_matters="") for a in ranked]


def run() -> int:
    s = load_settings()
    tz = ZoneInfo(s.timezone)
    now = datetime.now(tz)
    date_label = f"{now:%A, %B} {now.day}, {now.year}"  # portable (no %-d)

    articles, ok_feeds = fetch_all_feeds(s.feeds, s.lookback_hours)
    if ok_feeds == 0:
        log.error("Every feed failed; aborting so the workflow run is marked failed.")
        return 1

    articles = deduplicate(articles)[:MAX_SCORING_INPUT]
    tag_watchlist(articles, s.watchlist.terms)
    kev = fetch_kev(days=1, watch_terms=s.watchlist.vendors + s.watchlist.products)
    log.info("%d unique articles from %d feeds", len(articles), ok_feeds)

    degraded = False
    overview, items = "", []
    if articles:
        try:
            summarizer = Summarizer(s.anthropic_api_key, s.score_model, s.writer_model)
            summarizer.score(articles)
            selected = select_top(articles, s.max_items)
            with ThreadPoolExecutor(max_workers=6) as pool:
                texts = list(pool.map(fetch_full_text, [a.url for a in selected]))
            for art, text in zip(selected, texts):
                art.full_text = text
            if selected:
                overview, items = summarizer.write(selected)
        except Exception:  # noqa: BLE001 - still deliver something useful
            log.exception("LLM step failed; sending headlines-only fallback")
            degraded = True
            items = fallback_items(articles, s.max_items)

    brief = Brief(
        overview=overview,
        items=items,
        kev=kev,
        sources_checked=ok_feeds + 1,  # + KEV catalog
        articles_considered=len(articles),
        degraded=degraded,
    )
    html_body = render_html(brief, date_label)
    text_body = render_text(brief, date_label)
    subject = f"Cyber Brief - {now:%b} {now.day}"
    if kev:
        subject += f" - {len(kev)} new KEV"
    if any(k.watchlist_hit for k in kev) or any(i.article.watchlist_hits for i in items):
        subject = "[WATCHLIST] " + subject

    if s.dry_run:
        out = ROOT / "output"
        out.mkdir(exist_ok=True)
        (out / "brief.html").write_text(html_body)
        (out / "brief.txt").write_text(text_body)
        log.info("DRY_RUN: wrote %s", out / "brief.html")
    else:
        send_email(s.resend_api_key, s.brief_from, s.brief_to, subject, html_body, text_body)
    return 0
