import re
from dataclasses import dataclass, field
from pathlib import Path

from graphask.ingest.clean import extract_pdf, is_heading

CAPTION_RE = re.compile(r"^(figure|fig.\.|table)\s+\d+", re.IGNORECASE)
REFERENCES_RE = re.compile(r"^(\d+\.?\s+)?(references|bibliography)$", re.IGNORECASE)
APPENDIX_RE = re.compile(r"^[A-Z](\.\d+)*\.?\s+[A-Z][^.,]{3,70}$")
YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
TERMINAL_RE = re.compile(r"[.!?:]['\")\]]*$")
BULLET_STARTS = ("•", "-", "- ")


@dataclass
class Block:
    text: str
    page: int
    kind: str = "body"
    page_end: int = 0
    section: str = ""
    seams: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.page_end:
            self.page_end = self.page


def is_appendix_start(text: str) -> bool:
    if text.lower().startswith("appendix"):
        return True
    return bool(APPENDIX_RE.match(text)) and " and " not in text


def classify(text: str) -> str:
    short = len(text) <= 100 and len(text.split()) <= 12
    if short and not TERMINAL_RE.search(text) and (is_heading(text) or is_appendix_start(text)):
        return "heading"
    if CAPTION_RE.match(text):
        return "caption"
    return "body"


def tag_references(blocks: list[Block]) -> None:
    earliest = int(len(blocks) * 0.3)
    in_refs = False
    for i, b in enumerate(blocks):
        if not in_refs:
            if i >= earliest and b.kind == "heading" and REFERENCES_RE.match(b.text):
                in_refs = True
                b.kind = "reference"
            continue
        ends_refs = b.kind == "heading" and is_appendix_start(b.text) and not YEAR_RE.search(b.text)
        if ends_refs:
            in_refs = False
        else:
            b.kind = "reference"


def _is_unfinished(text: str) -> bool:
    return not TERMINAL_RE.search(text) or text.count("(") > text.count(")")


def _can_continue(prev: Block, next: Block) -> bool:
    return (
        len(prev.text) >= 80
        and _is_unfinished(prev.text)
        and not next.text.startswith(BULLET_STARTS)
        and next.page - prev.page_end <= 1
    )


def _join(prev: Block, next: Block) -> Block:
    if prev.text.endswith("-") and next.text[:1].islower():
        text = prev.text[:-1] + next.text
    else:
        text = f"{prev.text} {next.text}"
    seam = f"...{prev.text[-40:]} <|> {next.text[:40]}..."
    return Block(
        text=text,
        page=prev.page,
        kind="body",
        page_end=next.page_end,
        section=prev.section,
        seams=[*prev.seams, seam],
    )


def merge_split_paragraphs(blocks: list[Block]) -> list[Block]:
    out: list[Block] = []
    open_idx: int | None = None
    for b in blocks:
        if b.kind != "body":
            out.append(b)
            if b.kind in ("heading", "reference"):
                open_idx = None
            continue
        if open_idx is not None and _can_continue(out[open_idx], b):
            out[open_idx] = _join(out[open_idx], b)
        else:
            out.append(b)
            open_idx = len(out) - 1
        if not _is_unfinished(out[open_idx].text):
            open_idx = None
    return out


def assign_sections(blocks: list[Block]) -> None:
    current = ""
    for b in blocks:
        if b.kind == "heading":
            current = b.text
        b.section = current


def build_document(pages: list[list[str]]) -> list[Block]:
    blocks = [
        Block(text=text, page=number, kind=classify(text))
        for number, page in enumerate(pages, start=1)
        for text in page
    ]
    tag_references(blocks)
    merged = merge_split_paragraphs(blocks)
    assign_sections(merged)
    return merged


def extract_document(path: str | Path) -> list[Block]:
    return build_document(extract_pdf(path))
