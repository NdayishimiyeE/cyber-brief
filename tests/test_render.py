from cyberbrief.models import Brief, BriefItem, KevEntry
from cyberbrief.render import render_html, render_text


def _brief(make_article, **overrides):
    art = make_article(0, title="t", url=overrides.pop("url", "https://example.com/x"))
    art.category = "threat_intel"
    item = BriefItem(
        article=art,
        headline=overrides.pop("headline", "Headline"),
        summary="Summary",
        why_it_matters="Matters",
        action="Patch",
    )
    kev = KevEntry("CVE-2026-0001", "Acme", "Gateway", "Acme RCE", "desc",
                   "2026-12-10", "2026-12-31", "Known", watchlist_hit=True)
    return Brief(overview="Overview", items=[item], kev=[kev], sources_checked=5, articles_considered=40)


def test_html_escapes_model_output(make_article):
    html = render_html(_brief(make_article, headline="<script>alert(1)</script>"), "Today")
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_non_http_links_are_neutralized(make_article):
    html = render_html(_brief(make_article, url="javascript:alert(1)"), "Today")
    assert "javascript:" not in html


def test_text_contains_sections(make_article):
    text = render_text(_brief(make_article), "Today")
    assert "NEW IN CISA KEV" in text
    assert "[WATCHLIST]" in text
    assert "THREAT INTEL" in text
