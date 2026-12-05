import sys
from collections import Counter

sys.path.insert(0, "src")
from graphask.ingest.structure import extract_document

blocks = extract_document(sys.argv[1])
print(f"{len(blocks)} blocks: {dict(Counter(b.kind for b in blocks))}")

print("\n   headings")
for b in blocks:
    if b.kind == "heading":
        print(f"p{b.page}: {b.text}")

print("\n   paragraph merging")
for b in blocks:
    for seam in b.seams:
        print(f"p{b.page}-{b.page_end}: {seam}")

refs = [b for b in blocks if b.kind == "reference"]
print(f"\n    references blocks: {len(refs)}")
if refs:
    print(f"First: p{refs[0].page}: {refs[0].text[:80]}")
    print(f"Last: p{refs[-1].page}: {refs[-1].text[:80]}")

print("\n   first few blocks")
for b in blocks[:12]:
    print(f"[{b.kind} p{b.page}] {b.text[:110]!r}")
