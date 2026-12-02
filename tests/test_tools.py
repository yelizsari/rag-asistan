import json
from datetime import date

import pytest

from rag.ingest import load_chunks
from rag.retriever import BM25
from rag.tools import TOOLS, iade_hakki, kargo_ucreti, run_tool, siparis_durumu
from conftest import ROOT


@pytest.fixture(scope="module")
def index():
    return BM25(load_chunks(ROOT / "docs"))


def test_siparis_durumu_known_and_unknown():
    s = siparis_durumu("lm-1002")  # küçük harf de kabul edilir
    assert s["durum"] == "kargoda" and s["kargo_takip"] == "KRG-55120"
    assert "teslim_tarihi" not in s  # boş alanlar gönderilmez
    assert "hata" in siparis_durumu("LM-9999")


def test_iade_mixed_categories():
    # LM-1001: 22.11 teslim, demo günü 02.12 -> 10 gün geçti, 20 gün kaldı; krem kozmetik
    r = {u["urun"]: u for u in iade_hakki("LM-1001")["urunler"]}
    assert r["Keten gömlek"] == {"urun": "Keten gömlek", "iade_edilebilir": True, "kalan_gun": 20}
    assert r["Yüz kremi"]["iade_edilebilir"] is False


def test_iade_expired_and_not_delivered():
    r = iade_hakki("LM-1003")["urunler"][0]  # 17.10 teslim -> 46 gün
    assert r["iade_edilebilir"] is False and "16 gün önce doldu" in r["neden"]
    assert iade_hakki("LM-1002")["iade_edilebilir"] is False  # henüz teslim edilmedi


def test_iade_boundary_day_30():
    r = iade_hakki("LM-1003", bugun=date(2026, 11, 16))["urunler"][0]  # tam 30. gün
    assert r == {"urun": "Kablosuz kulaklık", "iade_edilebilir": True, "kalan_gun": 0}


@pytest.mark.parametrize("tutar,plus,ucret", [(499.99, False, 49.90), (500, False, 0.0), (100, True, 0.0)])
def test_kargo_ucreti(tutar, plus, ucret):
    assert kargo_ucreti(tutar, plus)["kargo_ucreti"] == ucret


def test_run_tool_dispatch(index):
    assert "<kaynak" in run_tool("dokuman_ara", {"sorgu": "taksit"}, index)
    assert json.loads(run_tool("kargo_ucreti", {"sepet_tutari": 450, "plus_uye": False}, index))["ucretsiz_kargo_icin_eksik_tutar"] == 50
    with pytest.raises(ValueError):
        run_tool("yok_boyle_arac", {}, index)


def test_tool_schemas_are_strict():
    for t in TOOLS:
        assert t["strict"] is True
        assert t["input_schema"]["additionalProperties"] is False
        assert set(t["input_schema"]["required"]) == set(t["input_schema"]["properties"])
