"""Compare the DCP rules with two baselines on the pilot's synthetic records.

Run from the package folder:  python src/compare_baselines.py

B0  - no validation: every record is accepted.
B1  - structural schema: the DCP schema reduced to its structure (nesting, data types, required fields
      and allowed properties); every value-level constraint (enum, const, minimum, maximum, pattern,
      format, minLength, minItems, if/then/else, allOf, not, ...) is removed. B1 is derived
      automatically from schema/dcp-batch.schema.json, so it changes whenever that schema changes.
DCP - the full validator of this pilot (src/validate_passport.py): JSON Schema plus the checks that
      JSON Schema cannot express.

The records are the valid record (examples/batch-valid.json) and the 22 invalid records
(examples/invalid/), each with one deliberate defect. A record counts as "rejected at the expected
field" when one of the reported locations equals expectedErrorLocation in
examples/expected_rejections.json (the same rule as in tests/test_pilot.py).

Limitations: the defective records were constructed together with the rules, so the comparison shows
that the rules work as specified, not how often such defects occur in practice. B0 and B1 are simple
baselines and do not represent the state of the art. With a single valid record, no false-positive
rate can be estimated. Execution times depend on the computer and are indicative only.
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

    expected = load(ROOT / "examples" / "expected_rejections.json")
    records = [("valid", load(ROOT / "examples" / "batch-valid.json"), None)]
    for name in sorted(expected):
        records.append((name[:2], load(ROOT / "examples" / "invalid" / name), expected[name]["expectedErrorLocation"]))

    lines = [f"B0/B1/DCP comparison - Python {platform.python_version()}, {platform.system()} {platform.machine()}",
             f"Records: 1 valid, {len(records) - 1} invalid (one deliberate defect each); "
             f"median of {REPEATS} runs per record", ""]
    header = f"{'Variant':<8}{'Invalid rejected':>18}{'At expected field':>20}{'Valid accepted':>16}{'Median ms/record':>18}"
    lines.append(header)
    detail = []
    for label, check in (("B0", b0), ("B1", b1), ("DCP", dcp)):
        rejected = at_field = 0
        valid_ok = True
        times = []
        for rid, record, location in records:
            runs = []
            for _ in range(REPEATS):
                t0 = time.perf_counter()
                problems = check(record)
                runs.append(time.perf_counter() - t0)
            times.append(statistics.median(runs))
            if location is None:
                valid_ok = not problems
                detail.append(f"{label:<4} valid  {'accepted' if not problems else 'REJECTED'}")
                continue
            hit = location in [loc for loc, _ in problems]
            rejected += bool(problems)
            at_field += hit
            state = "accepted" if not problems else ("rejected at expected field" if hit else "rejected at other field(s)")
            where = "" if hit or not problems else " -> " + "; ".join(sorted({loc for loc, _ in problems}))
            detail.append(f"{label:<4} {rid:<6} {state}{where}")
        lines.append(f"{label:<8}{f'{rejected} of {len(records) - 1}':>18}{f'{at_field} of {len(records) - 1}':>20}"
                     f"{'yes' if valid_ok else 'no':>16}{1000 * statistics.median(times):>18.3f}")
    lines += ["", "Per record:"] + detail
    text = "\n".join(lines)
    print(text)
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    (out / "baseline_comparison.txt").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
