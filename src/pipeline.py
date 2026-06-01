from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

from .config import Config
from .models import Story, RankedStory, Digest
from .fetcher import HNFetcher
from .deduplicator import Deduplicator
from .analyzer import StoryAnalyzer
from .theme_detector import ThemeDetector
from .filters import filter_noise


class PipelineMetrics:
    def __init__(self):
        self.fetched_count = 0
        self.noise_filtered_count = 0
        self.filtered_count = 0
        self.deduplicated_count = 0
        self.analyzed_count = 0
        self.final_count = 0
        self.tokens_used = 0
        self.cost_estimate = 0.0
        self.errors: List[str] = []

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sources": ["news.ycombinator.com", "news.ycombinator.com/newest"],
            "api": "hn.algolia.com",
            "model": None,
            "max_budget_usd": None,
            "fetched": self.fetched_count,
            "noise_filtered": self.noise_filtered_count,
            "filtered": self.filtered_count,
            "deduplicated": self.deduplicated_count,
            "analyzed": self.analyzed_count,
            "final": self.final_count,
            "tokens_used": self.tokens_used,
            "cost_estimate_usd": round(self.cost_estimate, 4),
            "errors": self.errors,
        }


class DigestPipeline:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.fetcher = HNFetcher(self.config)
        self.deduplicator = Deduplicator(self.config)
        self.analyzer = StoryAnalyzer(self.config)
        self.theme_detector = ThemeDetector(self.config)
        self.metrics = PipelineMetrics()

    def _apply_local_filters(self, stories: List[Story]) -> List[Story]:
        filtered = [
            s
            for s in stories
            if s.score >= self.config.min_score
            and s.comments_count >= self.config.min_comments
        ]

        def sort_key(story: Story) -> float:
            engagement_bonus = min(story.engagement_ratio * 50, 100)
            return story.score + engagement_bonus

        filtered.sort(key=sort_key, reverse=True)
        return filtered[: self.config.max_stories_for_ai]

    def _select_top_stories(self, ranked: List[RankedStory], n: int) -> List[RankedStory]:
        eligible = [
            s for s in ranked
            if s.relevance_score >= self.config.min_relevance_score
        ]
        eligible.sort(key=lambda s: s.relevance_score, reverse=True)
        selected = eligible[:n]

        for i, story in enumerate(selected, start=1):
            story.rank = i

        return selected

    def run(self) -> Digest:
        print("HN Intelligence Digest")
        print("-" * 40)

        raw_stories = self.fetcher.fetch_combined_stories()
        self.metrics.fetched_count = len(raw_stories)
        print(f"Fetched: {len(raw_stories)}")

        clean_stories = filter_noise(raw_stories)
        self.metrics.noise_filtered_count = len(raw_stories) - len(clean_stories)
        print(f"After noise filter: {len(clean_stories)}")

        filtered = self._apply_local_filters(clean_stories)
        self.metrics.filtered_count = len(filtered)
        print(f"After local filters: {len(filtered)}")

        if not filtered:
            self.metrics.errors.append("No stories passed local filters")
            return self._empty_digest()

        unique_stories = self.deduplicator.deduplicate(filtered)
        self.metrics.deduplicated_count = len(unique_stories)
        print(f"After deduplication: {len(unique_stories)}")

        if not unique_stories:
            self.metrics.errors.append("All stories were duplicates")
            return self._empty_digest()

        analysis = self.analyzer.analyze_stories(unique_stories)
        self.metrics.analyzed_count = len(analysis.stories)
        self.metrics.tokens_used = analysis.tokens_used
        self.metrics.cost_estimate = analysis.cost_estimate
        print(f"Analyzed: {len(analysis.stories)} ({analysis.tokens_used} tokens)")

        if not analysis.stories:
            self.metrics.errors.append("AI analysis returned no results")
            return self._empty_digest()

        top_stories = self._select_top_stories(
            analysis.stories,
            self.config.max_digest_stories,
        )
        themes = self.theme_detector.detect_themes(top_stories)
        self.metrics.final_count = len(top_stories)

        metadata = self.metrics.to_dict()
        metadata["model"] = self.config.openai_model
        metadata["max_budget_usd"] = self.config.max_budget_usd

        digest = Digest(
            generated_at=datetime.now(timezone.utc),
            stories=top_stories,
            themes=themes,
            metadata=metadata,
        )

        print(f"Final digest: {len(top_stories)} stories, {len(themes)} themes")
        print(f"Estimated cost: ${self.metrics.cost_estimate:.4f}")
        return digest

    def _empty_digest(self) -> Digest:
        metadata = self.metrics.to_dict()
        metadata["model"] = self.config.openai_model
        metadata["max_budget_usd"] = self.config.max_budget_usd
        return Digest(
            generated_at=datetime.now(timezone.utc),
            stories=[],
            themes=[],
            metadata=metadata,
        )

    def save_digest(self, digest: Digest, filepath: Optional[str] = None) -> str:
        filepath = filepath or self.config.output_file
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(digest.to_json())
        print(f"Saved: {filepath}")
        return filepath
