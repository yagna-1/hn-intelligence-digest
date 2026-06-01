from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any
import json

from .normalizer import canonical_url


@dataclass
class Story:
    id: int
    title: str
    url: Optional[str]
    hn_url: str
    score: int
    comments_count: int
    author: str
    created_at: datetime
    source: str = "unknown"
    text: Optional[str] = None

    @property
    def engagement_ratio(self) -> float:
        if self.score == 0:
            return 0.0
        return self.comments_count / self.score


@dataclass
class RankedStory:
    story: Story
    relevance_score: float
    why_it_matters: str
    category: str
    rank: int = 0
    key_insight: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rank": self.rank,
            "title": self.story.title,
            "canonical_url": canonical_url(self.story.url, self.story.hn_url),
            "url": self.story.url,
            "hn_url": self.story.hn_url,
            "score": self.story.score,
            "comments": self.story.comments_count,
            "relevance_score": round(self.relevance_score, 3),
            "why_it_matters": self.why_it_matters,
            "category": self.category,
            "key_insight": self.key_insight,
            "author": self.story.author,
            "posted_at": self.story.created_at.isoformat(),
            "source": self.story.source,
        }


@dataclass
class Theme:
    name: str
    description: str
    story_ids: List[int]
    significance: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "theme": self.name,
            "description": self.description,
            "story_count": len(self.story_ids),
            "significance": self.significance,
            "related_stories": self.story_ids,
        }


@dataclass
class Digest:
    generated_at: datetime
    stories: List[RankedStory]
    themes: List[Theme]
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "generated_at": self.generated_at.isoformat(),
            "total_stories": len(self.stories),
            "stories": [s.to_dict() for s in self.stories],
            "themes": [t.to_dict() for t in self.themes],
            "metadata": self.metadata,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)
