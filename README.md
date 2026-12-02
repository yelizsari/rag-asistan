# RAG Asistan

[![CI](https://github.com/yelizsari/rag-asistan/actions/workflows/ci.yml/badge.svg)](https://github.com/yelizsari/rag-asistan/actions/workflows/ci.yml)

Kurgusal perakende şirketi **Lumora Market**'in politika dokümanları üzerinde soru-cevap yapan basit bir RAG (Retrieval-Augmented Generation) örneği.

```
soru ──► BM25 arama (docs/) ──► en ilgili k parça ──► Claude (kaynaklı cevap, [n] atıflı)
```

## Yapı

| Dosya | Görev |
|---|---|
| `rag/ingest.py` | `docs/` altındaki `.md`/`.txt` dosyalarını başlıklara göre, uzun bölümleri örtüşmeli olarak parçalar |
| `rag/retriever.py` | Bağımlılıksız BM25 arama; Türkçe için küçük harf, stopword ve 5 harflik kök kırpma |
| `rag/generator.py` | Parçaları `<kaynak>` etiketleriyle Claude'a verir, cevabı akıtarak yazdırır |
| `app.py` | Komut satırı arayüzü |
| `tests/` | Birim testleri (Claude çağrısı sahte istemciyle test edilir, API anahtarı gerekmez) |
| `eval/` | 25 soruluk arama kalitesi ölçüm seti ve script |

## Kurulum

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...   # veya: ant auth login
```

## Kullanım

```bash
python app.py "Online siparişi nasıl iade ederim, para ne zaman gelir?"
python app.py                              # etkileşimli mod
python app.py --sadece-arama "taksit"      # API anahtarı gerekmez, sadece arama
```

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
- Sonraki adımlar: BM25 yerine/yanına embedding tabanlı arama (hibrit), yeniden sıralama (rerank) ve bunları `eval/` ile BM25 karşısında ölçmek.
