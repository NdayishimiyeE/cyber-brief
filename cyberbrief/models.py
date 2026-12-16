from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

CATEGORIES = {
    "exploited_vulns": "Exploited Vulnerabilities",
    "ransomware_breaches": "Ransomware & Breaches",
    "financial_sector": "Financial Sector & Regulatory",
    "threat_intel": "Threat Intel & TTPs",
    "other": "Other Notable",
}


@dataclass
class Article:
    id: int
    source: str
    title: str
    url: str
    summary: str
    published: datetime | None
    weight: float = 1.0
    also_covered_by: list[str] = field(default_factory=list)
    watchlist_hits: list[str] = field(default_factory=list)
    score: float = 0.0
    category: str = "other"
    full_text: str = ""


@dataclass
class KevEntry:
    cve_id: str
    vendor: str
    product: str
    name: str
    description: str
    date_added: str
    due_date: str
    ransomware_use: str
    watchlist_hit: bool = False

    @property
    def url(self) -> str:
        return f"https://nvd.nist.gov/vuln/detail/{self.cve_id}"


@dataclass
class BriefItem:
    article: Article
    headline: str
    summary: str
    why_it_matters: str
    action: str = ""


@dataclass
class Brief:
    overview: str
    items: list[BriefItem]
    kev: list[KevEntry]
    sources_checked: int
    articles_considered: int
    degraded: bool = False  # True when the LLM step failed and we fell back
