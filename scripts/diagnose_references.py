import json
import sys
from collections import Counter

sys.path.insert(0, "src")
import pymupdf

from graphask.ingest.clean import extract_blocks, filter_pages
from graphask.ingest.diagnose import diagnose
from graphask.ingest.fetch import METADATA_PATH, base_id, existing_pdf
from graphask.ingest.store import EXTRACTED_DIR, load_document

wanted = set(sys.argv[1:])
results: dict[str, list[str]] = {}

for rec in json.loads(METADATA_PATH.read_text()):
    bid = base_id(rec["id"])
    saved = EXTRACTED_DIR / f"{bid}.json"
    if (wanted and bid not in wanted) or not saved.exists():
        continue
    if not wanted:
        _, blocks = load_document(saved)
        if any(b.kind == "reference" for b in blocks):
            continue
    pdf = existing_pdf(bid)
    if pdf is None:
        continue
    with pymupdf.open(pdf) as doc:
        raw = [extract_blocks(page) for page in doc]
    results[bid] = diagnose(raw, filter_pages(raw))

counts = Counter(f.split()[0].rstrip(":") for found in results.values() for f in found)
print(f"{len(results)} papers examined. Findings by category: {dict(counts)}")
lines = [f"{bid}: {f}" for bid, found in sorted(results.items()) for f in found]
report = EXTRACTED_DIR.parent / "references_diagnosis.txt"
report.write_text("\n".join(lines), encoding="utf-8")

shown = Counter()
for line in lines:
    category = line.split(": ", 1)[1].split()[0].rstrip(":")
    if shown[category] < 3:
        shown[category] += 1
        print(f"   {line}")
print(f"\nFull list: {report}")
