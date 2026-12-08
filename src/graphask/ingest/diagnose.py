import re

from graphask.ingest.structure import (
    BRACKET_ENTRY_RE,
    YEAR_RE,
    classify,
    is_references_heading,
    looks_like_bibliography,
)


def _spaced(word: str) -> str:
    return r"\s*".join(word)


HEADING_WORDS = [
    "references",
    "bibliography",
    "notesandreferences",
    "literaturecited",
    "workscited",
]
_ALTERNATIVES = "|".join(_spaced(word) for word in HEADING_WORDS)

REFS_START = re.compile(
    rf"^\W*(?:(?:\d+|[IVXLC]+)\W+)?(?:{_ALTERNATIVES})\b",
    re.IGNORECASE,
)


def diagnose(raw_pages: list[list[str]], filtered_pages: list[list[str]]) -> list[str]:
    kept = [set(page) for page in filtered_pages]
    flat = [text for page in filtered_pages for text in page]
    findings = []
    for page_no, page in enumerate(raw_pages, start=1):
        for text in page:
            if not REFS_START.match(text):
                continue
            shown = repr(text[:70])
            if text not in kept[page_no - 1]:
                findings.append(f"DROPPED p{page_no}: removed by the filters: {shown}")
                continue
            kind = classify(text)
            if kind != "heading":
                findings.append(f"NOT-HEADING p{page_no}: classified as {kind}: {shown}")
            elif not is_references_heading(text):
                findings.append(f"MISMATCH p{page_no}: heading not recognised: {shown}")
            elif not looks_like_bibliography(flat, flat.index(text)):
                start = flat.index(text)
                window = flat[start : start + 10]
                years = sum(1 for t in window if YEAR_RE.search(t))
                numbered = sum(1 for t in window if BRACKET_ENTRY_RE.match(t))
                findings.append(
                    f"NO-ENTRIES p{page_no}: no reference entries follow: {shown}\n"
                    f"           in the next 10 blocks: {years} with a year, {numbered} numbered\n"
                    f"           next blocks: {[t[:60] for t in window[:5]]}"
                )
            else:
                findings.append(f"SHOULD-WORK p{page_no}: {shown}")
    if not findings:
        mentions = [
            f"p{number}: {text[:60]!r}"
            for number, page in enumerate(raw_pages, start=1)
            for text in page
            if len(text) < 120 and ("reference" in text.lower() or "bibliograph" in text.lower())
        ]
        findings.append(
            "NOT-FOUND: no block starts with 'References' or 'Bibliograph'\n"
            f"          short blocks mentioning them: {mentions[:3]}\n"
            f"          last blocks: {[t[:60] for t in flat[-3:]]}"
        )
    return findings
