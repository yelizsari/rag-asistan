from rag.ingest import _split_long, load_chunks
from conftest import ROOT


def test_short_text_is_single_piece():
    assert _split_long("bir iki üç", max_words=10, overlap=2) == ["bir iki üç"]


def test_long_text_splits_with_overlap():
    words = [f"k{i}" for i in range(25)]
    parts = _split_long(" ".join(words), max_words=10, overlap=3)
    assert len(parts) == 4  # başlangıçlar: 0, 7, 14, 21
    # her parçanın son 3 kelimesi bir sonrakinin ilk 3 kelimesi olmalı
    for a, b in zip(parts, parts[1:]):
        assert a.split()[-3:] == b.split()[:3]
    # hiçbir kelime kaybolmamalı
    assert set(" ".join(parts).split()) == set(words)


def test_chunks_follow_headings(tmp_path):
    (tmp_path / "a.md").write_text("# Başlık A\nmetin a\n## Alt B\nmetin b\n", encoding="utf-8")
    (tmp_path / "notlar.txt").write_text("başlıksız metin", encoding="utf-8")
    (tmp_path / "yoksay.csv").write_text("x,y", encoding="utf-8")
    chunks = load_chunks(tmp_path)
    assert [(c.source, c.section, c.text) for c in chunks] == [
        ("a.md", "Başlık A", "metin a"),
        ("a.md", "Alt B", "metin b"),
        ("notlar.txt", "notlar", "başlıksız metin"),
    ]
    assert [c.id for c in chunks] == [0, 1, 2]


def test_sample_docs_load():
    chunks = load_chunks(ROOT / "docs")
    assert len(chunks) > 10
    assert all(c.text.strip() for c in chunks)
