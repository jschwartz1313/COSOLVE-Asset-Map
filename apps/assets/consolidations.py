"""Reviewed Virginia catalog records that belong on an existing profile."""

import json
from functools import lru_cache

from django.conf import settings

COURSE_BATCH = "College course consolidation: 2026-12-01"
PROJECT_BATCH = "Catalog project consolidation: 2026-12-01"
ACCEPTANCE_BATCH = "Catalog acceptance consolidation: 2026-12-11"


@lru_cache(maxsize=1)
def catalog_consolidations():
    directory = settings.BASE_DIR / "data"
    courses = json.loads((directory / "college_course_consolidations_2026_12_01.json").read_text())
    projects = json.loads((directory / "catalog_consolidations_2026_12_01.json").read_text())
    acceptance = json.loads((directory / "catalog_consolidations_2026_12_11.json").read_text())
    entries = [
        {
            "slug": item["course"],
            "name": item["course_name"],
            "type": "program",
            "parent_type": "university",
            "parent": item["parent"],
            "sources": item["sources"],
            "summary": item["summary"],
            "batch": COURSE_BATCH,
        }
        for item in courses
    ] + [dict(item, batch=PROJECT_BATCH) for item in projects] + [
        dict(item, batch=ACCEPTANCE_BATCH) for item in acceptance
    ]
    slugs = [
        (slug, item) for item in entries
        for slug in (item["slug"], item.get("legacy_slug")) if slug
    ]
    by_slug = dict(slugs)
    if len(by_slug) != len(slugs) or any(item["parent"] in by_slug for item in entries):
        raise ValueError("Consolidations must have distinct source slugs and retained parents.")
    return by_slug


def consolidation_marker(entry):
    return f"{entry['batch']}\nParent: {entry['parent']}"
