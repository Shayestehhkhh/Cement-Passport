"""Re-create the synthetic valid and boundary records in examples/valid/ and examples/boundary/.

Unlike the invalid records in examples/invalid/, which were constructed together with the rules, these
records were specified from the clauses of EN 197-1:2011 (Tables 1 and 3) and REACH Annex XVII, entry 47,
and the expected outcome of each record was fixed from these clauses before the validators were run:

* examples/valid/     8 records of different cement types and strength classes, with every value
                      inside the limits of the declared cement type and class: they must be accepted.
* examples/boundary/  6 pairs of records: one record with a value exactly at a limit (must be accepted)
                      and one with the value just beyond that limit (must be rejected).

examples/expected_outcomes_valid_boundary.json lists, for each record, the clause, the expected
outcome and, for the records that must be rejected, the field at which an error must be reported.

Usage:
    python src/make_valid_boundary_examples.py
"""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Name and CAS Registry Number of each EN 197-1 constituent used below.
CONSTITUENTS = {
    "K": ("Portland cement clinker", "65997-16-2"),
    "S": ("Granulated blast-furnace slag", "65996-69-2"),
    "D": ("Silica fume", "69012-64-2"),
    "V": ("Siliceous fly ash", "68131-74-8"),
    "L": ("Limestone", "1317-65-3"),
    "LL": ("Limestone", "1317-65-3"),
}
GYPSUM = {"name": "Gypsum", "role": "calciumSulfate", "casNumber": "13397-24-5", "massPercent": 5.0}
NUCLEUS = 95.0  # main and minor additional constituents, % by mass of the cement (gypsum: 5 %)


def cement(cement_type, strength_class, clinker, mains, minor=None, early=(2, 18.0), s28=48.0):
    """Return a function that sets composition and strength. Shares are in % of the main and minor
    additional constituents (EN 197-1, Table 1, footnote a); masses are in % of the cement."""
    def mutate(d):
        def item(code, role, share):
            name, cas = CONSTITUENTS[code]
            return {"name": name, "role": role, "en197Constituent": code, "casNumber": cas,
                    "massPercent": round(share * NUCLEUS / 100.0, 4)}
        items = [item("K", "clinker", clinker)]
        items += [item(code, "mainConstituent", share) for code, share in mains]
        if minor:
            items.append(item(minor[0], "minorAdditionalConstituent", minor[1]))
        items.append(dict(GYPSUM))
        assert abs(clinker + sum(s for _, s in mains) + (minor[1] if minor else 0) - 100.0) < 1e-9
        d["composition"] = {"cementType": cement_type, "strengthClass": strength_class,
                            "clinkerRatio": float(clinker), "constituents": items}
        d["strength"] = {"earlyStrength": {"ageDays": early[0], "value": early[1]},
                         "standardStrength28Days": s28}
    return mutate


def _set(path, value):
    def mutate(d):
        *parents, last = path
        for p in parents:
            d = d[p]
        d[last] = value
    return mutate


VALID_CLAUSE = "EN 197-1:2011, Tables 1 and 3; REACH Annex XVII, entry 47 (every value inside the limits)"

# (file name, change to the valid record, description, clause, expected outcome, expected error field)
VALID = [
    ("V01-cem-i-52.5r", cement("CEM I", "52.5R", 97, [], ("LL", 3), (2, 32.0), 64.0),
     "CEM I 52.5R: clinker 97 %, minor additional constituent LL 3 %; 2-day 32.0 MPa, 28-day 64.0 MPa",
     VALID_CLAUSE, "accept", None),
    ("V02-cem-ii-a-l-42.5r", cement("CEM II/A-L", "42.5R", 85, [("L", 13)], ("V", 2), (2, 24.0), 53.0),
     "CEM II/A-L 42.5R: clinker 85 %, L 13 %, minor V 2 %; 2-day 24.0 MPa, 28-day 53.0 MPa",
     VALID_CLAUSE, "accept", None),
    ("V03-cem-ii-b-s-42.5n", cement("CEM II/B-S", "42.5N", 70, [("S", 28)], ("LL", 2), (2, 17.0), 50.0),
     "CEM II/B-S 42.5N: clinker 70 %, S 28 %, minor LL 2 %; 2-day 17.0 MPa, 28-day 50.0 MPa",
     VALID_CLAUSE, "accept", None),
    ("V04-cem-ii-a-m-42.5n", cement("CEM II/A-M", "42.5N", 84, [("S", 8), ("LL", 7)], ("V", 1), (2, 16.0), 49.0),
     "CEM II/A-M 42.5N: clinker 84 %, S 8 % and LL 7 %, minor V 1 %; 2-day 16.0 MPa, 28-day 49.0 MPa",
     VALID_CLAUSE, "accept", None),
    ("V05-cem-iii-a-42.5n", cement("CEM III/A", "42.5N", 50, [("S", 48)], ("LL", 2), (2, 13.0), 48.0),
     "CEM III/A 42.5N: clinker 50 %, S 48 %, minor LL 2 %; 2-day 13.0 MPa, 28-day 48.0 MPa",
     VALID_CLAUSE, "accept", None),
    ("V06-cem-iii-b-32.5l", cement("CEM III/B", "32.5L", 27, [("S", 72)], ("LL", 1), (7, 14.0), 40.0),
     "CEM III/B 32.5L: clinker 27 %, S 72 %, minor LL 1 %; 7-day 14.0 MPa, 28-day 40.0 MPa",
     VALID_CLAUSE, "accept", None),
    ("V07-cem-iv-a-32.5r", cement("CEM IV/A", "32.5R", 75, [("V", 18), ("D", 5)], ("LL", 2), (2, 12.0), 42.0),
     "CEM IV/A 32.5R: clinker 75 %, V 18 % and D 5 %, minor LL 2 %; 2-day 12.0 MPa, 28-day 42.0 MPa",
     VALID_CLAUSE, "accept", None),
    ("V08-cem-v-a-32.5n", cement("CEM V/A", "32.5N", 50, [("S", 24), ("V", 24)], ("LL", 2), (7, 20.0), 42.0),
     "CEM V/A 32.5N: clinker 50 %, S 24 % and V 24 %, minor LL 2 %; 7-day 20.0 MPa, 28-day 42.0 MPa",
     VALID_CLAUSE, "accept", None),
]

BOUNDARY = [
    ("B01-chromium-vi-at-limit", _set(["safety", "solubleChromiumVI"], 2.0),
     "Water-soluble chromium VI of 2.0 mg/kg (CEM II/B-V 42.5N)",
     "REACH Annex XVII, entry 47: not more than 2 mg/kg", "accept", None),
    ("B02-chromium-vi-above-limit", _set(["safety", "solubleChromiumVI"], 2.1),
     "Water-soluble chromium VI of 2.1 mg/kg (CEM II/B-V 42.5N)",
     "REACH Annex XVII, entry 47: not more than 2 mg/kg", "reject", "safety.solubleChromiumVI"),
    ("B03-clinker-at-lower-limit", cement("CEM II/A-L", "42.5N", 80, [("L", 18)], ("V", 2)),
     "CEM II/A-L 42.5N with clinker 80 %, L 18 %, minor V 2 %",
     "EN 197-1:2011, Table 1: clinker 80-94 % in CEM II/A-L", "accept", None),
    ("B04-clinker-below-lower-limit", cement("CEM II/A-L", "42.5N", 79, [("L", 19)], ("V", 2)),
     "CEM II/A-L 42.5N with clinker 79 %, L 19 %, minor V 2 %",
     "EN 197-1:2011, Table 1: clinker 80-94 % in CEM II/A-L", "reject", "composition.clinkerRatio"),
    ("B05-28day-strength-at-upper-limit", _set(["strength", "standardStrength28Days"], 62.5),
     "28-day strength of 62.5 MPa, class 42.5N (CEM II/B-V)",
     "EN 197-1:2011, Table 3: 28-day strength 42.5-62.5 MPa for class 42.5", "accept", None),
    ("B06-28day-strength-above-upper-limit", _set(["strength", "standardStrength28Days"], 62.6),
     "28-day strength of 62.6 MPa, class 42.5N (CEM II/B-V)",
     "EN 197-1:2011, Table 3: 28-day strength 42.5-62.5 MPa for class 42.5", "reject",
     "strength.standardStrength28Days"),
    ("B07-early-strength-at-lower-limit", _set(["strength", "earlyStrength", "value"], 10.0),
     "2-day strength of 10.0 MPa, class 42.5N (CEM II/B-V)",
     "EN 197-1:2011, Table 3: 2-day strength at least 10.0 MPa for class 42.5N", "accept", None),
    ("B08-early-strength-below-lower-limit", _set(["strength", "earlyStrength", "value"], 9.9),
     "2-day strength of 9.9 MPa, class 42.5N (CEM II/B-V)",
     "EN 197-1:2011, Table 3: 2-day strength at least 10.0 MPa for class 42.5N", "reject",
     "strength.earlyStrength.value"),
    ("B09-minor-constituents-at-limit", cement("CEM II/A-V", "42.5N", 85, [("V", 10)], ("LL", 5)),
     "CEM II/A-V 42.5N with clinker 85 %, V 10 %, minor LL 5 %",
     "EN 197-1:2011, Table 1: minor additional constituents 0-5 %", "accept", None),
    ("B10-minor-constituents-above-limit", cement("CEM II/A-V", "42.5N", 85, [("V", 9)], ("LL", 6)),
     "CEM II/A-V 42.5N with clinker 85 %, V 9 %, minor LL 6 %",
     "EN 197-1:2011, Table 1: minor additional constituents 0-5 %", "reject", "composition.constituents"),
    ("B11-silica-fume-at-limit", cement("CEM IV/A", "42.5N", 75, [("D", 10), ("V", 15)]),
     "CEM IV/A 42.5N with clinker 75 %, D 10 %, V 15 %",
     "EN 197-1:2011, Table 1, footnote b: silica fume at most 10 %", "accept", None),
    ("B12-silica-fume-above-limit", cement("CEM IV/A", "42.5N", 75, [("D", 11), ("V", 14)]),
     "CEM IV/A 42.5N with clinker 75 %, D 11 %, V 14 %",
     "EN 197-1:2011, Table 1, footnote b: silica fume at most 10 %", "reject", "composition.constituents"),
]


def main():
    base = json.loads((ROOT / "examples" / "batch-valid.json").read_text(encoding="utf-8"))
    manifest = {}
    for folder, cases, first_id in (("valid", VALID, 201), ("boundary", BOUNDARY, 301)):
        out = ROOT / "examples" / folder
        out.mkdir(parents=True, exist_ok=True)
        for old in out.glob("*.json"):
            old.unlink()
        for n, (name, mutate, description, clause, outcome, location) in enumerate(cases):
            rec = copy.deepcopy(base)
            mutate(rec)
            batch = f"DCP-EX-2026-{first_id + n:06d}"
            rec["batchID"] = batch
            rec["passportURI"] = f"https://example.org/dcp/passport/{batch}"
            comp = rec["composition"]
            rec["traceability"]["productSKU"] = (
                f"SKU-EX-{comp['cementType'].replace(' ', '').replace('/', '').replace('-', '')}-{comp['strengthClass']}")
            (out / f"{name}.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            entry = {"description": description, "clause": clause, "expectedOutcome": outcome}
            if location:
                entry["expectedErrorLocation"] = location
            manifest[f"{folder}/{name}.json"] = entry
    (ROOT / "examples" / "expected_outcomes_valid_boundary.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(VALID)} valid and {len(BOUNDARY)} boundary records written to examples/valid and examples/boundary")


if __name__ == "__main__":
    main()
