from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader for local runs (no extra dependency)."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


@dataclass
class Watchlist:
    vendors: list[str] = field(default_factory=list)
    products: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)

    @property
    def terms(self) -> list[str]:
        return [t for t in self.vendors + self.products + self.keywords if t]

    @classmethod
    def from_yaml(cls, text: str) -> "Watchlist":
        data = yaml.safe_load(text) or {}
        return cls(
            vendors=[str(v) for v in data.get("vendors", []) or []],
            products=[str(v) for v in data.get("products", []) or []],
            keywords=[str(v) for v in data.get("keywords", []) or []],
        )


@dataclass
class Settings:
    anthropic_api_key: str
    resend_api_key: str
    brief_to: str
    brief_from: str
    score_model: str
    writer_model: str
    lookback_hours: int
    max_items: int
    timezone: str
    dry_run: bool
    feeds: list[dict]
    watchlist: Watchlist


def load_settings() -> Settings:
    _load_dotenv(ROOT / ".env")
    env = os.environ

    feeds = yaml.safe_load((ROOT / "config" / "feeds.yaml").read_text())["feeds"]

    # Watchlist priority: WATCHLIST secret > local gitignored file > empty
    if env.get("WATCHLIST", "").strip():
        watchlist = Watchlist.from_yaml(env["WATCHLIST"])
    elif (ROOT / "config" / "watchlist.yaml").exists():
        watchlist = Watchlist.from_yaml((ROOT / "config" / "watchlist.yaml").read_text())
    else:
        watchlist = Watchlist()

    dry_run = env.get("DRY_RUN", "").lower() in {"1", "true", "yes"}

    settings = Settings(
        anthropic_api_key=env.get("ANTHROPIC_API_KEY", ""),
        resend_api_key=env.get("RESEND_API_KEY", ""),
        brief_to=env.get("BRIEF_TO", ""),
        brief_from=env.get("BRIEF_FROM") or "Cyber Brief <onboarding@resend.dev>",
        score_model=env.get("SCORE_MODEL") or "claude-haiku-5-5",
        writer_model=env.get("WRITER_MODEL") or "claude-haiku-5-5",
        lookback_hours=int(env.get("LOOKBACK_HOURS") or 26),
        max_items=int(env.get("MAX_ITEMS") or 12),
        timezone=env.get("TIMEZONE") or "America/Phoenix",
        dry_run=dry_run,
        feeds=feeds,
        watchlist=watchlist,
    )

    missing = []
    if not settings.anthropic_api_key:
        missing.append("ANTHROPIC_API_KEY")
    if not dry_run:
        if not settings.resend_api_key:
            missing.append("RESEND_API_KEY")
        if not settings.brief_to:
            missing.append("BRIEF_TO")
    if missing:
        raise SystemExit(f"Missing required settings: {', '.join(missing)}")
    return settings
