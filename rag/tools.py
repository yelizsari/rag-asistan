"""Asistanın çağırabildiği fonksiyonlar (tool use).

Sipariş verisi `data/siparisler.json` içindeki kurgusal kayıtlardır. Demo her zaman aynı
sonucu versin diye "bugün" sabit bir tarihtir (DEMO_BUGUN); gerçek sistemde date.today() olur.
"""
import json
from datetime import date
from pathlib import Path

from .retriever import BM25

DEMO_BUGUN = date(2026, 12, 2)
IADE_SURESI_GUN = 30  # docs/iade_ve_degisim.md ile aynı kural
IADE_EDILEMEZ = {"gıda", "kozmetik", "iç giyim"}
UCRETSIZ_KARGO_ESIGI = 500.0
KARGO_UCRETI = 49.90

_SIPARISLER = json.loads((Path(__file__).resolve().parent.parent / "data" / "siparisler.json").read_text(encoding="utf-8"))


def siparis_durumu(siparis_no: str) -> dict:
    s = _SIPARISLER.get(siparis_no.strip().upper())
    if s is None:
        return {"hata": f"{siparis_no} numaralı sipariş bulunamadı."}
    alanlar = ("durum", "kanal", "siparis_tarihi", "teslim_tarihi", "tutar", "kargo_takip", "tahmini_teslim")
    return {"siparis_no": siparis_no.upper(), **{k: s[k] for k in alanlar if s.get(k) is not None},
            "urunler": [u["ad"] for u in s["urunler"]]}


def iade_hakki(siparis_no: str, bugun: date = DEMO_BUGUN) -> dict:
    """Siparişteki her ürün için iade edilebilir mi, kaç gün kaldı hesaplar."""
    s = _SIPARISLER.get(siparis_no.strip().upper())
    if s is None:
        return {"hata": f"{siparis_no} numaralı sipariş bulunamadı."}
    if not s["teslim_tarihi"]:
        return {"siparis_no": siparis_no.upper(), "iade_edilebilir": False,
                "neden": f"Sipariş henüz teslim edilmedi (durum: {s['durum']}). İade süresi teslimden sonra başlar."}
    gecen = (bugun - date.fromisoformat(s["teslim_tarihi"])).days
    kalan = IADE_SURESI_GUN - gecen
    urunler = []
    for u in s["urunler"]:
        if u["kategori"] in IADE_EDILEMEZ:
            urunler.append({"urun": u["ad"], "iade_edilebilir": False, "neden": f"{u['kategori']} ürünleri hijyen nedeniyle iade alınmaz."})
        elif kalan < 0:
            urunler.append({"urun": u["ad"], "iade_edilebilir": False, "neden": f"30 günlük süre {-kalan} gün önce doldu."})
        else:
            urunler.append({"urun": u["ad"], "iade_edilebilir": True, "kalan_gun": kalan})
    return {"siparis_no": siparis_no.upper(), "teslimden_beri_gun": gecen, "urunler": urunler}


def kargo_ucreti(sepet_tutari: float, plus_uye: bool) -> dict:
    if plus_uye or sepet_tutari >= UCRETSIZ_KARGO_ESIGI:
        return {"kargo_ucreti": 0.0, "aciklama": "Lumora Plus üyesi" if plus_uye else f"{UCRETSIZ_KARGO_ESIGI:.0f} TL ve üzeri sipariş"}
    eksik = round(UCRETSIZ_KARGO_ESIGI - sepet_tutari, 2)
    return {"kargo_ucreti": KARGO_UCRETI, "ucretsiz_kargo_icin_eksik_tutar": eksik}


def _obj(props: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


TOOLS = [
    {
        "name": "dokuman_ara",
        "description": "Lumora Market politika dokümanlarında (iade, kargo, sadakat programı, mağaza ve ödeme) arama yapar ve en ilgili bölümleri numaralı kaynaklar olarak döndürür. Genel kural ve politika soruları için kullan.",
        "input_schema": _obj({"sorgu": {"type": "string", "description": "Aranacak ifade, ör. 'iade süresi'"}}, ["sorgu"]),
        "strict": True,
    },
    {
        "name": "siparis_durumu",
        "description": "Bir siparişin güncel durumunu, tarihlerini, tutarını, ürünlerini ve varsa kargo takip numarasını getirir. Sipariş numarası 'LM-1001' biçimindedir.",
        "input_schema": _obj({"siparis_no": {"type": "string"}}, ["siparis_no"]),
        "strict": True,
    },
    {
        "name": "iade_hakki",
        "description": "Belirli bir siparişteki her ürünün iade edilip edilemeyeceğini ve iade için kaç gün kaldığını hesaplar (30 gün kuralı ve iade edilemeyen kategoriler).",
        "input_schema": _obj({"siparis_no": {"type": "string"}}, ["siparis_no"]),
        "strict": True,
    },
    {
        "name": "kargo_ucreti",
        "description": "Sepet tutarına ve Lumora Plus üyeliğine göre kargo ücretini ve ücretsiz kargo için eksik tutarı hesaplar.",
        "input_schema": _obj({"sepet_tutari": {"type": "number", "description": "TL cinsinden"}, "plus_uye": {"type": "boolean"}},
                             ["sepet_tutari", "plus_uye"]),
        "strict": True,
    },
]


def run_tool(name: str, args: dict, index: BM25) -> str:
    """Tool'u çalıştırır, sonucu Claude'a gidecek metin olarak döndürür."""
    if name == "dokuman_ara":
        hits = index.search(args["sorgu"], k=3)
        if not hits:
            return "İlgili doküman bulunamadı."
        return "\n".join(f'<kaynak dosya="{c.source}" bolum="{c.section}">\n{c.text}\n</kaynak>' for c, _ in hits)
    funcs = {"siparis_durumu": siparis_durumu, "iade_hakki": iade_hakki, "kargo_ucreti": kargo_ucreti}
    if name not in funcs:
        raise ValueError(f"Bilinmeyen tool: {name}")
    return json.dumps(funcs[name](**args), ensure_ascii=False)
