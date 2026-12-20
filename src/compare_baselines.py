"""Compare the DCP rules with two baselines on the pilot's synthetic records.

Run from the package folder:  python src/compare_baselines.py

B0  - no validation: every record is accepted.
B1  - structural schema: the DCP schema reduced to its structure (nesting, data types, required fields
      and allowed properties); every value-level constraint (enum, const, minimum, maximum, pattern,
      format, minLength, minItems, if/then/else, allOf, not, ...) is removed. B1 is derived
      automatically from schema/dcp-batch.schema.json, so it changes whenever that schema changes.
DCP - the full validator of this pilot (src/validate_passport.py): JSON Schema plus the checks that
      JSON Schema cannot express.

Records:
* examples/batch-valid.json and the 22 invalid records in examples/invalid/, each with one deliberate
  defect (expected field in examples/expected_rejections.json). These were constructed together with
  the rules.
* the 8 valid records in examples/valid/ and the 12 boundary records in examples/boundary/ (6 with a
  value exactly at a limit, 6 with the value just beyond it), specified from EN 197-1:2011 (Tables 1
  and 3) and REACH Annex XVII, entry 47, with the expected outcome of each record fixed from these
  clauses before the validators were run (examples/expected_outcomes_valid_boundary.json).

A record that must be rejected counts as "rejected at the expected field" when one of the reported
locations equals its expected error field (the same rule as in tests/test_pilot.py). The detection
rate is the share of the 28 records that must be rejected (22 invalid, 6 beyond a limit) that were
rejected; the false-positive rate is the share of the 15 records that must be accepted (the valid
record, the 8 valid records and the 6 records at a limit) that were rejected.

Limitations: the 22 invalid records were constructed together with the rules, and all records are
synthetic, so the comparison shows that the rules work as specified, not how often such defects occur
in practice. B0 and B1 are simple baselines and do not represent the state of the art. Execution times
depend on the computer and are indicative only.
The results are written to output/baseline_comparison.txt.
"""
import json
import platform
import statistics
import sys
import time
from pathlib import Path

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from validate_passport import _path, load_schema, validate_record  # noqa: E402

VALUE_LEVEL_KEYWORDS = {
    "enum", "const", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
    "pattern", "format", "minLength", "maxLength", "minItems", "maxItems", "uniqueItems",
    "minProperties", "maxProperties", "if", "then", "else", "allOf", "anyOf", "oneOf", "not",
}
REPEATS = 50  # each record is validated this many times; the median time is reported


def structural_schema(schema):
    """Return a copy of the schema without value-level keywords (the B1 baseline)."""
    if isinstance(schema, dict):
        return {k: structural_schema(v) for k, v in schema.items() if k not in VALUE_LEVEL_KEYWORDS}
    if isinstance(schema, list):
        return [structural_schema(v) for v in schema]
    return schema


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main():
    full = load_schema()
    b1_schema = structural_schema(full)
    Draft7Validator.check_schema(b1_schema)
    b1_validator = Draft7Validator(b1_schema)

    def b0(record):
        return []

    def b1(record):
        problems = []
        for err in b1_validator.iter_errors(record):
            for leaf in (list(err.context) or [err]):
                problems.append((_path(leaf), leaf.message))
        return problems

    def dcp(record):
        return validate_record(record, full)

    # Each entry: (group, id, record, expected outcome, expected error field or None)
    records = [("valid", "valid", load(ROOT / "examples" / "batch-valid.json"), "accept", None)]
    expected = load(ROOT / "examples" / "expected_rejections.json")
    for name in sorted(expected):
        records.append(("invalid", name[:2], load(ROOT / "examples" / "invalid" / name), "reject",
                        expected[name]["expectedErrorLocation"]))
    specified = load(ROOT / "examples" / "expected_outcomes_valid_boundary.json")
    for name in sorted(specified):
        entry = specified[name]
        records.append((name.split("/")[0], Path(name).name[:3], load(ROOT / "examples" / name),
                        entry["expectedOutcome"], entry.get("expectedErrorLocation")))

    def count(group=None, outcome=None):
        return sum(1 for g, _, _, o, _ in records if group in (None, g) and outcome in (None, o))

    n_invalid, n_beyond = count("invalid", "reject"), count("boundary", "reject")
    n_reject, n_accept = count(outcome="reject"), count(outcome="accept")

    def of(a, b):
        return f"{a} of {b}"

    lines = [f"B0/B1/DCP comparison - Python {platform.python_version()}, {platform.system()} {platform.machine()}",
             f"Records: {n_invalid} invalid (one deliberate defect each, examples/invalid); "
             f"{count('valid', 'accept')} valid (examples/batch-valid.json and examples/valid); "
             f"{count('boundary', 'accept')} at a limit and {n_beyond} just beyond it (examples/boundary)",
             f"Must be rejected: {n_reject}; must be accepted: {n_accept}; median of {REPEATS} runs per record", ""]
    lines.append(f"{'Variant':<8}{'Invalid rejected':>18}{'At expected field':>19}{'Beyond limit rejected':>23}"
                 f"{'At expected field':>19}{'Detection rate':>20}{'False positives':>17}{'FP rate':>9}"
                 f"{'Median ms/record':>18}")
    detail = []
    for label, check in (("B0", b0), ("B1", b1), ("DCP", dcp)):
        rejected = {"invalid": 0, "boundary": 0}
        at_field = {"invalid": 0, "boundary": 0}
        false_pos = 0
        times = []
        for group, rid, record, outcome, location in records:
            runs = []
            for _ in range(REPEATS):
                t0 = time.perf_counter()
                problems = check(record)
                runs.append(time.perf_counter() - t0)
            times.append(statistics.median(runs))
            if outcome == "accept":
                false_pos += bool(problems)
                detail.append(f"{label:<4} {rid:<6} must be accepted: {'accepted' if not problems else 'REJECTED'}")
                continue
            hit = location in [loc for loc, _ in problems]
            rejected[group] += bool(problems)
            at_field[group] += hit
            state = "accepted" if not problems else ("rejected at expected field" if hit else "rejected at other field(s)")
            where = "" if hit or not problems else " -> " + "; ".join(sorted({loc for loc, _ in problems}))
            detail.append(f"{label:<4} {rid:<6} must be rejected: {state}{where}")
        detected = rejected["invalid"] + rejected["boundary"]
        lines.append(f"{label:<8}{of(rejected['invalid'], n_invalid):>18}{of(at_field['invalid'], n_invalid):>19}"
                     f"{of(rejected['boundary'], n_beyond):>23}{of(at_field['boundary'], n_beyond):>19}"
                     f"{of(detected, n_reject) + f' ({100 * detected / n_reject:.0f} %)':>20}"
                     f"{of(false_pos, n_accept):>17}{f'{100 * false_pos / n_accept:.0f} %':>9}"
                     f"{1000 * statistics.median(times):>18.3f}")
    lines += ["", "Per record:"] + detail
    text = "\n".join(lines)
    print(text)
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    (out / "baseline_comparison.txt").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
