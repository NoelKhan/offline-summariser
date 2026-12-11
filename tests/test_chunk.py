from offline_summariser.chunk import batches, chunk, sentences
from offline_summariser.model import Document, Section, fmt_ts


def doc(*sections):
    return Document(source="x.txt", kind="text", title="X", sections=list(sections))


def test_fmt_ts():
    assert [fmt_ts(x) for x in (None, 0, 12.4, 65, 3725)] == ["", "0:00", "0:12", "1:05", "1:02:05"]


def test_sentences_split_on_end_punctuation():
    assert sentences("One. Two? Three!  Four") == ["One.", "Two?", "Three!", "Four"]
    assert sentences("Version 2.4 shipped. Done.") == ["Version 2.4 shipped.", "Done."]


def test_small_document_is_one_chunk_with_titles_inline():
    c = chunk(doc(Section("Alpha.", title="A"), Section("Beta.", title="B")))
    assert len(c) == 1 and c[0].text == "A\nAlpha.\n\nB\nBeta." and c[0].sections == [0, 1]


def test_chunks_respect_the_limit_and_keep_order():
    secs = [Section(("Sentence %d here. " % i) * 20) for i in range(10)]
    chunks = chunk(doc(*secs), limit=1000)
    assert all(len(c.text) <= 1000 for c in chunks)
    assert [i for c in chunks for i in c.sections] == sorted({i for c in chunks for i in c.sections})
    assert len(chunks) > 3


def test_an_oversized_section_is_split_at_sentences():
    big = Section("This is a sentence. " * 200, start=10.0, end=70.0)
    chunks = chunk(doc(big), limit=500)
    assert len(chunks) > 5 and all(len(c.text) <= 500 for c in chunks)
    assert all(c.text.rstrip().endswith(".") for c in chunks)
    assert chunks[0].text.startswith("[0:10]") and chunks[0].label == "0:10-1:10"


def test_empty_sections_are_skipped():
    assert [c.sections for c in chunk(doc(Section(""), Section("Text.")))] == [[1]]


def test_batches_cap_size_and_count():
    assert batches(["a" * 10] * 5, limit=25) == [[0, 1], [2, 3], [4]]
    assert batches(["a"] * 10, limit=1000, most=4) == [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9]]
