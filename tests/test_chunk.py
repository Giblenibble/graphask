import pytest

from graphask.ingest.chunk import (
    chunk_document,
    drop_reference_like,
    is_reference_chunk,
    load_chunks,
    save_chunks,
)
from graphask.ingest.structure import Block


def words(n, prefix="w"):
    return " ".join(f"{prefix}{i}" for i in range(n))


def test_chunks_have_the_requested_size_and_overlap():
    blocks = [Block(words(1000), 1)]
    chunks = chunk_document("p1", "T", blocks, chunk_words=100, overlap_words=20)
    assert len(chunks) == 13
    assert all(c.n_words <= 100 for c in chunks)
    assert chunks[0].n_words == 100
    first, second = chunks[0].text.split(), chunks[1].text.split()
    assert first[-20:] == second[:20]
    assert chunks[-1].text.split()[-1] == "w999"


def test_every_word_appears_in_some_chunk():
    blocks = [Block(words(257), 1)]
    chunks = chunk_document("p1", "T", blocks, chunk_words=50, overlap_words=10)
    covered = {w for c in chunks for w in c.text.split()}
    assert covered == {f"w{i}" for i in range(257)}


def test_reference_blocks_are_left_out():
    blocks = [Block(words(30), 1), Block("secret bibliography text", 2, "reference")]
    chunks = chunk_document("p1", "T", blocks, chunk_words=100, overlap_words=10)
    assert len(chunks) == 1
    assert "bibliography" not in chunks[0].text


def test_chunks_record_pages_section_and_ids():
    blocks = [
        Block("1. Introduction", 1, "heading", section="1. Introduction"),
        Block(words(60, "a"), 1, section="1. Introduction"),
        Block(words(60, "b"), 2, section="2. Methods"),
    ]
    chunks = chunk_document("1609.02907", "GCN", blocks, chunk_words=80, overlap_words=10)
    assert [c.chunk_id for c in chunks] == ["1609.02907:0", "1609.02907:1"]
    assert chunks[0].section == "1. Introduction"
    assert chunks[0].page_start == 1
    assert chunks[1].page_end == 2
    assert chunks[1].title == "GCN"


def test_a_paragraph_spanning_pages_keeps_its_page_range():
    blocks = [Block(words(40), 3, page_end=4)]
    chunk = chunk_document("p1", "T", blocks, chunk_words=100, overlap_words=10)[0]
    assert (chunk.page_start, chunk.page_end) == (3, 4)


def test_empty_document_gives_no_chunks():
    assert chunk_document("p1", "T", []) == []
    assert chunk_document("p1", "T", [Block("x", 1, "reference")]) == []


def test_overlap_must_be_smaller_than_the_chunk():
    with pytest.raises(ValueError):
        chunk_document("p1", "T", [Block("a b c", 1)], chunk_words=10, overlap_words=10)


def test_numbered_bibliography_chunks_are_detected():
    entries = " ".join(f"[{n}] Y. Huang, Q. Zhou, A title, Journal." for n in range(1, 8))
    assert is_reference_chunk(entries)
    assert not is_reference_chunk("As shown in [3] and [12], the method words well here.")


def test_drop_reference_like_splits_chunks():
    body = chunk_document("p1", "T", [Block(words(40), 1)])
    bib_text = " ".join(f"[{n}] A. Author, Title." for n in range(1, 8))
    bib = chunk_document("p2", "T", [Block(bib_text, 1)])
    kept, dropped = drop_reference_like(body + bib)
    assert [c.paper_id for c in kept] == ["p1"]
    assert [c.paper_id for c in dropped] == ["p2"]


def test_save_and_load_round_trip_keeps_unicode(tmp_path):
    chunks = chunk_document("p1", "Graphs ~ and ⇠", [Block("symbols ~ here", 1)])
    path = tmp_path / "out" / "chunks.jsonl"
    save_chunks(chunks, path)
    assert load_chunks(path) == chunks


def test_token_budget_limits_dense_text():
    blocks = [Block(words(300), 1)]
    chunks = chunk_document(
        "p1", "T", blocks, count_tokens=lambda w: 5, max_tokens=100, overlap_tokens=20
    )
    assert all(c.n_words * 5 <= 100 for c in chunks)
    assert chunks[0].text.split()[-4:] == chunks[1].text.split()[:4]
    assert {w for c in chunks for w in c.text.split()} == set(words(300).split())


def test_a_single_oversized_word_does_not_stall():
    blocks = [Block("a b c", 1)]
    chunks = chunk_document("p1", "T", blocks, count_tokens=lambda w: 999, max_tokens=100)
    assert [c.text for c in chunks] == ["a", "b", "c"]
