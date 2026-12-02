"""Basit RAG asistanı.

Kullanım:
  python app.py "İade süresi kaç gün?"      # tek soru
  python app.py                              # etkileşimli mod
  python app.py --sadece-arama "kargo"       # API anahtarı olmadan sadece arama sonuçları
"""
import argparse
from pathlib import Path

import anthropic

from rag.ingest import load_chunks
from rag.retriever import BM25

DOCS = Path(__file__).parent / "docs"


def show_hits(hits):
    for i, (c, score) in enumerate(hits, 1):
        preview = c.text.replace("\n", " ")[:110]
        print(f"  [{i}] {c.source} › {c.section}  (skor {score:.2f})\n      {preview}…")


def ask(index: BM25, question: str, k: int, search_only: bool):
    hits = index.search(question, k=k)
    if not hits:
        print("İlgili doküman bulunamadı.")
        return
    print("\n📚 Bulunan kaynaklar:")
    show_hits(hits)
    if search_only:
        return
    from rag.generator import answer
    print("\n💬 Cevap:")
    try:
        answer(question, [c for c, _ in hits])
    except anthropic.AuthenticationError:
        print("Kimlik doğrulanamadı: ANTHROPIC_API_KEY ayarlayın ya da --sadece-arama kullanın.")
    except TypeError as e:  # SDK hiç kimlik bilgisi bulamadığında TypeError fırlatır
        if "authentication" not in str(e):
            raise
        print("API kimlik bilgisi bulunamadı: ANTHROPIC_API_KEY ayarlayın (veya `ant auth login`) ya da --sadece-arama kullanın.")
    except anthropic.RateLimitError:
        print("Hız limitine takıldı, biraz sonra tekrar deneyin.")
    except anthropic.APIStatusError as e:
        print(f"API hatası ({e.status_code}): {e.message}")
    except anthropic.APIConnectionError:
        print("API'ye bağlanılamadı; internet bağlantısını kontrol edin.")


def main():
    p = argparse.ArgumentParser(description="Basit RAG asistanı")
    p.add_argument("soru", nargs="?", help="Sorunuz (boş bırakılırsa etkileşimli mod)")
    p.add_argument("-k", type=int, default=4, help="Getirilecek parça sayısı")
    p.add_argument("--sadece-arama", action="store_true", help="Claude'u çağırmadan sadece arama yap")
    args = p.parse_args()

    chunks = load_chunks(DOCS)
    index = BM25(chunks)
    print(f"{len(chunks)} parça indekslendi ({DOCS.name}/).")

    if args.soru:
        ask(index, args.soru, args.k, args.sadece_arama)
        return
    print("Soru sorun (çıkmak için boş satır):")
    while q := input("\n> ").strip():
        ask(index, q, args.k, args.sadece_arama)


if __name__ == "__main__":
    main()
