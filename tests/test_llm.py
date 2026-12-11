from fakes import FakeOllama

from offline_summariser import llm
from offline_summariser.ollama import Client

CTX = {"kind": "web page", "title": "T", "part": 1, "parts": 1}
GOOD = {"headline": "A head", "summary": "It says things.", "key_points": ["one", "one", "two"], "action_items": "none"}


def engine(replies, cache=False):
    fake = FakeOllama(replies)
    return llm.Ollama("mistral:7b-instruct", Client(transport=fake), cache=cache), fake


def test_parse_json_tolerates_fences_and_chatter():
    assert llm.parse_json('Sure! ```json\n{"a": 1}\n``` hope that helps') == {"a": 1}
    assert llm.parse_json("no json here") is None
    assert llm.parse_json("[1, 2]") is None


def test_clean_partial_coerces_shapes():
    got = llm.clean_partial({"summary": ["A.", "B."], "key_points": [{"point": " - x "}, "y"], "action_items": "Do z"})
    assert got == {"headline": "", "summary": "A. B.", "key_points": ["x", "y"], "action_items": ["Do z"]}
    assert llm.clean_partial({"summary": ""}) is None
    assert llm.clean_partial(None) is None


def test_map_sends_json_mode_and_the_text():
    e, fake = engine([GOOD])
    out = e.map("THE TEXT", CTX)
    assert out == {"headline": "A head", "summary": "It says things.", "key_points": ["one", "two"], "action_items": []}
    body = fake.calls[-1][2]
    assert body["format"] == "json" and body["model"] == "mistral:7b-instruct" and "THE TEXT" in body["prompt"]
    assert body["options"]["temperature"] == 0.2


def test_unusable_reply_falls_back_to_extractive_and_is_counted():
    e, _ = engine(["I cannot do that."])
    out = e.map("The committee will meet on Friday to plan the beds. Then everyone goes home happy.", CTX)
    assert out["summary"] and e.fallbacks == 1


def test_replies_are_cached_on_disk(tmp_path, monkeypatch):
    monkeypatch.setenv("OSUM_DATA_DIR", str(tmp_path))
    e, fake = engine([GOOD], cache=True)
    first = e.map("same text", CTX)
    assert e.map("same text", CTX) == first
    assert len(fake.prompts) == 1


def test_headlines_need_one_per_passage():
    e, fake = engine([{"headings": ["One", "Two"]}, {"headings": ["A", "B"]}, {"headings": ["only one"]}])
    assert e.headlines(["first passage text", "second passage text"], CTX) == ["One", "Two"]
    assert "exactly 2 heading(s)" in fake.prompts[0]
    assert e.headlines(["one passage split in two by the model"], CTX) == ["A"] and e.fallbacks == 0
    fallback = e.headlines(["Some passage about compost bays.", "Another passage about tools."], CTX)
    assert len(fallback) == 2 and e.fallbacks == 1


def test_reduce_prompt_lists_every_partial():
    e, fake = engine([GOOD])
    parts = [
        {"headline": "h%d" % i, "summary": "s%d" % i, "key_points": ["k%d" % i], "action_items": ["a%d" % i]}
        for i in range(3)
    ]
    e.reduce(parts, CTX)
    for i in range(3):
        assert "Part %d: h%d" % (i + 1, i) in fake.prompts[0] and "- ACTION: a%d" % i in fake.prompts[0]
