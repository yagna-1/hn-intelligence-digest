from collections import defaultdict
from typing import List, Dict, Optional

from .models import RankedStory, Theme
from .config import Config


THEME_ALIASES = {
    "Startups/Business": "Startups",
    "Design/Product": "Product",
}


class ThemeDetector:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()

    def _normalize_theme(self, name: str) -> str:
        return THEME_ALIASES.get(name, name)

    def detect_themes(
        self,
        stories: List[RankedStory],
        min_stories_per_theme: int = 2,
    ) -> List[Theme]:
        theme_stories: Dict[str, List[int]] = defaultdict(list)

        for story in stories:
            theme = self._normalize_theme(story.category)
            theme_stories[theme].append(story.story.id)

        themes: List[Theme] = []
        for theme_name, story_ids in theme_stories.items():
            if len(story_ids) < min_stories_per_theme:
                continue

            related = [s for s in stories if s.story.id in story_ids]
            avg_relevance = sum(s.relevance_score for s in related) / len(related)
            top_titles = "; ".join(s.story.title for s in related[:3])

            if avg_relevance >= 0.75:
                significance = (
                    f"Strong founder-relevant trend with {len(story_ids)} stories "
                    f"(avg relevance {avg_relevance:.2f})."
                )
            elif avg_relevance >= 0.55:
                significance = (
                    f"Active discussion across {len(story_ids)} stories "
                    f"(avg relevance {avg_relevance:.2f})."
                )
            else:
                significance = (
                    f"Mixed-signal cluster of {len(story_ids)} stories; "
                    "review individually."
                )

            themes.append(
                Theme(
                    name=theme_name,
                    description=f"Trending in {theme_name}: {top_titles}",
                    story_ids=sorted(story_ids),
                    significance=significance,
                )
            )

        themes.sort(key=lambda t: (len(t.story_ids), t.name), reverse=True)
        return themes
