import argparse
import json
import sys

sys.path.insert(0, "src")
from graphask.ingest.fetch import METADATA_PATH, base_id, existing_pdf
from graphask.ingest.store import (
    EXTRACTED_DIR,
    is_current,
    load_document,
    quality_flags,
    save_document,
)
from graphask.ingest.structure import extract_document

parser = argparse.ArgumentParser(
    description="Extract every downloaded PDF data into data/processed"
)

parser.add_argument("--force", action="store_true", help="re-extract even if files are current")
args = parser.parse_args()

records = json.loads(METADATA_PATH.read_text())
problems: dict[str, list[str]] = {}
done = skipped = 0

for n, rec in enumerate(records, start=1):
    bid = base_id(rec["id"])
    out = EXTRACTED_DIR / f"{bid}.json"
    pdf = existing_pdf(bid)
    if pdf is None:
        problems[bid] = ["no PDF on disk"]
        continue
    if not args.force and is_current(out):
        skipped += 1
        continue
    print(f"[{n}/{len(records)}] extracting {bid}")
    try:
        save_document(rec, extract_document(pdf), out)
        done += 1
    except Exception as e:
        problems[bid] = [f"extraction failed: {e}"]

for rec in records:
    bid = base_id(rec["id"])
    out = EXTRACTED_DIR / f"{bid}.json"
    if bid in problems or not out.exists():
        continue
    _, blocks = load_document(out)
    flags = quality_flags(blocks)
    if flags:
        problems[bid] = flags

print(f"\nExtracted {done}, skipped {skipped} already current, {len(problems)} flagged")
report = [f"{bid}: {'; '.join(reasons)}" for bid, reasons in sorted(problems.items())]
report_path = EXTRACTED_DIR.parent / "extraction_report.txt"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text("\n".join(report), encoding="utf-8")
for line in report[:25]:
    print(f"   {line}")
if len(report) > 25:
    print(f"         and {len(report) - 25} more in {report_path}")
