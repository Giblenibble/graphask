import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from graphask.ingest.structure import Block

EXTRACTION_VERSION = 1
EXTRACTED_DIR = Path("data/processed/extraction")


def save_document(paper: dict, blocks: list[Block], path: Path) -> None:
    payload = {
        "extraction_version": EXTRACTION_VERSION,
        "id": paper["id"],
        "title": paper["title"],
        "blocks": [asdict(b) for b in blocks],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")


def load_document(path: Path) -> tuple[dict, list[Block]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    blocks = [Block(**b) for b in payload["blocks"]]
    info = {"id": payload["id"], "title": payload["title"]}
    return info, blocks


def is_current(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    return payload.get("extraction_version") == EXTRACTION_VERSION


def quality_flags(blocks: list[Block]) -> list[str]:
    kinds = Counter(b.kind for b in blocks)
    flags = []
    if kinds["body"] < 10:
        flags.append(f"only {kinds['body']} body blocks")
    if not kinds["heading"]:
        flags.append("no headings")
    if not kinds["reference"]:
        flags.append("no references section")
    return flags
