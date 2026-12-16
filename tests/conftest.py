from datetime import datetime, timezone

import pytest

from cyberbrief.models import Article


@pytest.fixture
def make_article():
    def _make(id=0, title="Title", url="https://example.com/a", source="Src", summary="", weight=1.0):
        return Article(
            id=id,
            source=source,
            title=title,
            url=url,
            summary=summary,
            published=datetime.now(timezone.utc),
            weight=weight,
        )

    return _make
