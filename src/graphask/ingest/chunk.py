import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from itertools import groupby
from pathlib import Path

from graphask.ingest.structure import Block

DEFAULT_CHUNK_WORDS = 350
DEFAULT_OVERLAP_WORDS = 50
DEFAULT_MAX_TOKENS = 450
DEFAULT_OVERLAP_TOKENS = 50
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


def _window_end(
    costs: list[int],
    start: int,
    max_words: int,
    max_tokens: int,
) -> int:
    end, used = start, 0
    while end < len(costs) and end - start < max_words:
        if end > start and used + costs[end] > max_tokens:
            break
        used += costs[end]
        end += 1
    return end


def _next_start(
    costs: list[int],
    start: int,
    end: int,
    max_words: int,
    max_tokens: int,
) -> int:
    new, used = end, 0
    while new - 1 > start and end - new < max_words and used + costs[new - 1] <= max_tokens:
        new -= 1
        used += costs[new]
    return new


def chunk_document(
    paper_id: str,
    title: str,
    blocks: list[Block],
    chunk_words: int = DEFAULT_CHUNK_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
    count_tokens: Callable[[str], int] | None = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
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

    # without a tokenizer, every words costs 0, so only the word limits apply
    costs = [count_tokens(w) if count_tokens else 0 for w in words]
    chunks: list[Chunk] = []
    start = 0
    while start < len(words):
        end = _window_end(costs, start, chunk_words, max_tokens)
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
        start = _next_start(costs, start, end, overlap_words, overlap_tokens)
    return chunks


def chunk_by_section(paper_id: str, title: str, blocks: list[Block], **kwargs) -> list[Chunk]:
    chunks: list[Chunk] = []
    pending: list[Block] = []
    for section, group in groupby(blocks, key=lambda b: b.section):
        group = list(group)
        pending += group
        if all(b.kind == "heading" for b in group):
            continue
        for c in chunk_document(paper_id, title, pending, **kwargs):
            chunks.append(replace(c, chunk_id=f"{paper_id}:{len(chunks)}", section=section))
        pending = []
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
