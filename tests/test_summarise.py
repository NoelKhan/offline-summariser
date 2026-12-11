import pytest
from fakes import CountingEngine

from offline_summariser.extractive import Extractive
from offline_summariser.model import Document, Section
from offline_summariser.summarise import EmptyInput, reduce_all, summarise


def long_doc(n=12, size=900):
    secs = [
        Section(("Part %d has a sentence. " % i) * (size // 23), title="Page %d" % (i + 1), page=i + 1)
        for i in range(n)
    ]
    return Document(source="/somewhere/private/long.pdf", kind="pdf", title="Long", sections=secs)


def test_short_input_is_one_map_and_no_reduce():
    e = CountingEngine()
    r = summarise(Document("a.txt", "text", "A", [Section("Just one short text.", title="Intro")]), e)
    assert len(e.maps) == 1 and e.reduces == [] and r["partials"] == []
    assert r["outline"][0]["title"] == "Intro" and e.heads == []  # a real heading needs no headline


def test_long_input_maps_every_chunk_then_reduces():
    e = CountingEngine()
    r = summarise(long_doc(), e, chunk_chars=2000)
    assert len(e.maps) == len(r["chunks"]) >= 6
    assert e.maps[0][1]["parts"] == len(r["chunks"]) and e.maps[-1][1]["part"] == len(r["chunks"])
    assert e.reduces and sum(e.reduces) >= len(e.maps)
    assert len(r["key_points"]) == len(e.maps)  # the counting engine keeps every point through the reduce
    assert r["source"] == "long.pdf"  # no local paths in the result


def test_reduce_runs_in_rounds_when_notes_overflow():
    e = CountingEngine()
    parts = [{"headline": "h", "summary": "s" * 300, "key_points": ["k"], "action_items": []} for _ in range(8)]
    reduce_all(parts, e, {}, limit=1000, say=lambda m: None)
    assert len(e.reduces) > 1 and e.reduces[0] < 8


def test_generic_titles_get_headlines_in_batches():
    e = CountingEngine()
    r = summarise(long_doc(n=10, size=200), e)
    assert sum(e.heads) == 10 and max(e.heads) <= 8
    assert r["outline"][0]["headline"] == "heading 0" and r["outline"][0]["page"] == 1


def test_media_title_comes_from_the_headline():
    doc = Document(
        "/x/team-sync.m4a", "audio", "team-sync", [Section("We will ship the release on Friday.", start=0, end=4)]
    )
    r = summarise(doc, CountingEngine())
    assert r["title"] == "h1"


def test_empty_input_is_an_error():
    with pytest.raises(EmptyInput):
        summarise(Document("a.txt", "text", "A", [Section("   ")]), Extractive())
