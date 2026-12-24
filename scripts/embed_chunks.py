import argparse
import statistics
import sys

sys.path.insert(0, "src")
from graphask.retrieval.embeddings import (
    MODEL_NAME,
    embedding_path,
    encode_documents,
    load_model,
    save_embeddings,
    token_lengths,
)

from graphask.ingest.chunk import CHUNKS_DIR, load_chunks

parser = argparse.ArgumentParser(description="Embed every chunk with a sentence-embedding model.")
parser.add_argument("--file", default="fixed_350_50.jsonl")
parser.add_argument("--model", default=MODEL_NAME)
parser.add_argument("--batch", type=int, default=32)
parser.add_argument("--check-only", action="store_true", help="only report token lengths")
args = parser.parse_args()

chunks = load_chunks(CHUNKS_DIR / args.file)
texts = [c.text for c in chunks]
print(f"{len(chunks)} chunks; loading {args.model} (first run downloads it)")
model = load_model(args.model)

lengths = token_lengths(model, texts)
limit = model.max_seq_length
over = sum(1 for n in lengths if n > limit)
print(f"model limit: {limit} tokens")
print(f"tokens per chunk: median {statistics.median(lengths):.0f}, max {max(lengths)}")
share = over / len(lengths)
print(f"chunks longer the limit (the end would be cut off): {over} ({share:.1%})")
if args.check_only:
    sys.exit(0)

matrix = encode_documents(model, texts, args.batch)
path = embedding_path(args.file, args.model)
save_embeddings(matrix, [c.chunk_id for c in chunks], args.model, path)
print(f"saved {matrix.shape} vectors to {path}")
