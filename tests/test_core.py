import unittest
from datetime import datetime, timezone

from src.deduplicator import Deduplicator, title_similarity
from src.filters import is_noise_story, filter_noise
from src.models import Story
from src.normalizer import normalize_url, canonical_url


def _story(title: str, url: str | None = None, score: int = 100) -> Story:
    return Story(
        id=1,
        title=title,
        url=url,
        hn_url="https://news.ycombinator.com/item?id=1",
        score=score,
        comments_count=20,
        author="tester",
        created_at=datetime.now(timezone.utc),
    )


class TestNormalizer(unittest.TestCase):
    def test_strips_tracking_params(self):
        url = "https://example.com/post?utm_source=twitter&id=1"
        self.assertEqual(normalize_url(url), "https://example.com/post?id=1")

    def test_canonical_falls_back_to_hn(self):
        hn = "https://news.ycombinator.com/item?id=99"
        self.assertEqual(canonical_url(None, hn), hn)


class TestDeduplicator(unittest.TestCase):
    def test_url_duplicate(self):
        a = _story("Title A", "https://example.com/a")
        b = _story("Different title", "https://www.example.com/a/")
        b.id = 2
        deduped = Deduplicator().deduplicate([a, b])
        self.assertEqual(len(deduped), 1)

    def test_title_similarity(self):
        self.assertGreater(
            title_similarity("Python 3.12 released", "Python 3.12 release"),
            0.7,
        )


class TestFilters(unittest.TestCase):
    def test_rejects_hiring_thread(self):
        story = _story("Ask HN: Who is hiring? (May 2026)")
        self.assertTrue(is_noise_story(story))

    def test_keeps_technical_story(self):
        story = _story("SQLite is all you need for durable workflows")
        self.assertFalse(is_noise_story(story))
        self.assertEqual(len(filter_noise([story])), 1)


if __name__ == "__main__":
    unittest.main()
