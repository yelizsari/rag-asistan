"""Bağımlılıksız BM25 arama. Türkçe için basit normalizasyon + kök kırpma."""
import math
import re
from collections import Counter

from .ingest import Chunk

_TR = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")
_STOP = set("ve veya ile bir bu şu o da de mi mı mu mü için gibi kadar ne nasıl hangi "
            "ben sen biz siz var yok olan olarak ama fakat çok daha en her ise".split())


def tokenize(text: str) -> list[str]:
    text = text.translate(_TR).lower()
    tokens = re.findall(r"[a-zçğıöşü0-9]+", text)
    # Türkçe ekleri kabaca yakalamak için ilk 5 harf (ör. "iadeler" -> "iadel", "iade" -> "iade")
    return [t[:5] for t in tokens if t not in _STOP and len(t) > 1]


class BM25:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.docs = [tokenize(f"{c.section} {c.text}") for c in chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.avgdl = sum(map(len, self.docs)) / max(len(self.docs), 1)
        df = Counter(t for d in self.docs for t in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        q = tokenize(query)
        scores = []
        for i, tf in enumerate(self.tf):
            dl, s = len(self.docs[i]), 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            if s > 0:
                scores.append((self.chunks[i], s))
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:k]
