import json
from dataclasses import dataclass
from typing import List, Optional, Any

from openai import OpenAI

from .models import Story, RankedStory
from .config import Config


ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "stories": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "relevance_score": {"type": "number"},
                    "category": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                    "key_insight": {"type": ["string", "null"]},
                },
                "required": [
                    "index",
                    "relevance_score",
                    "category",
                    "why_it_matters",
                    "key_insight",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["stories"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = (
    "You curate a morning tech digest for people who build and ship software: "
    "startup founders and senior engineers. They care about what changes how they "
    "design, build, secure, or operate products this week — not general news or "
    "internet drama. Be strict: HN popularity alone is not relevance."
)


@dataclass
class BatchAnalysisResult:
    stories: List[RankedStory]
    tokens_used: int
    cost_estimate: float


class StoryAnalyzer:
    CATEGORIES = [
        "AI/ML",
        "Dev Tools",
        "Infrastructure",
        "Security",
        "Startups/Business",
        "Programming",
        "Data",
        "Design/Product",
        "Career",
        "Science",
        "Hardware",
        "Other",
    ]

    LOW_RELEVANCE_CATEGORIES = {"Other", "Career"}

    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self._client: Optional[OpenAI] = None
        self.total_tokens_used = 0

    @property
    def client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(api_key=self.config.openai_api_key)
        return self._client

    def _build_analysis_prompt(self, stories: List[Story]) -> str:
        lines = []
        for i, story in enumerate(stories):
            lines.append(
                f"[{i}] id={story.id} Title: {story.title}\n"
                f"    URL: {story.url or 'N/A'}\n"
                f"    HN score: {story.score}, comments: {story.comments_count}"
            )

        categories = ", ".join(self.CATEGORIES)
        return (
            "Score each story for a technical founder or senior engineer.\n"
            "Return assessments in a JSON object with key \"stories\".\n"
            "Each item MUST use the same numeric index shown in brackets.\n\n"
            f"Stories:\n{chr(10).join(lines)}\n\n"
            "Fields per story:\n"
            "- index: matches bracketed index\n"
            "- relevance_score (0.0-1.0): how much this audience should care today\n"
            f"- category: one of [{categories}]\n"
            "- why_it_matters: one sentence answering \"What should a builder do "
            "differently or watch because of this?\" Be specific to the title.\n"
            "- key_insight: 5-10 words, or null if unclear from title alone\n\n"
            "Score 0.8+ only when a builder might change a technical decision: "
            "new tools/frameworks, security issues, architecture patterns, "
            "infrastructure shifts, major model/API releases, hard engineering lessons.\n\n"
            "Score 0.5-0.7 for useful context: funding/industry moves that affect "
            "build-vs-buy, hiring markets, or platform policy — only if it affects "
            "how teams build.\n\n"
            "Score below 0.4 for: gaming/entertainment, lifestyle posts, pure politics, "
            "human-interest without a technical lesson, opinion pieces without actionable "
            "engineering takeaway.\n\n"
            "Use category \"Other\" sparingly. Do not inflate scores because a story "
            "has high HN points."
        )

    def _fallback_rankings(self, stories: List[Story], reason: str) -> List[RankedStory]:
        return [
            RankedStory(
                story=s,
                relevance_score=0.5,
                why_it_matters=reason,
                category="Other",
            )
            for s in stories
        ]

    def _apply_score_guardrails(self, analysis: dict) -> tuple[float, str, str]:
        score = float(analysis.get("relevance_score", 0.5))
        category = analysis.get("category", "Other")
        why = analysis.get("why_it_matters", "")

        if category in self.LOW_RELEVANCE_CATEGORIES:
            score = min(score, 0.55)

        return max(0.0, min(1.0, score)), category, why

    def _parse_analysis_response(
        self,
        response_text: str,
        stories: List[Story],
    ) -> List[RankedStory]:
        try:
            payload = json.loads(response_text)
            if isinstance(payload, dict):
                analyses = payload.get("stories", [])
            elif isinstance(payload, list):
                analyses = payload
            else:
                raise ValueError("Unexpected response shape")

            by_index: dict[int, dict] = {}
            for analysis in analyses:
                if isinstance(analysis, dict) and analysis.get("index") is not None:
                    by_index[int(analysis["index"])] = analysis

            ranked: List[RankedStory] = []
            for i, story in enumerate(stories):
                analysis = by_index.get(i)
                if not analysis:
                    ranked.append(
                        RankedStory(
                            story=story,
                            relevance_score=0.5,
                            why_it_matters="Missing AI assessment for this story",
                            category="Other",
                        )
                    )
                    continue

                score, category, why = self._apply_score_guardrails(analysis)
                ranked.append(
                    RankedStory(
                        story=story,
                        relevance_score=score,
                        why_it_matters=why,
                        category=category,
                        key_insight=analysis.get("key_insight"),
                    )
                )

            return ranked
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
            print(f"Error parsing analysis response: {e}")
            return self._fallback_rankings(stories, "Unable to analyze")

    def _estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        return (prompt_tokens / 1_000_000 * 0.15) + (
            completion_tokens / 1_000_000 * 0.60
        )

    def _analyze_batch(self, stories: List[Story]) -> BatchAnalysisResult:
        response = self.client.chat.completions.create(
            model=self.config.openai_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": self._build_analysis_prompt(stories)},
            ],
            temperature=0.2,
            max_tokens=self.config.max_completion_tokens,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "story_analysis",
                    "strict": True,
                    "schema": ANALYSIS_SCHEMA,
                },
            },
        )

        tokens_used = response.usage.total_tokens if response.usage else 0
        self.total_tokens_used += tokens_used

        cost = 0.0
        if response.usage:
            cost = self._estimate_cost(
                response.usage.prompt_tokens,
                response.usage.completion_tokens,
            )

        ranked = self._parse_analysis_response(
            response.choices[0].message.content or "{}",
            stories,
        )
        return BatchAnalysisResult(ranked, tokens_used, cost)

    def analyze_stories(self, stories: List[Story]) -> BatchAnalysisResult:
        if not stories:
            return BatchAnalysisResult([], 0, 0.0)

        if not self.config.openai_api_key:
            print("Warning: OPENAI_API_KEY not set.")
            return BatchAnalysisResult(
                self._fallback_rankings(stories, "No API key - unable to analyze"),
                0,
                0.0,
            )

        batch_size = self.config.max_stories_per_batch
        all_ranked: List[RankedStory] = []
        total_tokens = 0
        total_cost = 0.0

        try:
            for start in range(0, len(stories), batch_size):
                if total_cost >= self.config.max_budget_usd:
                    print(
                        f"Budget cap reached (${total_cost:.4f} >= "
                        f"${self.config.max_budget_usd:.2f}). Stopping AI analysis."
                    )
                    break

                batch = stories[start : start + batch_size]
                result = self._analyze_batch(batch)
                all_ranked.extend(result.stories)
                total_tokens += result.tokens_used
                total_cost += result.cost_estimate

            if len(all_ranked) < len(stories):
                all_ranked.extend(
                    self._fallback_rankings(
                        stories[len(all_ranked):],
                        "Skipped due to budget cap",
                    )
                )

            return BatchAnalysisResult(all_ranked, total_tokens, total_cost)
        except Exception as e:
            print(f"Error calling OpenAI API: {e}")
            return BatchAnalysisResult(
                self._fallback_rankings(stories, f"Analysis failed: {str(e)[:80]}"),
                total_tokens,
                total_cost,
            )
