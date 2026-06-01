import requests
import time
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional

from .models import Story
from .config import Config


class HNFetcher:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "HN-Intelligence-Digest/1.0",
        })

    def _make_request(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        for attempt in range(self.config.max_retries):
            try:
                response = self.session.get(
                    url,
                    params=params,
                    timeout=self.config.request_timeout,
                )
                response.raise_for_status()
                return response.json()
            except requests.exceptions.RequestException as e:
                if attempt == self.config.max_retries - 1:
                    print(f"Failed to fetch {url}: {e}")
                    return None
                time.sleep(self.config.retry_delay * (attempt + 1))
        return None

    def _parse_story(self, hit: Dict[str, Any], source: str) -> Optional[Story]:
        try:
            story_id = hit.get("story_id") or hit.get("objectID")
            title = (hit.get("title") or "").strip()
            if not story_id or not title:
                return None

            tags = hit.get("_tags") or []
            if any("job" in t for t in tags):
                return None

            created_at = datetime.fromtimestamp(
                hit.get("created_at_i", 0),
                tz=timezone.utc,
            )

            return Story(
                id=int(story_id),
                title=title,
                url=hit.get("url"),
                hn_url=f"https://news.ycombinator.com/item?id={story_id}",
                score=int(hit.get("points") or 0),
                comments_count=int(hit.get("num_comments") or 0),
                author=hit.get("author") or "unknown",
                created_at=created_at,
                source=source,
                text=hit.get("story_text"),
            )
        except (TypeError, ValueError) as e:
            print(f"Error parsing story: {e}")
            return None

    def fetch_front_page_stories(self, limit: int = 60) -> List[Story]:
        url = f"{self.config.hn_api_base}/search"
        params = {"tags": "front_page", "hitsPerPage": limit}

        data = self._make_request(url, params)
        if not data:
            return []

        stories = []
        for hit in data.get("hits", []):
            story = self._parse_story(hit, source="front_page")
            if story:
                stories.append(story)
        return stories

    def fetch_newest_stories(self) -> List[Story]:
        """Maps to news.ycombinator.com/newest via chronological Algolia search."""
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=self.config.hours_back)
        cutoff_ts = int(cutoff_time.timestamp())

        url = f"{self.config.hn_api_base}/search_by_date"
        all_stories: List[Story] = []

        for page in range(5):
            params = {
                "tags": "story",
                "numericFilters": f"created_at_i>{cutoff_ts}",
                "page": page,
                "hitsPerPage": 100,
            }

            data = self._make_request(url, params)
            if not data:
                break

            hits = data.get("hits", [])
            if not hits:
                break

            for hit in hits:
                story = self._parse_story(hit, source="newest")
                if story:
                    all_stories.append(story)

            if hits[-1].get("created_at_i", 0) < cutoff_ts:
                break

            time.sleep(0.1)

        return all_stories

    def fetch_recent_high_signal(self) -> List[Story]:
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=self.config.hours_back)
        cutoff_ts = int(cutoff_time.timestamp())

        url = f"{self.config.hn_api_base}/search_by_date"
        all_stories: List[Story] = []

        for page in range(5):
            params = {
                "tags": "story",
                "numericFilters": (
                    f"points>={self.config.min_score},created_at_i>{cutoff_ts}"
                ),
                "page": page,
                "hitsPerPage": 100,
            }

            data = self._make_request(url, params)
            if not data:
                break

            hits = data.get("hits", [])
            if not hits:
                break

            for hit in hits:
                story = self._parse_story(hit, source="recent")
                if story:
                    all_stories.append(story)

            if hits[-1].get("created_at_i", 0) < cutoff_ts:
                break

            time.sleep(0.1)

        return all_stories

    def fetch_combined_stories(self) -> List[Story]:
        front_page = self.fetch_front_page_stories()
        newest = self.fetch_newest_stories()
        recent = self.fetch_recent_high_signal()

        seen_ids: set[int] = set()
        combined: List[Story] = []

        for story in front_page + recent + newest:
            if story.id not in seen_ids:
                seen_ids.add(story.id)
                combined.append(story)

        return combined
