from cyberbrief.filtering import deduplicate, final_rank, normalize_url, tag_watchlist


def test_normalize_url_strips_tracking_and_www():
    a = normalize_url("https://www.Example.com/post/?utm_source=x&id=5#top")
    b = normalize_url("https://example.com/post?id=5")
    assert a == b


def test_dedupe_by_url_records_other_source(make_article):
    arts = [
        make_article(0, "Big breach", "https://x.com/a?utm_medium=rss", "Feed A"),
        make_article(1, "Big breach", "https://x.com/a", "Feed B"),
    ]
    out = deduplicate(arts)
    assert len(out) == 1
    assert out[0].also_covered_by == ["Feed B"]


def test_dedupe_by_similar_title(make_article):
    arts = [
        make_article(0, "Fortinet patches critical FortiOS flaw exploited in attacks", "https://a.com/1", "A"),
        make_article(1, "Fortinet patches critical FortiOS flaw exploited in attack", "https://b.com/2", "B"),
        make_article(2, "Unrelated story about phishing kits", "https://c.com/3", "C"),
    ]
    out = deduplicate(arts)
    assert len(out) == 2
    assert [a.id for a in out] == [0, 1]  # ids re-numbered contiguously


def test_watchlist_whole_word_match(make_article):
    arts = [
        make_article(0, "Credit union hit by ransomware"),
        make_article(1, "Discredit unionized workers"),  # must not match
    ]
    tag_watchlist(arts, ["credit union"])
    assert arts[0].watchlist_hits == ["credit union"]
    assert arts[1].watchlist_hits == []


def test_final_rank_boosts_watchlist_and_coverage(make_article):
    plain = make_article(0)
    plain.score = 6
    boosted = make_article(1)
    boosted.score = 6
    boosted.watchlist_hits = ["Fortinet"]
    boosted.also_covered_by = ["A", "B"]
    assert final_rank(boosted) > final_rank(plain)
