#!/usr/bin/env python3
"""Build display-only ecosystem region polygons from Virginia locality boundaries."""

import argparse
import json
from pathlib import Path

import shapely as geo
from shapely.geometry import mapping, shape

ROOT = Path(__file__).resolve().parents[1]
COUNTIES_PATH = ROOT / "static" / "data" / "virginia-counties.geojson"
OUTPUT_PATH = ROOT / "static" / "data" / "virginia-regions.geojson"

REGIONS = (
    {
        "name": "Central Virginia",
        "slug": "central-virginia",
        "color": "#748A35",
        "localities": (
            "Albemarle County",
            "Buckingham County",
            "Charlottesville city",
            "Culpeper County",
            "Cumberland County",
            "Fluvanna County",
            "Greene County",
            "Louisa County",
            "Madison County",
            "Nelson County",
            "Orange County",
            "Prince Edward County",
            "Rappahannock County",
        ),
    },
    {
        "name": "Eastern Shore",
        "slug": "eastern-shore",
        "color": "#3C8F91",
        "localities": ("Accomack County", "Northampton County"),
    },
    {
        "name": "Fredericksburg Region",
        "slug": "fredericksburg-region",
        "color": "#BD713C",
        "localities": (
            "Caroline County",
            "Essex County",
            "Fredericksburg city",
            "King George County",
            "Lancaster County",
            "Northumberland County",
            "Richmond County",
            "Spotsylvania County",
            "Stafford County",
            "Westmoreland County",
        ),
    },
    {
        "name": "Greater Richmond",
        "slug": "greater-richmond",
        "color": "#806682",
        "localities": (
            "Amelia County",
            "Charles City County",
            "Chesterfield County",
            "Colonial Heights city",
            "Dinwiddie County",
            "Goochland County",
            "Hanover County",
            "Henrico County",
            "Hopewell city",
            "King William County",
            "King and Queen County",
            "New Kent County",
            "Petersburg city",
            "Powhatan County",
            "Prince George County",
            "Richmond city",
        ),
    },
    {
        "name": "Hampton Roads",
        "slug": "hampton-roads",
        "color": "#3978A8",
        "localities": (
            "Chesapeake city",
            "Franklin city",
            "Gloucester County",
            "Hampton city",
            "Isle of Wight County",
            "James City County",
            "Mathews County",
            "Middlesex County",
            "Newport News city",
            "Norfolk city",
            "Poquoson city",
            "Portsmouth city",
            "Southampton County",
            "Suffolk city",
            "Surry County",
            "Virginia Beach city",
            "Williamsburg city",
            "York County",
        ),
    },
    {
        "name": "Lynchburg Region",
        "slug": "lynchburg-region",
        "color": "#AE9140",
        "localities": (
            "Amherst County",
            "Appomattox County",
            "Bedford County",
            "Campbell County",
            "Lynchburg city",
        ),
    },
    {
        "name": "New River Valley",
        "slug": "new-river-valley",
        "color": "#6267A2",
        "localities": (
            "Floyd County",
            "Giles County",
            "Montgomery County",
            "Pulaski County",
            "Radford city",
        ),
    },
    {
        "name": "Northern Virginia",
        "slug": "northern-virginia",
        "color": "#A45C55",
        "localities": (
            "Alexandria city",
            "Arlington County",
            "Fairfax County",
            "Fairfax city",
            "Falls Church city",
            "Fauquier County",
            "Loudoun County",
            "Manassas Park city",
            "Manassas city",
            "Prince William County",
        ),
    },
    {
        "name": "Roanoke Valley",
        "slug": "roanoke-valley",
        "color": "#477D5B",
        "localities": (
            "Alleghany County",
            "Botetourt County",
            "Covington city",
            "Craig County",
            "Franklin County",
            "Roanoke County",
            "Roanoke city",
            "Salem city",
        ),
    },
    {
        "name": "Shenandoah Valley",
        "slug": "shenandoah-valley",
        "color": "#746493",
        "localities": (
            "Augusta County",
            "Bath County",
            "Buena Vista city",
            "Clarke County",
            "Frederick County",
            "Harrisonburg city",
            "Highland County",
            "Lexington city",
            "Page County",
            "Rockbridge County",
            "Rockingham County",
            "Shenandoah County",
            "Staunton city",
            "Warren County",
            "Waynesboro city",
            "Winchester city",
        ),
    },
    {
        "name": "Southside Virginia",
        "slug": "southside-virginia",
        "color": "#AA607D",
        "localities": (
            "Brunswick County",
            "Charlotte County",
            "Danville city",
            "Emporia city",
            "Greensville County",
            "Halifax County",
            "Henry County",
            "Lunenburg County",
            "Martinsville city",
            "Mecklenburg County",
            "Nottoway County",
            "Patrick County",
            "Pittsylvania County",
            "Sussex County",
        ),
    },
    {
        "name": "Southwest Virginia",
        "slug": "southwest-virginia",
        "color": "#765B50",
        "localities": (
            "Bland County",
            "Bristol city",
            "Buchanan County",
            "Carroll County",
            "Dickenson County",
            "Galax city",
            "Grayson County",
            "Lee County",
            "Norton city",
            "Russell County",
            "Scott County",
            "Smyth County",
            "Tazewell County",
            "Washington County",
            "Wise County",
            "Wythe County",
        ),
    },
)


def region_lookup():
    lookup = {}
    for region in REGIONS:
        for locality in region["localities"]:
            if locality in lookup:
                raise ValueError(f"{locality} is assigned to more than one region")
            lookup[locality] = region
    return lookup


def validate_coverage(polygons):
    if not all(geo.is_valid(polygons)) or not geo.coverage_is_valid(polygons):
        raise ValueError("Invalid polygons, overlaps or unmatched boundary edges")
    outline = geo.coverage_union_all(polygons)
    if outline.geom_type != "Polygon" or outline.interiors or not outline.is_valid:
        raise ValueError("Virginia coverage contains gaps or disconnected fragments")
    return outline


def feature(properties, polygon):
    return {"type": "Feature", "properties": properties, "geometry": mapping(polygon)}


def write(path, features, **metadata):
    data = {"type": "FeatureCollection", **metadata, "features": features}
    path.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n")


def build(source=None):
    localities = json.loads((source or COUNTIES_PATH).read_text())["features"]
    old_features = json.loads(COUNTIES_PATH.read_text())["features"]
    expected = {f["properties"]["GEOID"]: f["properties"]["NAME"] for f in old_features}
    lookup = region_lookup()
    names = {f["properties"]["GEOID"]: f["properties"]["NAME"] for f in localities}
    if names != expected or set(names.values()) != lookup.keys() or len(localities) != len(lookup):
        raise ValueError("Expected exactly the assigned Virginia counties and independent cities")

    localities.sort(key=lambda f: f["properties"]["GEOID"])
    polygons = [shape(f["geometry"]) for f in localities]
    if source:
        # Repair a self-touching source ring, then simplify shared edges only once.
        polygons = geo.set_precision(geo.make_valid(polygons), 0.000001)
        validate_coverage(polygons)
        polygons = geo.coverage_simplify(polygons, tolerance=0.0015)
    state = validate_coverage(polygons)
    by_name = {f["properties"]["NAME"]: p for f, p in zip(localities, polygons, strict=True)}
    regions = []
    outlines = []
    for region in REGIONS:
        parts = [by_name[name] for name in region["localities"]]
        outline = geo.coverage_union_all(parts)
        outlines.append(outline)
        regions.append(feature({
            "region_name": region["name"],
            "region_slug": region["slug"],
            "region_color": region["color"],
            "locality_count": len(parts),
        }, outline))
    if not validate_coverage(outlines).equals(state):
        raise ValueError("Region boundaries do not cover the same area as the localities")

    if source:
        counties = [feature({"GEOID": code, "NAME": expected[code]}, by_name[expected[code]])
                    for code in sorted(expected)]
        write(COUNTIES_PATH, counties)
        write(COUNTIES_PATH.with_name("virginia-state-boundary.geojson"),
              [feature({"GEOID": "51", "NAME": "Virginia"}, state)])
    write(
        OUTPUT_PATH, sorted(regions, key=lambda f: f["properties"]["region_name"]),
        name="COSOLVE Virginia ecosystem regions",
        description=(
            "Working analytical groupings derived from 2025 U.S. Census Bureau TIGERweb county "
            "and independent-city boundaries; not legal or official planning-district boundaries."
        ),
    )
    print(f"Wrote {len(regions)} regions to {OUTPUT_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Full resolution TIGERweb Virginia counties")
    build(parser.parse_args().source)
