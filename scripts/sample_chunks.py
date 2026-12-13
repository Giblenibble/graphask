import argparse
import random
import sys

sys.path.insert(0, "src")
from graphask.ingest.chunk import CHUNKS_DIR, load_chunks

parser = argparse.ArgumentParser(description = "print random chunks to check them by eye.")
parser.add_argument("--file", default = "fixed_350_50.jsonl")
parser.add_argument("--n", type = int, default = 5)
parser.add_argument("--seed", type = int, default = 0)
args = parser.parse_args()

chunks = load_chunks(CHUNKS_DIR / args.file)
for chunk in random.Random(args.seed).sample(chunks, args.n):
    print("=" * 100)
    print(f"{chunk.chunk_id} | {chunk.title}")
    print(f"pages {chunk.page_start} - { chunk.page_end} | section : {chunk.section!r}")
    print(f"START: {chunk.text[:400]}")
    print(f"END: ...{chunk.text[-200:]}")