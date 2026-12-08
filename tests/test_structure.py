from graphask.ingest.clean import filter_pages
from graphask.ingest.structure import (
    Block,
    build_document,
    classify,
    merge_split_paragraphs,
    tag_references,
)

LONG = "This sentence is long enough to be considered as a paragraph so useful for testing"


def test_classify_heading_captions_and_body():
    assert classify("1. Introduction") == "heading"
    assert classify("Abstract") == "heading"
    assert classify("A Proofs") == "heading"
    assert classify("Figure 1. A network predicts quantum properties of a molecule.") == "caption"
    assert classify(LONG + ".") == "body"


def test_numbered_sentence_is_not_a_heading():
    assert classify("1. We develop an MPNN which achieves state of the art results.") == "body"


def test_references_are_tagged_until_the_appendix():
    pages = [
        ["1. Introduction", LONG + "."] * 5,
        [
            "References",
            "[1] Kipf, T. N. and Welling, M. Semi-siupervised classification. ICLR, 2017.",
            "[2] Hamilton, W., Ying, Z. and Leskovec, J. Inductive representation learning. 2017.",
            "A Proofs",
            LONG + ".",
        ],
    ]
    doc = build_document(pages)
    assert [b.kind for b in doc[-5:]] == ["reference", "reference", "reference", "heading", "body"]


def test_references_heading_without_entries_is_ignored():
    blocks = [Block("References", 1, "heading")] + [Block(LONG + ".", 1) for _ in range(9)]
    tag_references(blocks)
    assert blocks[0].kind == "heading"


ENTRIES = [
    "[1] Kipf, T. N. and Welling, M. Semi-supervised classification. ICLR, 2017.",
    "[2] Hamilton, W., Ying, Z. and Leskovec, J. Inductive representation learning. 2017.",
    "[3] Velickovic, P. et al. Graph attention networks. ICLR, 2018.",
]


def test_references_early_in_a_document_with_a_long_appendix_are_tagged():
    pages = [
        ["1. Introduction", LONG + "."],
        ["References", *ENTRIES, "A Proofs", *[LONG + "."] * 30],
    ]
    doc = build_document(pages)
    kinds = [b.kind for b in doc]
    assert kinds[2:6] == ["reference"] * 4
    assert kinds[6] == "heading"
    assert set(kinds[7:]) == {"body"}


def test_heading_merged_with_the_first_entry_is_tagged():
    merged = "References [Bello et al., 2016] Irwan Bello, Hiev Pham, and Quoc V. Le. Title"
    pages = [["1. Introduction", LONG + "."] * 3, [merged, *ENTRIES]]
    doc = build_document(pages)
    assert [b.kind for b in doc[-4:]] == ["reference"] * 4


def test_small_caps_and_roman_numeral_headings_are_recognised():
    for heading in ["R EFERENCES", "VII. REFERENCES", "7 Bibliography", "REFERENCES"]:
        assert classify(heading) == "heading", heading
        doc = build_document([["1. Introduction", LONG + "."], [heading, *ENTRIES]])
        assert [b.kind for b in doc[-4:]] == ["reference"] * 4, heading


def test_reference_headings_survive_the_short_block_filter():
    for heading in ["Bibliography", "R EFERENCES"]:
        assert heading in filter_pages([["1. Introduction", heading, *ENTRIES]])[0]


def test_paragraph_continues_across_a_caption():
    blocks = [
        Block(LONG + " as shown by (Smith et al., 2012;", 1),
        Block("Figure 1. A caption that floats in the middle of the paragraph.", 1, "caption"),
        Block("Jones et al., 2013) in earlier work.", 1),
    ]
    merged = merge_split_paragraphs(blocks)
    assert [b.kind for b in merged] == ["body", "caption"]
    assert "Smith et al., 2012; Jones et al., 2013) in earlier work." in merged[0].text
    assert len(merged[0].seams) == 1


def test_paragraph_continues_across_a_page_and_keeps_both_pages():
    blocks = [Block(LONG + " and the next page", 1), Block("continues here.", 2)]
    merged = merge_split_paragraphs(blocks)
    assert len(merged) == 1
    assert (merged[0].page, merged[0].page_end) == (1, 2)


def test_hyphenated_word_is_rejoined_across_blocks():
    blocks = [Block(LONG + " an interna-", 1), Block("tional example.", 2)]
    assert merge_split_paragraphs(blocks)[0].text.endswith("an international example.")


def test_finished_paragraphs_are_not_merged():
    blocks = [Block(LONG + ".", 1), Block("A new paragraph starts here.", 1)]
    assert len(merge_split_paragraphs(blocks)) == 2


def test_headings_stop_a_merge():
    blocks = [Block(LONG + " and then", 1), Block("2. Methods", 1, "heading"), Block("Text.", 1)]
    assert len(merge_split_paragraphs(blocks)) == 3


def test_bullets_short_blocks_and_far_pages_are_not_merged():
    unfinished = LONG + " and then"
    assert len(merge_split_paragraphs([Block(unfinished, 1), Block("• A bullet item.", 1)])) == 2
    assert len(merge_split_paragraphs([Block("Short and unfinished", 1), Block("more.", 1)])) == 2
    assert len(merge_split_paragraphs([Block(unfinished, 1), Block("more text here.", 3)])) == 2


def test_sections_follow_the_latest_heading():
    pages = [["1. Introduction", LONG + ".", "2. Methods", LONG + "."]]
    doc = build_document(pages)
    intro, methods = "1. Introduction", "2. Methods"
    assert [b.section for b in doc] == [intro, intro, methods, methods]


def test_open_parenthesis_continues_even_after_a_period():
    first = Block(LONG + " as in earlier work (Krizhevsky et al.", 1)
    blocks = [first, Block("2012) and more.", 2)]
    merged = merge_split_paragraphs(blocks)
    assert len(merged) == 1
    assert "et al. 2012) and more." in merged[0].text


def test_ieee_heading_merged_with_a_numbered_first_entry_is_tagged():
    merged = 'REFERENCES [1] M. Nguyen, Q. Do, and Z. Yang, "A study of networks", IEEE trans.'
    entry = '[2] A. Author and B. Author, "Another title," IEEE trans., vol. 3, pp 1-9.'
    doc = build_document([["1. Introduction", LONG + "."] * 3, [merged, entry]])
    assert [b.kind for b in doc[-2:]] == ["reference", "reference"]


def text_entries_split_over_several_blocks_still_count_as_a_bibliography():
    pages = [
        ["1. Introduction", LONG + "."],
        [
            "References",
            "[1] A. Author, B. Author, C. Author",
            "Title of a paper, in: Proceedings of a conference, pp. 1-10",
            "[2] D. Auhtor, E. Author",
            "Another title and its venue",
        ],
    ]
    doc = build_document(pages)
    assert [b.kind for b in doc[-5:]] == ["reference"] * 5


def test_notes_and_references_heading_is_recognised_and_survives_the_filter():
    assert classify("Notes and references") == "heading"
    assert "Notes and references" in filter_pages([["Intro text", "Notes and references"]])[0]
    doc = build_document([["1. Intorduction", LONG + "."], ["Notes and references", *ENTRIES]])
    assert [b.kind for b in doc[-4:]] == ["reference"] * 4


def test_one_entry_directly_under_the_heading_is_enough_evidence():
    pages = [
        ["1. Introduction", LONG + "."],
        [
            "REFERENCES",
            "[1] B. Perozzi, R. Al-Rfou, and S. Skiena, Deepwalk: Online learning",
            "(a) GCN based models with noisy graphs (b) GAT based models with noise",
            "(c) GCN based models with noisy features (d) GAT based models",
        ],
    ]
    doc = build_document(pages)
    assert doc[2].kind == "reference" and doc[3].kind == "reference"


def test_numbered_bibliography_without_a_heading_is_found():
    entries = [f"[{n}] A. Author and B. Author, A long enough title, Journal." for n in range(1, 6)]
    doc = build_document([["1. Introduction", LONG + "."], entries])
    assert [b.kind for b in doc[-5:]] == ["reference"] * 5
    assert doc[1].kind == "body"
