"""Ajan döngüsü sahte istemciyle test edilir: Claude'un cevapları sırayla önceden yazılır."""
import json
from types import SimpleNamespace as NS

from rag.agent import MAX_ADIM, run_agent
from rag.ingest import load_chunks
from rag.retriever import BM25
from conftest import ROOT

INDEX = BM25(load_chunks(ROOT / "docs"))


def tool_use(id_, name, **inp):
    return NS(type="tool_use", id=id_, name=name, input=inp)


def text(t):
    return NS(type="text", text=t)


class ScriptedClient:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []
        self.beta = NS(messages=NS(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(json.loads(json.dumps(kwargs["messages"], default=lambda o: o.__dict__)))
        return self.responses.pop(0)


def test_tool_call_then_answer():
    client = ScriptedClient([
        NS(stop_reason="tool_use", content=[tool_use("t1", "iade_hakki", siparis_no="LM-1001")]),
        NS(stop_reason="end_turn", content=[text("Gömleği 20 gün içinde iade edebilirsiniz.")]),
    ])
    seen = []
    out = run_agent("LM-1001 iade?", INDEX, client=client, on_tool=lambda n, a: seen.append(n))
    assert out == "Gömleği 20 gün içinde iade edebilirsiniz."
    assert seen == ["iade_hakki"]
    # 2. çağrıda: assistant tool_use + user tool_result, sonuç gerçekten hesaplanmış
    second = client.calls[1]
    result = second[2]["content"][0]
    assert result["tool_use_id"] == "t1"
    assert json.loads(result["content"])["teslimden_beri_gun"] == 10


def test_parallel_tool_results_in_single_message():
    client = ScriptedClient([
        NS(stop_reason="tool_use", content=[tool_use("a", "siparis_durumu", siparis_no="LM-1002"),
                                            tool_use("b", "dokuman_ara", sorgu="kargo süresi")]),
        NS(stop_reason="end_turn", content=[text("ok")]),
    ])
    run_agent("?", INDEX, client=client)
    results = client.calls[1][2]["content"]
    assert [r["tool_use_id"] for r in results] == ["a", "b"]


def test_tool_error_is_reported_not_raised():
    client = ScriptedClient([
        NS(stop_reason="tool_use", content=[tool_use("x", "olmayan_arac")]),
        NS(stop_reason="end_turn", content=[text("Üzgünüm.")]),
    ])
    assert run_agent("?", INDEX, client=client) == "Üzgünüm."
    assert client.calls[1][2]["content"][0]["is_error"] is True


def test_refusal_and_step_limit():
    assert "reddetti" in run_agent("?", INDEX, client=ScriptedClient([NS(stop_reason="refusal", content=[])]))
    loop = [NS(stop_reason="tool_use", content=[tool_use(f"t{i}", "kargo_ucreti", sepet_tutari=1, plus_uye=False)])
            for i in range(MAX_ADIM)]
    assert "Adım sınırına" in run_agent("?", INDEX, client=ScriptedClient(loop))
