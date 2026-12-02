"""Guideline retrieval for the RAG step.

Chunks from data/processed/guideline_sections.jsonl (notebook 07) are embedded with
all-MiniLM-L6-v2 and searched with a FAISS inner-product index cached in .cache/retrieval.
Only triage criteria and the ESI algorithm are searched: worked patient stories look like a
patient's message but carry no criteria, so they crowd out the useful sections.
The resource-counting rule (algorithm note C) is always returned, because it is what separates
ESI 3, 4 and 5 and a low-acuity message rarely resembles it.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from src.guidelines import Chunk

ROOT = Path(__file__).resolve().parents[3]
CORPUS_PATH = ROOT / "data" / "processed" / "guideline_sections.jsonl"
CACHE_DIR = ROOT / ".cache" / "retrieval"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
BACKEND = os.getenv("EMBEDDING_BACKEND", "sentence-transformers")
FASTEMBED_BATCH_SIZE = 4

RETRIEVABLE_KINDS = ("criteria", "algorithm")
EXCLUDED_SECTION_WORDS = ("case",)
ALWAYS_INCLUDED = "esi_algorithm-004-1"
# Sections scoring below this cosine similarity are dropped, except the KEEP_AT_LEAST best ones.
# Chosen on the 14 labelled retrieval checks (notebook 08, section 1): at 0.25 no correct section is
# lost and 8 unrelated ones are removed; from 0.28 correct sections start to disappear. A plain
# cut-off without the floor would lose correct sections (they score 0.17 to 0.56, unrelated ones
# 0.12 to 0.46), so the two best are always kept and Gemini never gets no guideline at all.
MIN_SIMILARITY = float(os.getenv("RETRIEVAL_MIN_SIMILARITY", "0.25"))
KEEP_AT_LEAST = 2
AGE_GROUPS = {
    "adult": ("all", "adult"),
    "child": ("all", "child"),
    "all": ("all", "adult", "child"),
}
SUMMARY_MARKER = "Details gathered:"


@dataclass(frozen=True)
class Index:
    chunks: tuple[Chunk, ...]
    faiss_index: object


def is_retrievable(chunk: Chunk, kinds: tuple[str, ...]) -> bool:
    section = chunk.section.lower()
    return chunk.kind in kinds and not any(word in section for word in EXCLUDED_SECTION_WORDS)


def read_corpus(path: Path = CORPUS_PATH) -> list[Chunk]:
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing. Run notebooks/07_guideline_corpus.ipynb first.")
    with path.open(encoding="utf-8") as file:
        return [Chunk(**json.loads(line)) for line in file]


def load_chunks(path: Path = CORPUS_PATH, kinds: tuple[str, ...] = RETRIEVABLE_KINDS) -> list[Chunk]:
    return [chunk for chunk in read_corpus(path) if is_retrievable(chunk, kinds)]


def heading(chunk: Chunk) -> str:
    return ". ".join(part for part in (chunk.chapter, chunk.section, chunk.subsection) if part)


def passage(chunk: Chunk) -> str:
    return f"{heading(chunk)}. {chunk.text}"


@lru_cache(maxsize=1)
def embedder():
    if BACKEND == "fastembed":
        from fastembed import TextEmbedding

        return TextEmbedding(MODEL_NAME)
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME, device="cpu")


def embed(texts: list[str]) -> np.ndarray:
    if BACKEND == "fastembed":
        vectors = np.asarray(list(embedder().embed(texts, batch_size=FASTEMBED_BATCH_SIZE)), dtype="float32")
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    vectors = embedder().encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vectors, dtype="float32")


def cache_path(texts: list[str]) -> Path:
    digest = hashlib.sha256(f"{MODEL_NAME}|{BACKEND}".encode())
    for text in texts:
        digest.update(text.encode("utf-8"))
    return CACHE_DIR / f"{digest.hexdigest()[:16]}.npy"


def build_index(chunks: list[Chunk], use_cache: bool = True) -> Index:
    import faiss

    texts = [passage(chunk) for chunk in chunks]
    cached = cache_path(texts)
    if use_cache and cached.exists():
        vectors = np.load(cached)
    else:
        vectors = embed(texts)
        if use_cache:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            np.save(cached, vectors)

    faiss_index = faiss.IndexFlatIP(vectors.shape[1])
    faiss_index.add(vectors)
    return Index(tuple(chunks), faiss_index)


@lru_cache(maxsize=1)
def default_index() -> Index:
    return build_index(load_chunks())


def query_text(query: str) -> str:
    """Put the interview summary first, so it survives MiniLM's 256-token limit."""
    if SUMMARY_MARKER in query:
        before, _, summary = query.partition(SUMMARY_MARKER)
        return f"{summary.strip()}\n{before.strip()}"
    return query.strip()


def pin(hits: list[tuple[Chunk, float]], index: Index, k: int) -> list[tuple[Chunk, float]]:
    if any(chunk.id == ALWAYS_INCLUDED for chunk, _ in hits):
        return hits
    pinned = next((chunk for chunk in index.chunks if chunk.id == ALWAYS_INCLUDED), None)
    if pinned is None or k < 2:
        return hits
    return hits[:k - 1] + [(pinned, 0.0)]


def above_threshold(hits: list[tuple[Chunk, float]], min_similarity: float | None,
                    keep_at_least: int = KEEP_AT_LEAST) -> list[tuple[Chunk, float]]:
    """Drop weak matches, but always keep the `keep_at_least` best ones. None turns it off."""
    if min_similarity is None:
        return hits
    return [(chunk, score) for i, (chunk, score) in enumerate(hits)
            if i < keep_at_least or score >= min_similarity]


def search(query: str, k: int = 5, age_group: str = "adult", index: Index | None = None,
           pinned: bool = True, min_similarity: float | None = MIN_SIMILARITY) -> list[tuple[Chunk, float]]:
    """Up to k chunks for the query with their cosine similarity, best first.

    Weak matches (below min_similarity) are dropped except the two best; the resource rule is then
    added when `pinned`. min_similarity=None gives the plain top k."""
    index = index or default_index()
    allowed = AGE_GROUPS.get(age_group, AGE_GROUPS["all"])
    scores, rows = index.faiss_index.search(embed([query_text(query)]), index.faiss_index.ntotal)

    hits = []
    for score, row in zip(scores[0], rows[0]):
        chunk = index.chunks[row]
        if chunk.age_group in allowed:
            hits.append((chunk, float(score)))
        if len(hits) == k:
            break
    hits = above_threshold(hits, min_similarity)
    return pin(hits, index, k) if pinned else hits


def retrieve(query: str, k: int = 5, age_group: str = "adult") -> list[Chunk]:
    """Return the k guideline chunks most relevant to `query`."""
    if not query or not query.strip():
        return []
    return [chunk for chunk, _ in search(query, k, age_group)]
