import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from graphask.ingest.structure import Block

DEFAULT_CHUNK_WORDS = 350
DEFAULT_OVERLAP_WORDS = 50
CHUNKS_DIR = Path("data/processed/chunks")

NUMBERED_ENTRY_RE = re.compile(r"\[\d{1,3}]\s+[A-Z]")


@dataclass
class Chunk:
    chunk_id: str
    paper_id: str
    title: str
    text: str
    page_start: int
    page_end: int
    section: str
    n_words: int


def chunk_document(
    paper_id: str,
    title: str,
    blocks: list[Block],
    chunk_words: int = DEFAULT_CHUNK_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
) -> list[Chunk]:
    if overlap_words >= chunk_words:
        raise ValueError("overlap_words must be smaller than chunk_words")
    kept = [b for b in blocks if b.kind != "reference"]
    words: list[str] = []
    owner: list[str] = []
    for index, block in enumerate(kept):
        for word in block.text.split():
            words.append(word)
            owner.append(index)

    chunks: list[Chunk] = []
    step = chunk_words - overlap_words
    start = 0
    while start < len(words):
        end = min(start + chunk_words, len(words))
        first, last = kept[owner[start]], kept[owner[end - 1]]
        chunks.append(
            Chunk(
                chunk_id=f"{paper_id}:{len(chunks)}",
                paper_id=paper_id,
                title=title,
                text=" ".join(words[start:end]),
                page_start=first.page,
                page_end=last.page_end,
                section=first.section,
                n_words=end - start,
            )
        )
        if end == len(words):
            break
        start += step
    return chunks


def is_reference_chunk(text: str) -> bool:
    return len(NUMBERED_ENTRY_RE.findall(text)) >= 5


def drop_reference_like(chunks: list[Chunk]) -> tuple[list[Chunk], list[Chunk]]:
    kept = [c for c in chunks if not is_reference_chunk(c.text)]
    dropped = [c for c in chunks if is_reference_chunk(c.text)]
    return kept, dropped


def save_chunks(chunks: list[Chunk], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")


def load_chunks(path: Path) -> list[Chunk]:
    with path.open(encoding="utf-8") as f:
        return [Chunk(**json.loads(line)) for line in f if line.strip()]
