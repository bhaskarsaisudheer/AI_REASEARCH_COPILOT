from app.rag.chunking import chunk_text


def test_blank_text_returns_no_chunks():
    assert chunk_text("  \n") == []


def test_short_text_stays_whole():
    assert chunk_text("A short research note.") == ["A short research note."]


def test_long_text_reaches_the_end():
    text = ("Sentence number one. " * 400).strip()
    chunks = chunk_text(text, size=500, overlap=80)
    assert len(chunks) > 2
    assert chunks[0].startswith(text[:12])
    assert text[-20:] in chunks[-1]
    assert all(chunks)
