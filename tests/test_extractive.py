from offline_summariser import extractive

TEXT = (
    "The garden committee meets monthly to plan the beds. Compost bays are turned every second week by volunteers. "
    "The weather was nice. Volunteers must sign the tool log before taking tools. "
    "Priya will send the roster by Friday. Compost from bay three is free for every bed holder in the garden."
)


def test_action_items_are_found_by_rule_and_deduplicated():
    acts = extractive.action_items(TEXT + " Priya will send the roster by Friday.")
    assert acts == ["Volunteers must sign the tool log before taking tools.", "Priya will send the roster by Friday."]


def test_top_sentences_keep_original_order():
    best = extractive.top_sentences(TEXT, 2)
    assert len(best) == 2
    assert TEXT.index(best[0]) < TEXT.index(best[1])
    assert "The weather was nice." not in best  # short and off-topic


def test_summarise_has_every_field():
    out = extractive.summarise(TEXT)
    assert set(out) == {"headline", "summary", "key_points", "action_items"}
    assert out["summary"] and out["key_points"] and len(out["headline"].split()) <= 9


def test_reduce_merges_action_items_without_repeats():
    e = extractive.Extractive()
    a = e.map(TEXT, {})
    merged = e.reduce([a, a], {})
    assert merged["action_items"] == a["action_items"]
