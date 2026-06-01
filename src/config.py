import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv() -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class Config:
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    hn_api_base: str = "https://hn.algolia.com/api/v1"

    min_score: int = 50
    min_comments: int = 10
    min_relevance_score: float = 0.45
    max_stories_for_ai: int = 20
    hours_back: int = 48

    similarity_threshold: float = 0.75

    output_file: str = "digest.json"
    max_digest_stories: int = 12

    max_stories_per_batch: int = 20
    max_completion_tokens: int = 2000
    max_budget_usd: float = 1.0

    request_timeout: int = 30
    max_retries: int = 3
    retry_delay: float = 1.0

    def __post_init__(self) -> None:
        if not self.openai_api_key:
            self.openai_api_key = os.getenv("OPENAI_API_KEY", "")


def get_config() -> Config:
    _load_dotenv()
    return Config()
