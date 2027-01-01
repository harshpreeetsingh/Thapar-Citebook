from citebook.retrieval.rrf import reciprocal_rank_fusion


def test_rrf_prefers_items_ranked_high_in_both_lists():
    fused = reciprocal_rank_fusion(
        [
            ["a", "b", "c"],
            ["b", "a", "d"],
        ],
        k=60,
    )
    ids = [item_id for item_id, _ in fused]
    assert ids[0] in {"a", "b"}
    assert set(ids) == {"a", "b", "c", "d"}
    scores = dict(fused)
    assert scores["a"] > scores["c"]
    assert scores["b"] > scores["d"]
