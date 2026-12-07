#!/usr/bin/env python3
"""Build the Virginia locality overlay from generalized Census boundaries."""

import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

SERVICE = (
    "https://tigerweb.geo.census.gov/arcgis/rest/services/"
    "Generalized_ACS2025/Places_CouSub_ConCity_SubMCD/MapServer"
)
LAYERS = {10: "incorporated", 11: "census-designated"}
OUTPUT = Path(__file__).resolve().parents[1] / "static/data/virginia-localities.geojson"


def load_places(layer, kind):
    params = urlencode({
        "where": "STATE='51'",
        "outFields": "GEOID,NAME",
        "outSR": 4326,
        "f": "geojson",
        "geometryPrecision": 5,
    })
    with urlopen(f"{SERVICE}/{layer}/query?{params}", timeout=90) as response:
        collection = json.load(response)
    if (
        collection.get("type") != "FeatureCollection"
        or not collection.get("features")
        or collection.get("exceededTransferLimit")
    ):
        raise ValueError(f"Incomplete Census {kind} place geometry")
    features = []
    for feature in collection["features"]:
        properties = feature["properties"]
        geoid = properties["GEOID"]
        if not geoid.startswith("51") or len(geoid) != 7:
            raise ValueError(f"Unexpected Virginia place GEOID: {geoid}")
        features.append({
            "type": "Feature",
            "properties": {"GEOID": geoid, "NAME": properties["NAME"], "kind": kind},
            "geometry": feature["geometry"],
        })
    return features


if __name__ == "__main__":
    features = sorted(
        (feature for layer, kind in LAYERS.items() for feature in load_places(layer, kind)),
        key=lambda feature: feature["properties"]["GEOID"],
    )
    if len(features) != len({feature["properties"]["GEOID"] for feature in features}):
        raise ValueError("Duplicate Census place identifiers")
    meta = {"type": "FeatureCollection", "source": SERVICE, "vintage": "2025-01-01"}
    header = json.dumps(meta, separators=(",", ":"))[:-1] + ',"features":[\n'
    rows = ",\n".join(json.dumps(feature, separators=(",", ":")) for feature in features)
    OUTPUT.write_text(header + rows + "\n]}\n")
    print(f"Wrote {len(features)} display boundaries to {OUTPUT.name}")
