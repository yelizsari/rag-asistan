"""Bulunan parçaları bağlam olarak verip Claude'dan kaynaklı cevap alır."""
import anthropic

from .ingest import Chunk

MODEL = "claude-opus-5-5"

SYSTEM = """Sen bir şirket içi bilgi asistanısın. Soruları YALNIZCA verilen <kaynaklar> içindeki bilgilere dayanarak Türkçe cevapla.
- Kullandığın her bilginin sonunda kaynak numarasını köşeli parantezle belirt, ör. [2].
- Kaynaklarda cevap yoksa bunu açıkça söyle ve tahmin yürütme.
- Kısa ve net yaz."""


def build_context(hits: list[Chunk]) -> str:
    parts = [
        f'<kaynak no="{i}" dosya="{c.source}" bolum="{c.section}">\n{c.text}\n</kaynak>'
        for i, c in enumerate(hits, 1)
    ]
    return "<kaynaklar>\n" + "\n".join(parts) + "\n</kaynaklar>"


def answer(question: str, hits: list[Chunk], client: anthropic.Anthropic | None = None) -> str:
    """Cevabı terminale akıtır (streaming) ve tam metni döndürür."""
    client = client or anthropic.Anthropic()
    user = f"{build_context(hits)}\n\nSoru: {question}"
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM,
        output_config={"effort": "low"},  # kısa soru-cevap için yeterli; gerekirse "medium"/"high"
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # güvenlik sınıflandırıcısı reddederse uygun modele otomatik geçiş
        messages=[{"role": "user", "content": user}],
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)
        final = stream.get_final_message()
    print()
    if final.stop_reason == "refusal":
        return "(Model bu isteği yanıtlamayı reddetti.)"
    return "".join(b.text for b in final.content if b.type == "text")
