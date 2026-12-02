"""Claude çağrısı sahte (fake) istemci ile test edilir; API anahtarı gerekmez."""
from types import SimpleNamespace

from rag.generator import answer, build_context
from rag.ingest import Chunk

HITS = [Chunk(0, "kargo.md", "Kargo Ücreti", "500 TL üzeri kargo ücretsiz.")]


class FakeStream:
    def __init__(self, parts, stop_reason):
        self.text_stream = iter(parts)
        self._final = SimpleNamespace(
            stop_reason=stop_reason,
            content=[SimpleNamespace(type="text", text="".join(parts))],
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self._final


class FakeClient:
    def __init__(self, parts, stop_reason="end_turn"):
        self.calls = []
        messages = SimpleNamespace(stream=self._stream)
        self.beta = SimpleNamespace(messages=messages)
        self._parts, self._stop = parts, stop_reason

    def _stream(self, **kwargs):
        self.calls.append(kwargs)
        return FakeStream(self._parts, self._stop)


def test_context_numbers_sources():
    ctx = build_context(HITS + HITS)
    assert '<kaynak no="1" dosya="kargo.md" bolum="Kargo Ücreti">' in ctx
    assert '<kaynak no="2"' in ctx


def test_answer_streams_and_returns_text(capsys):
    client = FakeClient(["500 TL üzeri ", "ücretsiz [1]."])
    result = answer("Kargo ücreti?", HITS, client=client)
    assert result == "500 TL üzeri ücretsiz [1]."
    assert "ücretsiz [1]." in capsys.readouterr().out
    sent = client.calls[0]["messages"][0]["content"]
    assert "<kaynaklar>" in sent and "Soru: Kargo ücreti?" in sent


def test_refusal_is_reported():
    client = FakeClient([""], stop_reason="refusal")
    assert "reddetti" in answer("?", HITS, client=client)
