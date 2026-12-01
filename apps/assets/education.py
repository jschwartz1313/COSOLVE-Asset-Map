"""Publication map for catalog courses absorbed into their institutions."""

import json
from functools import lru_cache

from django.conf import settings

COURSE_CONSOLIDATION_NOTE = "College course consolidation: 2026-12-01"


@lru_cache(maxsize=1)
def course_consolidations():
    path = settings.BASE_DIR / "data" / "college_course_consolidations_2026_12_01.json"
    return {item["course"]: item for item in json.loads(path.read_text())}


def consolidation_marker(parent_slug):
    return f"{COURSE_CONSOLIDATION_NOTE}\nParent: {parent_slug}"
