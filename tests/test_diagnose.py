from graphask.ingest.diagnose import REFS_START, diagnose

BODY = "This sentence is long enough to be considered as a real paragraph of body text."


def pages_with(heading, before=10):
    entry = "[1] Kipf and Welling. Semi-supervised classification. 2017."
    return [[BODY] * before, [heading, entry]]


def categories(raw, filtered=None):
    return [f.split()[0].rstrip(":") for f in diagnose(raw, filtered or raw)]


def test_refs_start_matches_common_heading_styles():
    for text in ["References", "REFERENCES", "R EFERENCES", "VII. REFERENCES", "7 Bibliography"]:
        assert REFS_START.match(text), text
    assert not REFS_START.match("We cite the references in the appendix.")


def test_plain_heading_is_reported_as_should_work():
    assert categories(pages_with("References")) == ["SHOULD-WORK"]


def test_small_caps_heading_removed_by_the_filters_is_reported_as_dropped():
    raw = pages_with("R EFERENCES")
    filtered = [raw[0], raw[1][1:]]
    assert categories(raw, filtered) == ["DROPPED"]


def test_heading_merged_into_the_first_entry_is_not_a_heading():
    merged = "References [1] Kipf, T. N. and Welling, M. Semi-supervised classification. ICLR 2017."
    assert categories(pages_with(merged)) == ["NOT-HEADING"]


def test_heading_with_extra_words_is_a_mismatch():
    assert categories(pages_with("8 References and Further Reading")) == ["MISMATCH"]


def test_heading_without_entries_is_reported_as_no_entries():
    raw = [["1. Introduction", "References"] + [BODY] * 20]
    assert categories(raw) == ["NO-ENTRIES"]


def test_missing_section_is_reported_as_not_found():
    assert categories([[BODY] * 5]) == ["NOT-FOUND"]
