"""Render the brief as an HTML email and a plain-text fallback.

Every dynamic value is HTML-escaped, and only http(s) links are emitted.
"""
from __future__ import annotations

from html import escape

from .models import CATEGORIES, Brief, BriefItem

FONT = "-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif"


def _safe_url(url: str) -> str:
    return escape(url, quote=True) if url.startswith(("https://", "http://")) else "#"


def _group(items: list[BriefItem]) -> dict[str, list[BriefItem]]:
    groups: dict[str, list[BriefItem]] = {k: [] for k in CATEGORIES}
    for it in items:
        groups.setdefault(it.article.category, []).append(it)
    return {k: v for k, v in groups.items() if v}


def render_html(brief: Brief, date_label: str) -> str:
    parts = [
        f'<div style="font-family:{FONT};max-width:680px;margin:0 auto;color:#1a1a1a;line-height:1.5">',
        f'<h1 style="font-size:22px;margin:0 0 4px">Daily Cyber Brief</h1>',
        f'<div style="color:#666;font-size:13px;margin-bottom:16px">{escape(date_label)}</div>',
    ]
    if brief.degraded:
        parts.append(
            '<div style="background:#fff4e5;border-left:4px solid #f0a020;padding:8px 12px;'
            'font-size:13px;margin-bottom:16px">Summaries unavailable today (AI step failed). '
            "Showing top headlines only. Check the GitHub Actions log.</div>"
        )
    if brief.overview:
        parts.append(
            f'<p style="font-size:15px;background:#f4f6f8;padding:12px 14px;border-radius:6px">'
            f"{escape(brief.overview)}</p>"
        )

    if brief.kev:
        parts.append('<h2 style="font-size:17px;border-bottom:2px solid #c0392b;padding-bottom:4px">'
                     f"New in CISA KEV ({len(brief.kev)})</h2>")
        parts.append('<table style="width:100%;border-collapse:collapse;font-size:13px">')
        parts.append('<tr style="text-align:left;color:#666"><th style="padding:4px">CVE</th>'
                     '<th style="padding:4px">Vendor / Product</th><th style="padding:4px">Due</th>'
                     '<th style="padding:4px">Ransomware</th></tr>')
        for k in brief.kev:
            flag = " &#9873;" if k.watchlist_hit else ""
            bg = "background:#fdecea;" if k.watchlist_hit else ""
            parts.append(
                f'<tr style="{bg}border-top:1px solid #eee">'
                f'<td style="padding:4px"><a href="{_safe_url(k.url)}">{escape(k.cve_id)}</a>{flag}</td>'
                f'<td style="padding:4px">{escape(k.vendor)} {escape(k.product)}<br>'
                f'<span style="color:#666">{escape(k.name)}</span></td>'
                f'<td style="padding:4px">{escape(k.due_date)}</td>'
                f'<td style="padding:4px">{escape(k.ransomware_use)}</td></tr>'
            )
        parts.append("</table>")

    for cat, items in _group(brief.items).items():
        parts.append(f'<h2 style="font-size:17px;border-bottom:2px solid #2c6fbb;padding-bottom:4px;'
                     f'margin-top:24px">{escape(CATEGORIES.get(cat, "Other"))}</h2>')
        for it in items:
            a = it.article
            meta = escape(a.source)
            if a.also_covered_by:
                meta += f" &middot; also: {escape(', '.join(a.also_covered_by[:3]))}"
            if a.watchlist_hits:
                meta += (f' &middot; <span style="color:#c0392b;font-weight:600">watchlist: '
                         f"{escape(', '.join(a.watchlist_hits))}</span>")
            parts.append('<div style="margin:12px 0 18px">')
            parts.append(f'<a href="{_safe_url(a.url)}" style="font-size:15px;font-weight:600;'
                         f'color:#1a4f8b;text-decoration:none">{escape(it.headline)}</a>')
            parts.append(f'<div style="font-size:12px;color:#777">{meta}</div>')
            if it.summary:
                parts.append(f'<p style="margin:6px 0;font-size:14px">{escape(it.summary)}</p>')
            if it.why_it_matters:
                parts.append(f'<p style="margin:4px 0;font-size:13px"><b>Why it matters:</b> '
                             f"{escape(it.why_it_matters)}</p>")
            if it.action:
                parts.append(f'<p style="margin:4px 0;font-size:13px;color:#a04000"><b>Action:</b> '
                             f"{escape(it.action)}</p>")
            parts.append("</div>")

    parts.append(
        f'<div style="color:#999;font-size:11px;margin-top:28px;border-top:1px solid #eee;'
        f'padding-top:8px">{brief.sources_checked} sources checked &middot; '
        f"{brief.articles_considered} articles considered &middot; AI-generated summaries; "
        "verify before acting.</div></div>"
    )
    return "\n".join(parts)


def render_text(brief: Brief, date_label: str) -> str:
    lines = [f"DAILY CYBER BRIEF - {date_label}", ""]
    if brief.degraded:
        lines += ["[Summaries unavailable today - headlines only]", ""]
    if brief.overview:
        lines += [brief.overview, ""]
    if brief.kev:
        lines.append(f"== NEW IN CISA KEV ({len(brief.kev)}) ==")
        for k in brief.kev:
            flag = " [WATCHLIST]" if k.watchlist_hit else ""
            lines.append(f"- {k.cve_id}{flag}: {k.vendor} {k.product} - {k.name} (due {k.due_date})")
        lines.append("")
    for cat, items in _group(brief.items).items():
        lines.append(f"== {CATEGORIES.get(cat, 'Other').upper()} ==")
        for it in items:
            lines.append(f"* {it.headline} ({it.article.source})")
            if it.summary:
                lines.append(f"  {it.summary}")
            if it.why_it_matters:
                lines.append(f"  Why it matters: {it.why_it_matters}")
            if it.action:
                lines.append(f"  Action: {it.action}")
            lines.append(f"  {it.article.url}")
        lines.append("")
    return "\n".join(lines)
