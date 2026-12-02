"""Dokümanları okuyup başlık bazlı, örtüşmeli parçalara (chunk) böler."""
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Chunk:
    id: int
    source: str   # dosya adı
    section: str  # en yakın markdown başlığı
    text: str


def _split_long(text: str, max_words: int, overlap: int) -> list[str]:
    words = text.split()
    if len(words) <= max_words:
        return [text]
    parts, step = [], max_words - overlap
    for start in range(0, len(words), step):
        parts.append(" ".join(words[start:start + max_words]))
        if start + max_words >= len(words):
            break
    return parts


def load_chunks(docs_dir: str | Path, max_words: int = 120, overlap: int = 30) -> list[Chunk]:
    """docs_dir altındaki .md/.txt dosyalarını başlıklara göre parçalar."""
    chunks: list[Chunk] = []
    for path in sorted(Path(docs_dir).glob("**/*")):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        section, buf = path.stem, []

        def flush():
            body = "\n".join(buf).strip()
            if body:
                for piece in _split_long(body, max_words, overlap):
                    chunks.append(Chunk(len(chunks), path.name, section, piece))
            buf.clear()

        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("#"):
                flush()
                section = line.lstrip("#").strip()
            else:
                buf.append(line)
        flush()
    return chunks
