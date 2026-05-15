"""
RAG Types Demo
Demonstrates: Self-RAG, Corrective RAG, Fusion RAG, Advanced RAG, Speculative RAG

Requirements:
    pip install openai faiss-cpu sentence-transformers numpy
"""

import os
import re
import json
import time
import numpy as np
from dataclasses import dataclass, field
from typing import Optional
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# ── sentence-transformers (optional graceful fallback) ─────────────────────────
try:
    from sentence_transformers import SentenceTransformer
    _EMBED_MODEL = SentenceTransformer("all-MiniLM-L6-v2")
    def embed(texts: list[str]) -> np.ndarray:
        return _EMBED_MODEL.encode(texts, normalize_embeddings=True)
except ImportError:
    # deterministic fake embeddings so the demo runs without the library
    def embed(texts: list[str]) -> np.ndarray:
        rng = np.random.default_rng(42)
        return rng.random((len(texts), 64)).astype("float32")

try:
    import faiss
    _FAISS = True
except ImportError:
    _FAISS = False

# ── OpenAI client ─────────────────────────────────────────────────────────────
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))
MODEL = "gpt-4o-mini"

def llm(prompt: str, max_tokens: int = 512) -> str:
    resp = client.chat.completions.create(
        model=MODEL,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.choices[0].message.content.strip()

# ── Shared corpus ──────────────────────────────────────────────────────────────
CORPUS = [
    "Python was created by Guido van Rossum and first released in 1991.",
    "Machine learning is a subset of artificial intelligence that enables systems to learn from data.",
    "RAG stands for Retrieval-Augmented Generation, combining retrieval with language models.",
    "Transformers revolutionized NLP by introducing the self-attention mechanism in 2017.",
    "Vector databases store embeddings and enable semantic similarity search at scale.",
    "FAISS is a library developed by Meta for efficient similarity search of dense vectors.",
    "Self-RAG teaches models to reflect on retrieval and generation using special tokens.",
    "Corrective RAG adds a retrieval evaluator that corrects low-quality retrieved documents.",
    "Fusion RAG merges results from multiple retrieval queries using reciprocal rank fusion.",
    "Speculative RAG uses a draft model to generate candidates verified by a larger model.",
]

# ── Simple vector store ────────────────────────────────────────────────────────
@dataclass
class VectorStore:
    docs: list[str] = field(default_factory=list)
    _vecs: Optional[np.ndarray] = field(default=None, repr=False)

    def build(self, docs: list[str]) -> "VectorStore":
        self.docs = docs
        self._vecs = embed(docs)
        return self

    def search(self, query: str, k: int = 3) -> list[str]:
        q = embed([query])
        scores = (self._vecs @ q.T).flatten()
        idxs = np.argsort(scores)[::-1][:k]
        return [self.docs[i] for i in idxs]

STORE = VectorStore().build(CORPUS)

# ═══════════════════════════════════════════════════════════════════════════════
# 1. NAIVE RAG  (baseline)
# ═══════════════════════════════════════════════════════════════════════════════
def naive_rag(query: str) -> dict:
    """Retrieve → Generate (no reflection or correction)."""
    docs = STORE.search(query, k=3)
    context = "\n".join(f"- {d}" for d in docs)
    answer = llm(
        f"Answer the question using only the context below.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}"
    )
    return {"type": "Naive RAG", "query": query, "retrieved": docs, "answer": answer}


# ═══════════════════════════════════════════════════════════════════════════════
# 2. ADVANCED RAG
#    — query rewriting + re-ranking step before generation
# ═══════════════════════════════════════════════════════════════════════════════
def advanced_rag(query: str) -> dict:
    """Pre-retrieval query rewriting + post-retrieval re-ranking."""
    # Step 1 – rewrite query for better retrieval
    rewritten = llm(
        f"Rewrite the following search query to be more specific and keyword-rich "
        f"for a vector database lookup. Return only the rewritten query.\n\nQuery: {query}"
    )

    # Step 2 – retrieve with rewritten query
    docs = STORE.search(rewritten, k=5)

    # Step 3 – re-rank: ask LLM to score each doc's relevance
    scored = []
    for doc in docs:
        score_txt = llm(
            f"Rate the relevance of the passage to the question on a scale 1-10. "
            f"Reply with a single integer.\n\nQuestion: {query}\nPassage: {doc}"
        )
        try:
            score = int(re.search(r"\d+", score_txt).group())
        except Exception:
            score = 5
        scored.append((score, doc))

    top_docs = [d for _, d in sorted(scored, reverse=True)[:3]]

    context = "\n".join(f"- {d}" for d in top_docs)
    answer = llm(
        f"Answer the question using only the context below.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}"
    )
    return {
        "type": "Advanced RAG",
        "query": query,
        "rewritten_query": rewritten,
        "retrieved": top_docs,
        "answer": answer,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# 3. SELF-RAG
#    — model decides WHEN to retrieve, then critiques its own output
# ═══════════════════════════════════════════════════════════════════════════════
def self_rag(query: str) -> dict:
    """
    Simulates Self-RAG's four reflection tokens:
      [Retrieve]  — should we retrieve?
      [IsRel]     — are docs relevant?
      [IsSup]     — does context support the answer?
      [IsUse]     — is the answer useful?
    """
    # Token 1: [Retrieve]
    retrieve_decision = llm(
        f"Should external documents be retrieved to answer this question? "
        f"Reply with YES or NO only.\n\nQuestion: {query}"
    )
    should_retrieve = "yes" in retrieve_decision.lower()

    docs, is_relevant, is_supported = [], "N/A", "N/A"

    if should_retrieve:
        docs = STORE.search(query, k=3)
        context = "\n".join(f"- {d}" for d in docs)

        # Token 2: [IsRel]
        is_relevant = llm(
            f"Are these passages relevant to the question? Reply YES or NO.\n\n"
            f"Question: {query}\nPassages:\n{context}"
        )

        # Generate answer
        draft = llm(
            f"Answer using only the context below.\n\nContext:\n{context}\n\nQuestion: {query}"
        )

        # Token 3: [IsSup]
        is_supported = llm(
            f"Is the answer fully supported by the context? Reply YES or NO.\n\n"
            f"Context:\n{context}\nAnswer: {draft}"
        )
    else:
        draft = llm(query)

    # Token 4: [IsUse]
    is_useful = llm(
        f"Is this answer useful and complete? Reply YES or NO.\n\nAnswer: {draft}"
    )

    return {
        "type": "Self-RAG",
        "query": query,
        "[Retrieve]": retrieve_decision,
        "[IsRel]": is_relevant,
        "[IsSup]": is_supported,
        "[IsUse]": is_useful,
        "retrieved": docs,
        "answer": draft,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# 4. CORRECTIVE RAG (CRAG)
#    — retrieval evaluator → corrective web action if docs are poor
# ═══════════════════════════════════════════════════════════════════════════════
def corrective_rag(query: str) -> dict:
    """
    Evaluate retrieved docs; if score < threshold, 'web-search' for corrections
    (simulated here with a second corpus query + knowledge distillation).
    """
    docs = STORE.search(query, k=3)
    context = "\n".join(f"- {d}" for d in docs)

    # Evaluate relevance quality (1–10)
    eval_txt = llm(
        f"Rate the overall quality/relevance of the passages for answering the "
        f"question (1 = useless, 10 = perfect). Reply with a single integer.\n\n"
        f"Question: {query}\nPassages:\n{context}"
    )
    try:
        quality = int(re.search(r"\d+", eval_txt).group())
    except Exception:
        quality = 5

    correction_applied = False
    correction_note = ""

    if quality < 6:
        correction_applied = True
        correction_note = (
            "Low-quality docs detected. Applying corrective action: "
            "knowledge distillation + alternative retrieval."
        )
        # Simulated corrective action: ask LLM to distil key facts
        distilled = llm(
            f"The retrieved passages were low quality. Based on your training knowledge, "
            f"provide 3 concise bullet-point facts relevant to: {query}"
        )
        # Merge distilled knowledge into context
        context = distilled + "\n" + context

    answer = llm(
        f"Answer the question using only the context below.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}"
    )

    return {
        "type": "Corrective RAG",
        "query": query,
        "retrieval_quality_score": quality,
        "correction_applied": correction_applied,
        "correction_note": correction_note,
        "retrieved": docs,
        "answer": answer,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# 5. FUSION RAG (RAG-Fusion)
#    — multiple sub-queries → reciprocal rank fusion → generate
# ═══════════════════════════════════════════════════════════════════════════════
def _reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0) + 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


def fusion_rag(query: str) -> dict:
    """Generate multiple sub-queries, retrieve for each, fuse with RRF."""
    # Step 1 – generate diverse sub-queries
    sub_q_txt = llm(
        f"Generate 3 different search queries that together cover all aspects of "
        f"the following question. Return a JSON array of strings.\n\nQuestion: {query}"
    )
    try:
        sub_queries = json.loads(re.search(r"\[.*\]", sub_q_txt, re.S).group())
    except Exception:
        sub_queries = [query, f"explain {query}", f"details about {query}"]

    # Step 2 – retrieve for each sub-query
    rankings = [STORE.search(sq, k=5) for sq in sub_queries]

    # Step 3 – reciprocal rank fusion
    fused_docs = _reciprocal_rank_fusion(rankings)[:4]

    context = "\n".join(f"- {d}" for d in fused_docs)
    answer = llm(
        f"Answer the question using only the context below.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}"
    )

    return {
        "type": "Fusion RAG",
        "query": query,
        "sub_queries": sub_queries,
        "fused_docs": fused_docs,
        "answer": answer,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# 6. SPECULATIVE RAG
#    — small "draft" LLM generates candidates; large "verifier" LLM selects best
# ═══════════════════════════════════════════════════════════════════════════════
def speculative_rag(query: str, n_drafts: int = 3) -> dict:
    """
    Draft phase  : lightweight call generates N candidate answers quickly.
    Verify phase : authoritative model scores and selects the best draft.
    """
    docs = STORE.search(query, k=3)
    context = "\n".join(f"- {d}" for d in docs)

    # Draft phase (simulated with haiku-class prompting style)
    drafts = []
    for i in range(n_drafts):
        draft = llm(
            f"Provide a concise answer (2 sentences max) to the question using "
            f"the context. Variation {i+1}.\n\nContext:\n{context}\n\nQuestion: {query}",
            max_tokens=150,
        )
        drafts.append(draft)

    # Verify phase – pick best draft
    numbered = "\n".join(f"[{i+1}] {d}" for i, d in enumerate(drafts))
    verdict = llm(
        f"You are a verifier. Select the most accurate and complete answer "
        f"from the candidates below. Reply with ONLY the number of the best "
        f"answer (1, 2, or 3).\n\nQuestion: {query}\n\nCandidates:\n{numbered}"
    )
    try:
        best_idx = int(re.search(r"\d", verdict).group()) - 1
        best_idx = max(0, min(best_idx, n_drafts - 1))
    except Exception:
        best_idx = 0

    return {
        "type": "Speculative RAG",
        "query": query,
        "retrieved": docs,
        "drafts": drafts,
        "verifier_choice": best_idx + 1,
        "answer": drafts[best_idx],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Runner
# ═══════════════════════════════════════════════════════════════════════════════
RAG_VARIANTS = [
    ("Naive RAG",      naive_rag),
    ("Advanced RAG",   advanced_rag),
    ("Self-RAG",       self_rag),
    ("Corrective RAG", corrective_rag),
    ("Fusion RAG",     fusion_rag),
    ("Speculative RAG",speculative_rag),
]

DEMO_QUERY = "What is RAG and how does it work with vector databases?"


def run_demo(query: str = DEMO_QUERY, variants: list[str] | None = None):
    """Run selected (or all) RAG variants and pretty-print results."""
    selected = [
        (name, fn) for name, fn in RAG_VARIANTS
        if variants is None or name in variants
    ]

    print(f"\n{'='*70}")
    print(f"  RAG Types Demo  |  Query: {query}")
    print(f"{'='*70}\n")

    for name, fn in selected:
        print(f"{'─'*70}")
        print(f"  {name}")
        print(f"{'─'*70}")
        try:
            result = fn(query)
            # Print every field except the answer
            for k, v in result.items():
                if k in ("type", "answer"):
                    continue
                label = k.replace("_", " ").title()
                if isinstance(v, list):
                    print(f"  {label}:")
                    for item in v:
                        print(f"    • {item}")
                else:
                    print(f"  {label}: {v}")
            print(f"\n  ANSWER:\n  {result['answer']}\n")
        except Exception as exc:
            print(f"  ERROR: {exc}\n")
        time.sleep(0.5)  # avoid rate-limit burst

    print(f"{'='*70}")
    print("  Demo complete.")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    run_demo()
