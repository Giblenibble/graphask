import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import arxiv

RAW_DIR = Path("data/raw/arxiv")
METADATA_PATH = Path("data/raw/arxiv_metadata.json")
PINNED_PATH = Path("benchmarks/pinned_papers.txt")
EXCLUDED_PATH = Path("benchmarks/excluded_papers.txt")

QUERIES = [
    'abs:"graph neural network" AND cat:cs.LG',
    'abs:"graph convolutional" AND cat:cs.LG',
    'abs:"graph attenntion" AND cat:cs.LG',
    'abs:"message passing" AND abs:graph AND cat:cs.LG',
]

MIN_YEAR = 2017
ID_BATCH = 40
STRONG_TERMS = ("graph neural network", "graph convolutional", "graph attention", "gnn")


def base_id(short_id: str) -> str:
    """'1609.02907v4' -> '1609.02907'."""
    return short_id.split("v")[0]


def is_relevant(title: str, abstract: str) -> bool:
    """True if the paper is actually about GNNs.

    'message passing' alone is ambiguous (it also appears in other fields),
    so it only counts when the text also mentions graphs.
    """
    text = f"{title} {abstract}".lower()
    if any(term in text for term in STRONG_TERMS):
        return True
    return "message passing" in text and "graph" in text


def is_withdrawn(title: str, abstract: str) -> bool:
    text = f"{title} {abstract}".lower()
    return "latest version has been withdrawn" in text


def read_id_file(path: Path) -> list[str]:
    ids = []
    for line in path.read_text().splitlines():
        line = line.split("#")[0].strip()
        if line and base_id(line) not in ids:
            ids.append(base_id(line))
    return ids


def pinned_ids() -> list[str]:
    return read_id_file(PINNED_PATH)


def excluded_ids() -> list[str]:
    return read_id_file(EXCLUDED_PATH) if EXCLUDED_PATH.exists() else []


class PermanentDownloadError(Exception):
    """Server response: file does not exist. Retrying is useless."""


def fetch_file(url: str, dest: Path, attempts: int = 4) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "graphask-research-project"})
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                dest.write_bytes(resp.read())
            return
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500 and e.code != 429:
                raise PermanentDownloadError(f"HTTP {e.code}") from e
            error = e
        except Exception as e:
            error = e
        if attempt == attempts:
            raise error
        wait = 10 * attempt
        print(f" retry {attempt}/{attempts - 1} after error: {error} (waiting {wait}s)")
        time.sleep(wait)


def to_record(r: arxiv.Result) -> dict:
    pid = r.get_short_id().replace("/", "_")
    return {
        "id": pid,
        "title": r.title,
        "authors": [a.name for a in r.authors],
        "published": r.published.isoformat(),
        "abstract": r.summary,
        "pdf": str(RAW_DIR / f"{pid}.pdf"),
        "pdf_url": r.pdf_url,
    }


def load_records() -> dict[str, dict]:  # Collected records keyed by arXiv id
    if not METADATA_PATH.exists():
        return {}
    return {base_id(rec["id"]): rec for rec in json.loads(METADATA_PATH.read_text())}


def fetch_by_ids(client: arxiv.Client, ids: list[str]) -> list[arxiv.Result]:
    found = []
    for i in range(0, len(ids), ID_BATCH):
        batch = ids[i : i + ID_BATCH]
        search = arxiv.Search(id_list=batch, max_results=len(batch))
        found.extend(client.results(search))
    return found


def collect_records(target: int, per_query: int) -> dict[str, dict]:  # Collect corpus papers
    excluded = set(excluded_ids())
    records = {bid: rec for bid, rec in load_records().items() if bid not in excluded}
    client = arxiv.Client(page_size=100, delay_seconds=3, num_retries=3)

    missing = [i for i in pinned_ids() if i not in records]
    if missing:
        print(f"Fetching {len(missing)} pinned papers not yet saved")
        for r in fetch_by_ids(client, missing):
            records[base_id(r.get_short_id())] = to_record(r)

    for query in QUERIES:
        if len(records) >= target:
            break
        print(f"Searching: {query}")
        search = arxiv.Search(
            query=query, max_results=per_query, sort_by=arxiv.SortCriterion.Relevance
        )
        for r in client.results(search):
            if len(records) >= target:
                break
            bid = base_id(r.get_short_id())
            if bid in records or bid in excluded or r.published.year < MIN_YEAR:
                continue
            if is_withdrawn(r.title, r.summary):
                continue
            if is_relevant(r.title, r.summary):
                records[bid] = to_record(r)
    return records


def existing_pdf(bid: str) -> Path | None:  # check if paper already collected
    return next(RAW_DIR.glob(f"{bid}*.pdf"), None)


def run(target: int = 400, per_query: int = 400) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    records = collect_records(target, per_query)
    METADATA_PATH.write_text(json.dumps(list(records.values()), indent=2))
    print(f"Selected {len(records)} papers & metadata saved to {METADATA_PATH}")

    failed = []
    unavailable = []
    todo = [(bid, rec) for bid, rec in records.items() if not existing_pdf(bid)]
    for n, (_bid, rec) in enumerate(todo, start=1):
        print(f"[{n}/{len(todo)}] downloading {rec['id']}")
        url = rec.get("pdf_url") or f"https://arxiv.org/pdf/{rec['id']}"
        try:
            fetch_file(url, Path(rec["pdf"]))
            time.sleep(3)
        except PermanentDownloadError as e:
            print(f"Unavailable {rec['id']}: {e}")
            unavailable.append(_bid)
        except Exception as e:
            print(f"  FAILED {rec['id']}: {e}")
            failed.append(rec["id"])

    have = sum(1 for bid in records if existing_pdf(bid))
    print(f"Done: {have}/{len(records)} PDFs on disk")
    if failed:
        print(f"{len(failed)} failed; re-run to retry: {failed}")
    lost = [i for i in pinned_ids() if i not in records or not existing_pdf(i)]
    if lost:
        print(f"WARNING: pinned papers missing metadata or PDF: {lost}")
