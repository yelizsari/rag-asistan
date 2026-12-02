from rag.ingest import Chunk, load_chunks
from rag.retriever import BM25, tokenize
from conftest import ROOT


def test_tokenize_handles_turkish_case_and_suffixes():
    # "İADE" büyük İ ile; "iadeler" ekli hâl -> aynı köke inmeli
    assert tokenize("İADE") == tokenize("iade")
    assert tokenize("iadeler")[0].startswith(tokenize("iade")[0][:4])
    assert "ve" not in tokenize("kargo ve iade")


def test_ranks_relevant_chunk_first():
    chunks = [
        Chunk(0, "a.md", "Kargo", "kargo ücreti 49 TL"),
        Chunk(1, "b.md", "İade", "iade süresi 30 gündür"),
        Chunk(2, "c.md", "Taksit", "taksit 6 aya kadar"),
    ]
    hits = BM25(chunks).search("iade süresi ne kadar", k=2)
    assert hits[0][0].section == "İade"


def test_no_match_returns_empty():
    chunks = [Chunk(0, "a.md", "Kargo", "kargo ücreti")]
    assert BM25(chunks).search("uzay gemisi") == []


def test_k_limits_results():
    index = BM25(load_chunks(ROOT / "docs"))
    assert len(index.search("kargo iade puan taksit", k=2)) == 2
