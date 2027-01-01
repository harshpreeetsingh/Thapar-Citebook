from citebook.eval.metrics import citation_accuracy, passage_hit, refusal_correct, retrieval_hit


def test_passage_hit_and_retrieval_rank():
    chunks = [
        {"document_id": "other", "page_start": 1, "page_end": 1, "text": "unrelated text about medals"},
        {
            "document_id": "hostel-timings",
            "page_start": 1,
            "page_end": 1,
            "text": "Hostel In-Time: 8:30 PM Campus Main Gate In-Time: 8:00 PM",
        },
    ]
    gold = [{"doc_id": "hostel-timings", "passage": "Hostel In-Time: 8:30 PM"}]
    hit, rank = retrieval_hit(chunks, gold)
    assert hit
    assert rank == 2
    assert passage_hit(chunks[1]["text"], gold[0]["passage"])
    miss, _ = retrieval_hit(
        [{"document_id": "hostel-timings", "page_start": 1, "page_end": 1, "text": "unrelated hostel text"}],
        gold,
    )
    assert not miss
    wrong_doc, _ = retrieval_hit(
        [
            {
                "document_id": "admissions-faq",
                "page_start": 1,
                "page_end": 1,
                "text": "Hostel In-Time: 8:30 PM",
            }
        ],
        gold,
    )
    assert not wrong_doc


def test_refusal_and_citation_accuracy():
    assert refusal_correct(True, False)
    assert refusal_correct(False, True)
    assert not refusal_correct(False, False)
    gold = [{"doc_id": "hostel-timings", "passage": "8:30"}]
    cites = [{"document_id": "hostel-timings", "title": "Hostel Timings"}]
    assert citation_accuracy(cites, gold, refused=False, answerable=True) == 0.0
    assert (
        citation_accuracy(
            cites,
            gold,
            refused=False,
            answerable=True,
            answer="8:30 PM [Hostel Timings | Introduction | page 1]",
        )
        == 1.0
    )
    assert citation_accuracy([], gold, refused=True, answerable=False) == 1.0
    wrong = [{"document_id": "admissions-faq", "title": "FAQ"}]
    assert (
        citation_accuracy(
            wrong + cites,
            gold,
            refused=False,
            answerable=True,
            answer="8:30 PM [FAQ | Introduction | page 1]",
        )
        == 0.0
    )
    assert (
        citation_accuracy(
            wrong + cites,
            gold,
            refused=False,
            answerable=True,
            answer="8:30 PM [Hostel Timings | Introduction | page 1]",
        )
        == 1.0
    )
