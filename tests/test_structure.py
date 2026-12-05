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


def test_early_references_heading_is_ignored():
    blocks = [Block("References", 1, "heading")] + [Block(LONG + ".", 1) for _ in range(9)]
    tag_references(blocks)
    assert blocks[0].kind == "heading"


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
