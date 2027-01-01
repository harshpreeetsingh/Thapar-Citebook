from citebook.embeddings import HashEmbedder


def test_hash_embedder_is_deterministic_and_normalized():
    emb = HashEmbedder(dim=32)
    a = emb.encode(["hostel in time 8:30"])
    b = emb.encode(["hostel in time 8:30"])
    assert a.shape == (1, 32)
    assert (a == b).all()
    assert abs(float((a[0] ** 2).sum()) - 1.0) < 1e-5
