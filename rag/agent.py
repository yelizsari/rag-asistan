"""Tool use ile çalışan asistan: Claude hangi aracı ne zaman çağıracağına kendisi karar verir.

Döngü (agentic loop):
  soru → Claude → tool_use? → aracı çalıştır → sonucu geri ver → ... → son cevap
"""
from collections.abc import Callable

import anthropic

from .generator import MODEL
from .retriever import BM25
from .tools import TOOLS, run_tool

SYSTEM = """Sen Lumora Market'in müşteri asistanısın. Türkçe, kısa ve net cevap ver.
- Politika ve kural soruları için dokuman_ara aracını kullan; cevabında dayandığın dokümanı (dosya › bölüm) belirt.
- Belirli bir siparişle ilgili sorularda siparis_durumu ve iade_hakki araçlarını kullan; sipariş numarası yoksa sor.
- Kargo ücreti hesabı için kargo_ucreti aracını kullan.
- Araçlardan veya dokümanlardan gelmeyen bilgiyi uydurma; bilmiyorsan söyle."""

MAX_ADIM = 8


def run_agent(question: str, index: BM25, client: anthropic.Anthropic | None = None,
              on_tool: Callable[[str, dict], None] | None = None) -> str:
    client = client or anthropic.Anthropic()
    messages = [{"role": "user", "content": question}]
    for _ in range(MAX_ADIM):
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM,
            tools=TOOLS,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=messages,
        )
        if response.stop_reason == "refusal":
            return "(Model bu isteği yanıtlamayı reddetti.)"
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        # Asistan cevabı (thinking blokları dahil) olduğu gibi geçmişe eklenir
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            if on_tool:
                on_tool(block.name, block.input)
            try:
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": run_tool(block.name, block.input, index)})
            except Exception as e:  # hatayı modele bildir, döngü devam etsin
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": f"Hata: {e}", "is_error": True})
        messages.append({"role": "user", "content": results})  # tüm sonuçlar tek mesajda
    return "(Adım sınırına ulaşıldı, cevap tamamlanamadı.)"
