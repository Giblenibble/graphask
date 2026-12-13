import argparse
import statistics
import sys
from collections import Counter

sys.path.insert(0, "src")
from graphask.ingest.chunk import (
    CHUNKS_DIR,
    DEFAULT_CHUNK_WORDS,
    DEFAULT_OVERLAP_WORDS,
    chunk_document,
    drop_reference_like,
    save_chunks,
)
from graphask.ingest.store import EXTRACTED_DIR, load_document

parser = argparse.ArgumentParser(description="Fixed-size chunks from the extracted papers.")
parser.add_argument("--words", type=int, default=DEFAULT_CHUNK_WORDS)
parser.add_argument("--overlap", type=int, default=DEFAULT_OVERLAP_WORDS)
args = parser.parse_args()

files = sorted(EXTRACTED_DIR.glob("*.json"))
all_chunks = []
per_paper = {}
for path in files:
    info, blocks = load_document(path)
    paper_id = info["id"].split("v")[0]
    chunks = chunk_document(paper_id, info["title"], blocks, args.words, args.overlap)
    per_paper[paper_id] = len(chunks)
    all_chunks.extend(chunks)

kept, dropped = drop_reference_like(all_chunks)
out = CHUNKS_DIR / f"fixed_{args.words}_{args.overlap}.jsonl"
save_chunks(kept, out)
save_chunks(dropped, CHUNKS_DIR / "dropped_reference_like.jsonl")  # False positives

sizes = [c.n_words for c in kept]
counts = list(per_paper.values())
print(f"{len(files)} papers -> {len(kept)} chunks saved to {out}")
dropped_by_paper = Counter(c.paper_id for c in dropped)
print(
    f"Dropped as reference-like (untagged bibliographies): "
    f"{len(dropped)} chunks from {len(dropped_by_paper)} papers"
)
print(f"   most affected: {dropped_by_paper.most_common(8)}")
median_words = statistics.median(sizes)
print(f"words per chunk: {min(sizes)}, median {median_words:.0f}, max {max(sizes)}")
median_chunks = statistics.median(counts)
print(f"Chunks per paper: min {min(counts)}, median {median_chunks:.0f}, max {max(counts)}")
empty = [pid for pid, n in per_paper.items() if n == 0]
print(f"papers with no chunks: {empty if empty else 'none'}")
print(f"chunks under 100 words (mostly document tails): {sum(1 for n in sizes if n < 100)}")
few = sorted(pid for pid, n in per_paper.items() if n < 3)
print(f"papers with fewer than 3 chunks: {few if few else 'none'}")
