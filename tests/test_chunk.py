from citebook.ingest.chunk import chunk_pages
from citebook.ingest.loaders import Page


def test_chunk_pages_keeps_page_and_overlap():
    pages = [
        Page(1, "1.3 EXAMINATIONS\n" + " ".join(f"alpha{i}" for i in range(50))),
        Page(2, " ".join(f"beta{i}" for i in range(50))),
    ]
    chunks = chunk_pages(pages, chunk_size=30, overlap=10)
    assert chunks
    assert chunks[0].page_start == 1
    assert chunks[-1].page_end == 2
    assert chunks[0].chunk_index == 0
    # Overlap means consecutive chunks share words.
    first_words = set(chunks[0].text.split())
    second_words = set(chunks[1].text.split())
    assert first_words & second_words


def test_empty_pages_yield_no_chunks():
    assert chunk_pages([Page(1, "   ")], chunk_size=20, overlap=5) == []
