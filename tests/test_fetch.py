import urllib.error

import pytest

from graphask.ingest import fetch
from graphask.ingest.fetch import base_id, is_relevant


def test_base_id_strips_version():
    assert base_id("1609.02907v4") == "1609.02907"
    assert base_id("2410.05499") == "2410.05499"


def test_gnn_terms_are_relevant():
    assert is_relevant("Graph Attention Networks", "We present graph attention networks.")
    assert is_relevant("A study of GNNs", "Expressive power.")


def test_message_parsing_needs_graph_context():
    assert is_relevant("Neural Message Parsing", "Message passing on molecular graphs.")
    assert not is_relevant("Fast MPI collectives", "Message parsing libraries for clusters.")


def test_unrelated_paper_is_not_relevant():
    assert not is_relevant("Image classification", "A new convolutional network for images.")


def test_pinned_ids_skips_comments_blanks_and_duplicates(tmp_path, monkeypatch):
    pin_file = tmp_path / "pinned.txt"
    pin_file.write_text("# seeds\n1609.02907v4\n\n2410.05499  # unitary\n1609.02907\n")
    monkeypatch.setattr(fetch, "PINNED_PATH", pin_file)
    assert fetch.pinned_ids() == ["1609.02907", "2410.05499"]


def test_excluded_ids_are_read_without_version(tmp_path, monkeypatch):
    path = tmp_path / "excluded.txt"
    path.write_text("2111.11406v3 # withdrawn\n")
    monkeypatch.setattr(fetch, "EXCLUDED_PATH", path)
    assert fetch.excluded_ids() == ["2111.11406"]


def test_excluded_ids_missing_file_is_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "EXCLUDED_PATH", tmp_path / "nope.txt")
    assert fetch.excluded_ids() == []


def _http_error(code):
    return urllib.error.HTTPError("http://x", code, "error", {}, None)


def test_missing_pdf_is_not_retried(tmp_path, monkeypatch):
    calls = []

    def fake_urlopen(req, timeout):
        calls.append(1)
        raise _http_error(404)

    monkeypatch.setattr(fetch.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(fetch.PermanentDownloadError):
        fetch.fetch_file("http://x/pdf", tmp_path / "a.pdf")
    assert len(calls) == 1


def test_server_errors_are_retried(tmp_path, monkeypatch):
    calls = []

    def fake_urlopen(req, timeout):
        calls.append(1)
        raise _http_error(503)

    monkeypatch.setattr(fetch.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: None)
    with pytest.raises(urllib.error.HTTPError):
        fetch.fetch_file("http://x/pdf", tmp_path / "a.pdf", attempts=3)
    assert len(calls) == 3
