import re
from dataclasses import dataclass, field
from pathlib import Path

from graphask.ingest.clean import REFERENCE_HEADINGS, extract_pdf, is_heading

CAPTION_RE = re.compile(r"^(figure|fig\.|table)\s+\d+", re.IGNORECASE)
NUMBERING_RE = re.compile(r"^(?:\d+\.?|[ivxlc]+\.)")
REFS_INLINE_RE = re.compile(
    r"^(?:(?:\d+|[IVXLC]+)\.?\s+)?(?:references|bibliography)\s+\S", re.IGNORECASE
)
REFS_NUMBERED_RE = re.compile(
    r"^(?:(?:\d+|[IVXLC]+)\.?\s+)?(?:references|bibliography)\s+\[1\]", re.IGNORECASE
)
APPENDIX_RE = re.compile(r"^[A-Z](\.\d+)*\.?\s+[A-Z][^.,]{3,70}$")
YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
BRACKET_ENTRY_RE = re.compile(r"^\[\d+\]")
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


def is_references_heading(text: str) -> bool:
    compact = NUMBERING_RE.sub("", re.sub(r"\s+", "", text).lower())
    return compact in REFERENCE_HEADINGS


def looks_like_bibliography(texts: list[str], i: int) -> bool:
    following = texts[i + 1 : i + 11]
    return any(YEAR_RE.search(t) or BRACKET_ENTRY_RE.match(t) for t in following)


def is_appendix_start(text: str) -> bool:
    if text.lower().startswith("appendix"):
        return True
    return bool(APPENDIX_RE.match(text)) and " and " not in text


def classify(text: str) -> str:
    short = len(text) <= 100 and len(text.split()) <= 12
    heading_like = is_heading(text) or is_appendix_start(text) or is_references_heading(text)
    if short and not TERMINAL_RE.search(text) and heading_like:
        return "heading"
    if CAPTION_RE.match(text):
        return "caption"
    return "body"


def _unheaded_start(blocks: list[Block]) -> int | None:
    for i, b in enumerate(blocks):
        if b.kind == "body" and b.text.startswith("[1]") and len(b.text) > 30:
            later = blocks[i + 1 : i + 26]
            if sum(1 for x in later if BRACKET_ENTRY_RE.match(x.text)) >= 3:
                return i
    return None


def tag_references(blocks: list[Block]) -> None:
    texts = [b.text for b in blocks]

    def starts_section(i: int) -> bool:
        b = blocks[i]
        heading = (
            b.kind == "heading"
            and is_references_heading(b.text)
            and looks_like_bibliography(texts, i)
        )
        merged = (
            b.kind == "body"
            and REFS_INLINE_RE.match(b.text)
            and (YEAR_RE.search(b.text[:200]) or REFS_NUMBERED_RE.match(b.text))
        )
        return bool(heading or merged)

    fallback = None
    if not any(starts_section(i) for i in range(len(blocks))):
        fallback = _unheaded_start(blocks)

    in_refs = False
    for i, b in enumerate(blocks):
        if not in_refs:
            if starts_section(i) or i == fallback:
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
