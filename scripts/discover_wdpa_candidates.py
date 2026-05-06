"""Discover WDPA polygon candidates for the four non-Diepholz AOIs.

For each of Großes Moor (Gifhorn), Teufelsmoor, Müritz, and Rhinluch, query
the GEE-hosted WDPA dataset by name fragment, list every candidate match
with its designation and approximate area, and recommend the entry that is
most likely to correspond to the peatland complex. The user can then pass
the chosen NAME + DESIG_ENG pair to fetch_wdpa_polygons.py for actual
ingestion.

Usage:
    python scripts/discover_wdpa_candidates.py --project moorwatch
"""
from __future__ import annotations

import argparse


SEARCHES = [
    ("grosses_moor", ["Grosses Moor", "Großes Moor", "Gifhorn"]),
    ("teufelsmoor", ["Teufelsmoor"]),
    ("muritz", ["Mueritz", "Müritz", "Muritz"]),
    ("rhinluch", ["Rhinluch", "Rhin"]),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", default="moorwatch")
    args = parser.parse_args()

    import ee
    ee.Initialize(project=args.project)
    print(f"Initialised GEE project: {args.project}")
    print()

    wdpa = ee.FeatureCollection("WCMC/WDPA/current/polygons")
    de = wdpa.filter(ee.Filter.eq("ISO3", "DEU"))

    for aoi_id, fragments in SEARCHES:
        print(f"=== AOI '{aoi_id}' ===")
        all_matches: list[dict] = []
        seen_names: set[tuple[str, str]] = set()
        for frag in fragments:
            hits = de.filter(ee.Filter.stringContains("NAME", frag))
            n = hits.size().getInfo()
            if n == 0:
                continue
            print(f"  Fragment {frag!r}: {n} match(es)")
            features = hits.limit(20).getInfo()["features"]
            for f in features:
                p = f["properties"]
                name = p.get("NAME") or "?"
                desig = p.get("DESIG_ENG") or "?"
                key = (name, desig)
                if key in seen_names:
                    continue
                seen_names.add(key)
                rep_area = p.get("REP_AREA")
                area_ha = round(rep_area * 100) if rep_area else None
                all_matches.append({"name": name, "designation": desig, "area_ha": area_ha})

        if not all_matches:
            print("  No matches found in WDPA for any fragment.")
            print()
            continue

        all_matches.sort(key=lambda m: -(m["area_ha"] or 0))
        print(f"  Unique candidates (sorted by area, largest first):")
        for m in all_matches:
            area_str = f"{m['area_ha']:>6d} ha" if m["area_ha"] else "    n/a"
            print(f"    {area_str}  | {m['designation']:50s} | {m['name']}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
