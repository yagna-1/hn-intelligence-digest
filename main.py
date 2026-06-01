#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.config import get_config
from src.pipeline import DigestPipeline


def main() -> int:
    config = get_config()
    if not config.openai_api_key:
        print("Error: set OPENAI_API_KEY in .env or environment.")
        return 1

    pipeline = DigestPipeline(config)
    digest = pipeline.run()
    output_path = pipeline.save_digest(digest)

    cost = digest.metadata.get("cost_estimate_usd", 0)
    print("\nSummary")
    print(f"  Output: {output_path}")
    print(f"  Stories: {len(digest.stories)}")
    print(f"  Themes: {len(digest.themes)}")
    print(f"  Tokens: {digest.metadata.get('tokens_used', 0)}")
    print(f"  Cost: ${cost:.4f} (budget cap: ${config.max_budget_usd:.2f})")

    if not digest.stories:
        return 1
    if cost > config.max_budget_usd:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
