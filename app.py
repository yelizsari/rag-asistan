"""Basit RAG asistanı.

Kullanım:
  python app.py "LM-1001 siparişimi iade edebilir miyim?"   # ajan modu (tool use, varsayılan)
  python app.py --basit "İade süresi kaç gün?"              # klasik RAG: arama + tek Claude çağrısı
  python app.py                                             # etkileşimli mod
  python app.py --sadece-arama "kargo"                      # API anahtarı olmadan sadece arama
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


def _api_call(fn):
    """Claude çağrısını yapar, bilinen hataları okunur mesaja çevirir."""
    try:
        return fn()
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


def ask_agent(index: BM25, question: str):
    from rag.agent import run_agent

    def on_tool(name, args):
        print(f"  🔧 {name}({', '.join(f'{k}={v!r}' for k, v in args.items())})")

    print("\n🤖 Ajan çalışıyor:")
    text = _api_call(lambda: run_agent(question, index, on_tool=on_tool))
    if text is not None:
        print(f"\n💬 Cevap:\n{text}")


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
    _api_call(lambda: answer(question, [c for c, _ in hits]))


def main():
    p = argparse.ArgumentParser(description="Basit RAG asistanı")
    p.add_argument("soru", nargs="?", help="Sorunuz (boş bırakılırsa etkileşimli mod)")
    p.add_argument("-k", type=int, default=4, help="Getirilecek parça sayısı")
    mod = p.add_mutually_exclusive_group()
    mod.add_argument("--sadece-arama", action="store_true", help="Claude'u çağırmadan sadece arama yap")
    mod.add_argument("--basit", action="store_true", help="Klasik RAG: arama + tek Claude çağrısı (tool use yok)")
    args = p.parse_args()

    chunks = load_chunks(DOCS)
    index = BM25(chunks)
    print(f"{len(chunks)} parça indekslendi ({DOCS.name}/).")

    def handle(q):
        if args.sadece_arama or args.basit:
            ask(index, q, args.k, args.sadece_arama)
        else:
            ask_agent(index, q)

    if args.soru:
        handle(args.soru)
        return
    print("Soru sorun (çıkmak için boş satır):")
    while q := input("\n> ").strip():
        handle(q)


if __name__ == "__main__":
    main()
