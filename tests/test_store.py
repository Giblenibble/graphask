import json

from graphask.ingest import store
from graphask.ingest.store import is_current, load_document, quality_flags, save_document
from graphask.ingest.structure import Block

PAPER = {"id": "1609.02907v4", "title": "Semi-Supervised Classification with GCNs"}


def sample_blocks():
    return [
        Block("1. Introduction", 1, "heading", section="1. Introduction"),
        Block("Symbols like ~ and ⇠ appear in text.", 1, section="1. Introduction"),
    ]


def test_save_and_load_round_trip_keeps_unicode(tmp_path):
    path = tmp_path / "paper.json"
    save_document(PAPER, sample_blocks(), path)
    info, blocks = load_document(path)
    assert info == PAPER
    assert blocks == sample_blocks()
    assert "~" in blocks[1].text


def test_is_current_checks_version(tmp_path, monkeypatch):
    path = tmp_path / "paper.json"
    assert not is_current(path)
    save_document(PAPER, sample_blocks(), path)
    assert is_current(path)
    monkeypatch.setattr(store, "EXTRACTION_VERSION", store.EXTRACTION_VERSION + 1)
    assert not is_current(path)


def test_is_current_is_false_for_a_corrupt_file(tmp_path):
    path = tmp_path / "paper.json"
    path.write_text("{not json", encoding="utf-8")
    assert not is_current(path)


def test_saved_file_records_the_extraction_version(tmp_path):
    path = tmp_path / "paper.json"
    save_document(PAPER, sample_blocks(), path)
    assert json.loads(path.read_text(encoding="utf-8"))["extraction_version"] == (
        store.EXTRACTION_VERSION
    )


def test_quality_flags_report_missing_structure():
    flags = quality_flags([Block("Short", 1)])
    assert "only 1 body blocks" in flags
    assert "no headings" in flags
    assert "no references section" in flags


def test_quality_flags_are_empty_for_a_healthy_document():
    blocks = [Block("1. Introduction", 1, "heading"), Block("References", 9, "reference")]
    blocks += [Block(f"Paragraph {n}.", 1) for n in range(12)]
    assert quality_flags(blocks) == []
