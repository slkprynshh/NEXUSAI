"""
Retrieval layer (blueprint Part 4.3). Pure vector search reliably misses
proper nouns, statute numbers, exact phrases — exactly what a verification
product can't afford to miss. So this is genuinely hybrid, not a vector-only
shortcut:

  1. BM25 (lexical, via rank_bm25) — good at exact terms, names, numbers.
  2. TF-IDF cosine (a real vector space, via scikit-learn) — good at
     semantic-ish overlap without needing an embeddings API call, so this
     runs fully offline. Swap in real embeddings (OpenAI/Voyage/etc.) by
     replacing `_vector_score` — the RRF fusion code doesn't change.
  3. Reciprocal Rank Fusion over both rankings (blueprint step 4).

This operates over an in-memory corpus per call, which is fine for a single
Workspace's chunk count in a demo/v1. At real scale, step 1 becomes Postgres
full-text (`tsvector`, already indexed in db/schema.sql) and step 2 becomes
pgvector — the fusion and reranking logic here ports over unchanged.
"""

from dataclasses import dataclass

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


@dataclass
class RetrievedChunk:
    chunk_id: str
    source_name: str
    text: str
    score: float


def _tokenize(text: str) -> list[str]:
    return text.lower().split()


def _bm25_rank(query: str, corpus: list[str]) -> list[int]:
    """Returns document indices ranked best-first by BM25 score."""
    tokenized_corpus = [_tokenize(doc) for doc in corpus]
    bm25 = BM25Okapi(tokenized_corpus)
    scores = bm25.get_scores(_tokenize(query))
    return list(np.argsort(scores)[::-1])


def _vector_rank(query: str, corpus: list[str]) -> list[int]:
    """TF-IDF cosine similarity ranking. Deterministic, no external API —
    see module docstring for how to swap in real embeddings later."""
    vectorizer = TfidfVectorizer()
    try:
        matrix = vectorizer.fit_transform(corpus + [query])
    except ValueError:
        # empty vocabulary (e.g. corpus of stopwords only) — degrade gracefully
        return list(range(len(corpus)))
    query_vec = matrix[-1]
    doc_matrix = matrix[:-1]
    sims = cosine_similarity(query_vec, doc_matrix).flatten()
    return list(np.argsort(sims)[::-1])


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> list[int]:
    """Standard RRF: score(doc) = sum(1 / (k + rank)) across ranking lists."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, doc_idx in enumerate(ranking):
            scores[doc_idx] = scores.get(doc_idx, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.keys(), key=lambda i: scores[i], reverse=True)


def hybrid_retrieve(
    query: str,
    corpus: list[dict],  # each: {"chunk_id", "source_name", "text"}
    top_k: int = 8,
) -> list[RetrievedChunk]:
    """
    Full pipeline: BM25 rank + TF-IDF vector rank -> RRF fusion -> top_k.
    `corpus` stands in for what would be a Postgres hybrid query
    (tsvector + pgvector) at real scale — see module docstring.
    """
    if not corpus:
        return []
    texts = [c["text"] for c in corpus]

    bm25_ranking = _bm25_rank(query, texts)
    vector_ranking = _vector_rank(query, texts)
    fused = reciprocal_rank_fusion([bm25_ranking, vector_ranking])

    results = []
    for idx in fused[:top_k]:
        c = corpus[idx]
        results.append(
            RetrievedChunk(chunk_id=c["chunk_id"], source_name=c["source_name"], text=c["text"], score=1.0)
        )
    return results


def claim_supported_by(claim_text: str, chunk_text: str, threshold: float = 0.18) -> tuple[bool, float]:
    """
    Source-span match test used by the Verifier (blueprint Part 2.2 / 3 row
    6): does this specific chunk actually support this specific claim, above
    a similarity threshold? This is deliberately a real (if simple) lexical
    overlap test rather than "ask an LLM if this supports the claim" —
    per blueprint Part 4.1 problem #5, LLM-checking-LLM inherits the same
    hallucination distribution the product exists to catch. A real deployment
    would strengthen this with NLI (natural language inference) scoring;
    this Jaccard-style overlap is the right *shape* of check to build on.
    """
    claim_terms = set(_tokenize(claim_text))
    chunk_terms = set(_tokenize(chunk_text))
    if not claim_terms:
        return False, 0.0
    overlap = len(claim_terms & chunk_terms) / len(claim_terms)
    return overlap >= threshold, round(overlap, 4)
