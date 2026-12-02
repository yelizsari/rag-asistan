"""Arama kalitesini ölçer: her soru için doğru bölüm ilk k sonuçta mı?

Kullanım:
  python eval/evaluate.py                  # rapor
  python eval/evaluate.py --min-recall 0.8 # recall@3 eşiğin altındaysa hata kodu döner (CI için)
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rag.ingest import load_chunks  # noqa: E402
from rag.retriever import BM25  # noqa: E402


def evaluate(k: int = 3) -> dict:
    index = BM25(load_chunks(ROOT / "docs"))
    rows = [json.loads(l) for l in (ROOT / "eval" / "sorular.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    hit1 = hitk = rr = 0.0
    misses = []
    for r in rows:
        hits = index.search(r["soru"], k=k)
        rank = next((i for i, (c, _) in enumerate(hits, 1)
                     if c.source == r["kaynak"] and c.section == r["bolum"]), None)
        if rank:
            hitk += 1
            hit1 += rank == 1
            rr += 1 / rank
        else:
            top = f"{hits[0][0].source} › {hits[0][0].section}" if hits else "(sonuç yok)"
            misses.append((r["soru"], f'{r["kaynak"]} › {r["bolum"]}', top))
    n = len(rows)
    return {"n": n, "k": k, "hit@1": hit1 / n, f"recall@{k}": hitk / n, "mrr": rr / n, "misses": misses}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-k", type=int, default=3)
    p.add_argument("--min-recall", type=float, default=None)
    args = p.parse_args()
    res = evaluate(args.k)
    key = f"recall@{args.k}"
    print(f"{res['n']} soru | hit@1 {res['hit@1']:.0%} | {key} {res[key]:.0%} | MRR {res['mrr']:.2f}")
    for soru, beklenen, bulunan in res["misses"]:
        print(f"  ✗ {soru}\n      beklenen: {beklenen}\n      ilk sonuç: {bulunan}")
    if args.min_recall is not None and res[key] < args.min_recall:
        print(f"{key} {res[key]:.0%} < eşik {args.min_recall:.0%}")
        sys.exit(1)


if __name__ == "__main__":
    main()
