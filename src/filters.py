import re
from typing import List

from .models import Story


JOB_PATTERNS = re.compile(
    r"\b(hiring|job(s)?|intern(ship)?|we're hiring|who is hiring)\b",
    re.IGNORECASE,
)

NOISE_TITLE_PATTERNS = re.compile(
    r"^(who is hiring|ask hn:|tell hn:|launch hn:)",
    re.IGNORECASE,
)


def is_noise_story(story: Story) -> bool:
    if NOISE_TITLE_PATTERNS.match(story.title.strip()):
        return True
    if JOB_PATTERNS.search(story.title) and story.url and "jobs" in story.url.lower():
        return True
    if story.url is None and story.score < 100:
        return True
    return False


def filter_noise(stories: List[Story]) -> List[Story]:
    return [s for s in stories if not is_noise_story(s)]
