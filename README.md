# RAG Asistan

[![CI](https://github.com/yelizsari/rag-asistan/actions/workflows/ci.yml/badge.svg)](https://github.com/yelizsari/rag-asistan/actions/workflows/ci.yml)

> **English summary.** A customer-support assistant for a fictional retailer (*Lumora Market*), built on Claude. It combines **retrieval** (dependency-free BM25 over policy docs, with a 25-question eval: recall@3 92%) and **tool use**: Claude decides on its own when to search the docs, look up an order, compute return eligibility or shipping cost, running a manual agentic loop with strict tool schemas. 24 unit tests (the Claude client is faked, no API key needed) and a retrieval-quality gate run in CI on Python 3.11–3.13. Docs and code comments are in Turkish.

Kurgusal perakende şirketi **Lumora Market** için Claude tabanlı bir müşteri asistanı. İki modu var:

- **Ajan modu (varsayılan, tool use):** Claude soruya göre hangi aracı çağıracağına kendisi karar verir: dokümanlarda arama, sipariş durumu sorgulama, iade hakkı hesaplama, kargo ücreti hesaplama.
- **Klasik RAG (`--basit`):** soru → BM25 arama → en ilgili parçalar → tek Claude çağrısıyla kaynaklı cevap.

```mermaid
flowchart LR
    Q[Soru] --> C{Claude}
    C -- araç çağrısı --> T["Araçlar (rag/tools.py)<br/>dokuman_ara · siparis_durumu<br/>iade_hakki · kargo_ucreti"]
    T -- sonuç --> C
    C -- yeterli bilgi --> A[Cevap]
```

## Yapı

| Dosya | Görev |
|---|---|
| `rag/ingest.py` | `docs/` altındaki `.md`/`.txt` dosyalarını başlıklara göre, uzun bölümleri örtüşmeli olarak parçalar |
| `rag/retriever.py` | Bağımlılıksız BM25 arama; Türkçe için küçük harf, stopword ve 5 harflik kök kırpma |
| `rag/generator.py` | Parçaları `<kaynak>` etiketleriyle Claude'a verir, cevabı akıtarak yazdırır |
| `rag/tools.py` | Araçlar ve şemaları (`strict: true`); iade kuralı dokümandaki 30 gün ve kategori istisnalarıyla aynı |
| `rag/agent.py` | Ajan döngüsü: Claude araç ister → çalıştırılır → sonuç geri verilir; hata `is_error` ile modele bildirilir, adım sınırı 8 |
| `data/siparisler.json` | Kurgusal 5 sipariş (teslim edilmiş, kargoda, hazırlanıyor, süresi dolmuş, iade edilemeyen kategori) |
| `app.py` | Komut satırı arayüzü |
| `tests/` | 24 birim testi: parçalama, arama, araçlar (sınır günleri dahil), ajan döngüsü (paralel araç çağrısı, hata, ret, adım sınırı). Claude sahte istemciyle taklit edilir, API anahtarı gerekmez |
| `eval/` | 25 soruluk arama kalitesi ölçüm seti ve script |

## Kurulum

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...   # veya: ant auth login
```

## Kullanım

```bash
python app.py "LM-1001 siparişimdeki ürünleri iade edebilir miyim?"   # ajan modu
python app.py --basit "Online siparişi nasıl iade ederim?"            # klasik RAG
python app.py                                                         # etkileşimli mod
python app.py --sadece-arama "taksit"                                 # API anahtarı gerekmez
```

Ajan modunda çağrılan araçlar ekranda görünür (`🔧 iade_hakki(siparis_no='LM-1001')` gibi). Demo siparişleri: `LM-1001` … `LM-1005`. Demo her zaman aynı sonucu versin diye "bugün" 2 Aralık 2026 olarak sabitlenmiştir (`rag/tools.py` → `DEMO_BUGUN`).

### Örnek çıktı (`--sadece-arama`)

```text
$ python app.py --sadece-arama -k 3 "Online siparişi nasıl iade ederim, para ne zaman gelir?"
16 parça indekslendi (docs/).

📚 Bulunan kaynaklar:
  [1] iade_ve_degisim.md › Online Sipariş İadesi  (skor 4.65)
      Online siparişlerde iade talebi "Siparişlerim" sayfasından oluşturulur. İade kargosu Lumora Market tarafından …
  [2] sadakat_programi.md › Üyelik İptali  (skor 3.22)
      Üyelik istenildiği zaman "Hesabım" sayfasından iptal edilebilir. Aylık üyeliklerde iptal, mevcut dönemin sonun…
  [3] kargo_ve_teslimat.md › Mağazadan Teslim Al  (skor 2.55)
      Online siparişler ücretsiz olarak en yakın mağazadan teslim alınabilir. Ürün mağazaya ulaştığında SMS gönderil…
```

API anahtarı ayarlıysa bu parçalar Claude'a gönderilir ve cevap, kaynak numaralarıyla (`[1]`) birlikte bu listenin altına yazdırılır.

Kendi dokümanlarınızı kullanmak için `docs/` klasörüne `.md` veya `.txt` dosyası koymanız yeterli.

## Testler

```bash
pip install -r requirements-dev.txt
pytest
```

## Arama kalitesi

`eval/sorular.jsonl` içinde 25 soru ve her birinin doğru kaynağı var. Sorular dokümandaki kelimeleri tekrar etmek yerine bir müşterinin soracağı gibi yazıldı.

```bash
python eval/evaluate.py
```

| Ölçüt | BM25 |
|---|---|
| hit@1 (doğru bölüm ilk sırada) | %80 |
| recall@3 (doğru bölüm ilk 3'te) | %92 |
| MRR | 0.86 |

Kaçırılan sorular eş anlamlı ifadelerden kaynaklanıyor ("internetten" ↔ "online", "iki saat" ↔ "2 Saatte"). Kelime tabanlı aramanın bilinen sınırı; anlamsal (embedding) arama eklemek için doğal bir sonraki adım. CI, recall@3 %85'in altına düşerse başarısız olur.

## Notlar

- Model: `claude-opus-5-5`, `effort: low` (kısa soru-cevap için). Güvenlik reddi durumunda `fallbacks: "default"` ile otomatik model geçişi açık.
- Ajan döngüsü bilerek elle yazıldı (SDK'nın tool runner'ı yerine): her adım görünür ve sahte istemciyle test edilebilir.
- Sonraki adımlar: BM25 yerine/yanına embedding tabanlı arama (hibrit), yeniden sıralama (rerank) ve bunları `eval/` ile BM25 karşısında ölçmek.
