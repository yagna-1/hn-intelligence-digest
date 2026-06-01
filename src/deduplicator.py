from difflib import SequenceMatcher
from typing import List, Set, Dict, Optional

from .models import Story
from .config import Config
from .normalizer import normalize_url


def title_similarity(s1: str, s2: str) -> float:
    a = s1.lower().strip()
    b = s2.lower().strip()
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


class Deduplicator:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()

    def find_duplicates(self, stories: List[Story]) -> Set[int]:
        if len(stories) < 2:
            return set()

        duplicates: Set[int] = set()
        threshold = self.config.similarity_threshold

        for i in range(len(stories)):
            if stories[i].id in duplicates:
                continue

            for j in range(i + 1, len(stories)):
                if stories[j].id in duplicates:
                    continue

                url_i = normalize_url(stories[i].url)
                url_j = normalize_url(stories[j].url)
                if url_i and url_j and url_i == url_j:
                    duplicates.add(stories[j].id)
                    continue

                if title_similarity(stories[i].title, stories[j].title) >= threshold:
                    duplicates.add(stories[j].id)

        return duplicates

    def deduplicate(self, stories: List[Story]) -> List[Story]:
        duplicates = self.find_duplicates(stories)
        return [s for s in stories if s.id not in duplicates]
