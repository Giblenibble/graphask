import argparse
import sys

sys.path.insert(0, "src")
from graphask.ingest.fetch import run  # noqa: E402

parser = argparse.ArgumentParser(description="Fetch the GNN paper corpus from arXiv.")
parser.add_argument("--target", type=int, default=400, help="number of papers to select")
parser.add_argument("--per-query", type=int, default=400, help="max results per search query")
args = parser.parse_args()
run(target=args.target, per_query=args.per_query)
