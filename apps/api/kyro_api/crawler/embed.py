"""Meaning vectors for passages and questions, in many languages (NFR-18).

The model is the one the SRS names. It runs in ONNX, which needs no PyTorch (D-029).
"""

import os
from collections.abc import Sequence
from functools import lru_cache
from typing import Protocol

MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIMENSIONS = 384

Vector = list[float]


class Embedder(Protocol):
    def __call__(self, texts: Sequence[str]) -> list[Vector]:
        """Unit-length vectors, so the product of two of them is their cosine similarity."""
        ...


class LocalEmbedder:
    """Downloads the model (220 MB) on first use into FASTEMBED_CACHE_PATH."""

    def __init__(self) -> None:
        from fastembed import TextEmbedding  # Slow to import, and the API does not need it.

        # Half of the processor's threads: with all of them it was slower (D-145).
        threads = os.environ.get("EMBED_THREADS") or min(4, max(2, (os.cpu_count() or 2) // 2))
        self._model = TextEmbedding(MODEL_ID, threads=int(threads))

    def __call__(self, texts: Sequence[str]) -> list[Vector]:
        return [normalize(vector.tolist()) for vector in self._model.embed(list(texts))]


@lru_cache
def local_embedder() -> LocalEmbedder:
    return LocalEmbedder()


def normalize(vector: Vector) -> Vector:
    length = sum(value * value for value in vector) ** 0.5
    return [value / length for value in vector] if length else vector


def cosine(first: Vector, second: Vector) -> float:
    return sum(a * b for a, b in zip(first, second, strict=True))
