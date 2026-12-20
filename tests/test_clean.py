import pytest

from graphask.ingest.clean import clean_text, is_heading


def test_rejoins_hyphenated_words():
    assert clean_text("incredi-\nble potential") == "incredible potential"


def test_normalizes_ligatures():
    assert clean_text("\ufb01nd a \ufb01t") == "find a fit"


def test_joins_broken_words():
    assert clean_text("one line\nsecond line") == "one line second line"


@pytest.mark.parametrize(
    "line",
    [
        "1. Introduction",
        "3.1 Graph Attention Networks",
        "4.2.1. Training Details",
        "A.1 Proof of Theorem 2",
        "R EFERENCES",
    ],
)
def test_is_heading_accepts_headings(line):
    assert is_heading(line)


@pytest.mark.parametrize(
    "line",
    [
        "2 layers are stacked",
        "100 nodes, 500 edges",
        "2023 was a big year for GNNs",
        "12",
        "1 https://github.com/foo",
        "J. Smith and K.Lee, 2020.",
        "3 The baseline uses a lot of textt that wraps onto the next line.",
    ],
)
def test_is_heading_rejects_body_text(line):
    assert not is_heading(line)
