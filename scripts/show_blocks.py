import sys

sys.path.insert(0, "src")
import pymupdf

from graphask.ingest.clean import extract_blocks, filter_pages
from graphask.ingest.fetch import existing_pdf

pdf = existing_pdf(sys.argv[1])
if pdf is None:
    sys.exit(f"No PDF found for {sys.argv[1]}")
with pymupdf.open(pdf) as doc:
    raw = [extract_blocks(page) for page in doc]
pages = filter_pages(raw)

print(f"{len(raw)} pages; blocks kept per page: {[len(p) for p in pages]}")
print("   short blocks mentioning 'reference' or 'bibliograph' (raw, any position)")
found = 0
for number, page in enumerate(raw, start=1):
    for text in page:
        low = text.lower()
        if len(text) < 120 and ("reference" in low or "bibliograph" in low):
            print(f"p{number}: {text!r}")
            found += 1
if not found:
    print("(none)")

print("last 8 kept blocks:\n")
flat = [(n, t) for n, page in enumerate(pages, start=1) for t in page]
for number, text in flat[-8:]:
    print(f"p{number}: {text[:110]!r}")
