"""
RAG Explorer — Streamlit Application
Understand and compare four retrieval strategies on the SAME query & corpus:

    • Self-RAG        — model reflects on whether/what to retrieve and self-critiques
    • Corrective RAG  — grades retrieval quality and corrects when it's poor
    • Fusion RAG      — multi-query generation fused with Reciprocal Rank Fusion
    • BM25 + ReRank   — lexical BM25 retrieval refined by a cross-encoder re-ranker

Three tabs:
    🧪 Playground   — run one strategy and inspect its internal trace
    ⚖️  Compare      — run several strategies side-by-side on one query (metrics table)
    📚 Explanation  — how each strategy works, pros/cons, and when to use it

Run:  streamlit run rag_explorer.py
"""

import os
import io
import re
import json
import math
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import streamlit as st
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# ── Document text extraction: PDF/DOCX optional, everything else falls back ─────
try:
    import PyPDF2
    _PDF = True
except ImportError:
    _PDF = False

try:
    from docx import Document as DocxDocument
    _DOCX = True
except ImportError:
    _DOCX = False


def extract_text(uploaded_file) -> str:
    """Best-effort text extraction for any uploaded file type."""
    data = uploaded_file.read()
    name = uploaded_file.name.lower()
    if name.endswith(".pdf") and _PDF:
        reader = PyPDF2.PdfReader(io.BytesIO(data))
        return "\n".join(p.extract_text() or "" for p in reader.pages)
    if name.endswith(".docx") and _DOCX:
        doc = DocxDocument(io.BytesIO(data))
        return "\n".join(para.text for para in doc.paragraphs if para.text.strip())
    # Any other format (txt, md, csv, json, code, log, unrecognised binary, …):
    # decode as text on a best-effort basis.
    return data.decode("utf-8", errors="ignore")


def chunk_text(text: str, size: int = 200, overlap: int = 40) -> list[str]:
    """Split extracted text into overlapping word-window passages for retrieval."""
    words = text.split()
    chunks, i = [], 0
    while i < len(words):
        chunks.append(" ".join(words[i : i + size]))
        i += size - overlap
    return [c for c in chunks if len(c.strip()) > 30]

# ── Embeddings: sentence-transformers with graceful fallback ────────────────────
try:
    from sentence_transformers import SentenceTransformer

    @st.cache_resource(show_spinner=False)
    def _load_embed_model():
        return SentenceTransformer("all-MiniLM-L6-v2")

    def embed(texts: list[str]) -> np.ndarray:
        return _load_embed_model().encode(texts, normalize_embeddings=True)

    _EMBED_REAL = True
except ImportError:
    def embed(texts: list[str]) -> np.ndarray:
        # Deterministic pseudo-embeddings so the app runs without the library.
        vecs = []
        for t in texts:
            rng = np.random.default_rng(abs(hash(t)) % (2**31))
            v = rng.random(64).astype("float32")
            vecs.append(v / (np.linalg.norm(v) + 1e-9))
        return np.array(vecs)

    _EMBED_REAL = False


# ── Cross-encoder re-ranker: optional, falls back to dense similarity ───────────
try:
    from sentence_transformers import CrossEncoder

    @st.cache_resource(show_spinner=False)
    def _load_cross_encoder():
        return CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")

    def rerank_scores(query: str, docs: list[str]) -> list[float]:
        pairs = [[query, d] for d in docs]
        return [float(s) for s in _load_cross_encoder().predict(pairs)]

    _RERANK_REAL = True
except ImportError:
    def rerank_scores(query: str, docs: list[str]) -> list[float]:
        # Fallback: cosine similarity of dense embeddings as a proxy score.
        q = embed([query])
        d = embed(docs)
        return [float(s) for s in (d @ q.T).flatten()]

    _RERANK_REAL = False


# ── BM25 lexical index: rank_bm25 with a self-contained fallback ────────────────
_STOP = {
    "the", "a", "an", "of", "and", "or", "to", "in", "is", "are", "for", "on",
    "with", "as", "by", "at", "it", "this", "that", "be", "was", "were", "how",
    "what", "which", "who", "does", "do", "can", "we", "use", "using",
}


def _tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP]


try:
    from rank_bm25 import BM25Okapi
    _BM25_REAL = True

    class BM25Index:
        def __init__(self, docs: list[str]):
            self.docs = docs
            self._bm25 = BM25Okapi([_tokenize(d) for d in docs])

        def scores(self, query: str) -> list[float]:
            return list(self._bm25.get_scores(_tokenize(query)))

except ImportError:
    _BM25_REAL = False

    class BM25Index:
        """Minimal BM25 (Okapi) implementation — used when rank_bm25 is absent."""

        def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
            self.docs = docs
            self.k1, self.b = k1, b
            self._toks = [_tokenize(d) for d in docs]
            self._len = [len(t) for t in self._toks]
            self._avglen = (sum(self._len) / len(self._len)) if self._len else 0.0
            self._freqs = [Counter(t) for t in self._toks]
            df: Counter = Counter()
            for t in self._toks:
                df.update(set(t))
            n = len(docs)
            self._idf = {
                term: math.log(1 + (n - dfi + 0.5) / (dfi + 0.5))
                for term, dfi in df.items()
            }

        def scores(self, query: str) -> list[float]:
            q = _tokenize(query)
            out = []
            for i, freqs in enumerate(self._freqs):
                s = 0.0
                for term in q:
                    if term not in freqs:
                        continue
                    idf = self._idf.get(term, 0.0)
                    tf = freqs[term]
                    denom = tf + self.k1 * (
                        1 - self.b + self.b * (self._len[i] / (self._avglen or 1))
                    )
                    s += idf * (tf * (self.k1 + 1)) / (denom or 1)
                out.append(s)
            return out


# ── LLM client (OpenAI, matches the rest of the repo) ───────────────────────────
MODEL = "gpt-4o-mini"

# Counts LLM calls for the current strategy run (reset by run_strategy()).
_CALL_COUNTER = {"n": 0}


@st.cache_resource(show_spinner=False)
def _get_client():
    return OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))


def llm(prompt: str, max_tokens: int = 500, system: str = "") -> str:
    _CALL_COUNTER["n"] += 1
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    resp = _get_client().chat.completions.create(
        model=MODEL, max_tokens=max_tokens, messages=messages
    )
    return resp.choices[0].message.content.strip()


# ── Demo corpus (multi-domain so lexical vs semantic retrieval differ) ───────────
DEFAULT_CORPUS = [
    "Retrieval-Augmented Generation (RAG) combines a retriever with a language model so answers are grounded in external documents rather than only model parameters.",
    "A vector database stores dense embeddings and enables semantic similarity search, returning passages whose meaning is close to the query even without shared keywords.",
    "BM25 is a lexical ranking function based on term frequency and inverse document frequency; it excels at exact keyword and rare-term matching but ignores synonyms.",
    "A cross-encoder re-ranker jointly encodes the query and a candidate passage to produce a precise relevance score, at higher compute cost than bi-encoder retrieval.",
    "Reciprocal Rank Fusion (RRF) merges several ranked lists by summing 1/(k + rank) for each document, rewarding items that appear near the top of multiple rankings.",
    "Self-RAG trains a model to emit reflection tokens deciding when to retrieve, whether passages are relevant, and whether its answer is supported and useful.",
    "Corrective RAG (CRAG) adds a lightweight retrieval evaluator; when confidence is low it triggers query rewriting or a web search to correct poor context.",
    "Chunking splits long documents into overlapping passages so that retrieval returns focused, self-contained context that fits the model's window.",
    "Hybrid search blends lexical BM25 scores with dense vector similarity, capturing both exact keyword hits and semantic matches in a single ranked list.",
    "Embedding models like sentence-transformers map text to fixed-length vectors where cosine similarity approximates semantic relatedness.",
    "Hallucination is when a language model generates fluent but unsupported or false statements; grounding answers in retrieved evidence reduces its frequency.",
    "The context window is the maximum number of tokens a model can attend to at once; retrieval must fit the most relevant passages within it.",
    "Query expansion generates additional phrasings or sub-questions to improve recall when a single query misses relevant documents.",
    "A bi-encoder embeds queries and documents independently for fast approximate nearest-neighbour search across millions of vectors.",
    "Precision measures how many retrieved passages are relevant, while recall measures how many relevant passages were retrieved; re-rankers mainly improve precision.",
    "FAISS is a library from Meta for efficient similarity search and clustering of dense vectors, widely used as a local vector store.",
    "Prompt injection is an attack where malicious text inside retrieved documents overrides the system's instructions to the language model.",
    "Evaluation of RAG systems uses metrics such as faithfulness, answer relevance, and context precision, often scored by an LLM judge.",
    "Multi-hop questions require combining facts from several documents; naive single-shot retrieval often fails to gather all necessary evidence.",
    "Temperature controls randomness in generation; lower values make grounded, factual RAG answers more deterministic and repeatable.",
]

DEFAULT_QUERY = "How does BM25 differ from vector search, and when should I add a re-ranker?"


# ── Retrieval infrastructure ────────────────────────────────────────────────────
@dataclass
class Corpus:
    docs: list[str] = field(default_factory=list)
    _vecs: Optional[np.ndarray] = field(default=None, repr=False)
    _bm25: Optional[BM25Index] = field(default=None, repr=False)

    def build(self, docs: list[str]) -> "Corpus":
        self.docs = docs
        self._vecs = embed(docs)
        self._bm25 = BM25Index(docs)
        return self

    def dense_search(self, query: str, k: int = 4) -> list[str]:
        if not self.docs:
            return []
        q = embed([query])
        scores = (self._vecs @ q.T).flatten()
        idxs = np.argsort(scores)[::-1][:k]
        return [self.docs[i] for i in idxs]

    def bm25_search(self, query: str, k: int = 8) -> list[str]:
        if not self.docs:
            return []
        scores = np.array(self._bm25.scores(query))
        idxs = np.argsort(scores)[::-1][:k]
        return [self.docs[i] for i in idxs]


@st.cache_resource(show_spinner=False)
def _build_default_corpus() -> Corpus:
    return Corpus().build(DEFAULT_CORPUS)


def _generate(query: str, docs: list[str], style: str = "") -> str:
    context = "\n".join(f"- {d}" for d in docs) if docs else "(no context retrieved)"
    extra = f" {style}" if style else ""
    return llm(
        f"Answer the question using primarily the context below. Be concise and "
        f"factual.{extra}\n\nContext:\n{context}\n\nQuestion: {query}"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# RAG strategy implementations
# Each returns a dict with at least: answer, retrieved, trace (list[(label, detail)])
# ═══════════════════════════════════════════════════════════════════════════════
def self_rag(query: str, corpus: Corpus) -> dict:
    """Reflection-token pipeline: [Retrieve] → [IsRel] → draft → [IsSup] → [IsUse]."""
    trace = []
    retrieve_decision = llm(
        f"You have a searchable knowledge base / uploaded document corpus available. "
        f"Should passages be retrieved from it to answer this question well? "
        f"Reply with YES or NO only.\n\nQuestion: {query}",
        max_tokens=4,
    )
    should_retrieve = "yes" in retrieve_decision.lower()
    trace.append(("[Retrieve]", retrieve_decision.strip()))

    docs, is_relevant, is_supported = [], "N/A", "N/A"
    if should_retrieve:
        docs = corpus.dense_search(query, k=3)
        context = "\n".join(f"- {d}" for d in docs)
        is_relevant = llm(
            f"Are these passages relevant to the question? Reply YES or NO.\n\n"
            f"Question: {query}\nPassages:\n{context}",
            max_tokens=4,
        )
        trace.append(("[IsRel]", is_relevant.strip()))
        draft = _generate(query, docs)
        is_supported = llm(
            f"Is the answer fully supported by the context? Reply YES or NO.\n\n"
            f"Context:\n{context}\nAnswer: {draft}",
            max_tokens=4,
        )
        trace.append(("[IsSup]", is_supported.strip()))
    else:
        draft = llm(
            query,
            system="Answer directly from your own general knowledge in one or two "
            "sentences. No document retrieval was performed for this question because "
            "it was judged unnecessary — do not claim you cannot access files or "
            "documents; just answer the question.",
        )
        trace.append(("Parametric", "Answered from model knowledge (no retrieval)"))

    is_useful = llm(
        f"Is this answer useful and complete? Reply YES or NO.\n\nAnswer: {draft}",
        max_tokens=4,
    )
    trace.append(("[IsUse]", is_useful.strip()))

    return {
        "answer": draft,
        "retrieved": docs,
        "trace": trace,
        "tokens": {
            "[Retrieve]": retrieve_decision.strip(),
            "[IsRel]": is_relevant.strip(),
            "[IsSup]": is_supported.strip(),
            "[IsUse]": is_useful.strip(),
        },
    }


def corrective_rag(query: str, corpus: Corpus) -> dict:
    """Grade retrieval quality (1–10); if poor, correct via knowledge distillation."""
    trace = []
    docs = corpus.dense_search(query, k=3)
    context = "\n".join(f"- {d}" for d in docs)
    trace.append(("Retrieve", f"Fetched {len(docs)} candidate passages"))

    eval_txt = llm(
        f"Rate how well these passages let you answer the question "
        f"(1 = useless, 10 = perfect). Reply with a single integer only.\n\n"
        f"Question: {query}\nPassages:\n{context}",
        max_tokens=4,
    )
    try:
        quality = int(re.search(r"\d+", eval_txt).group())
    except Exception:
        quality = 5
    quality = max(1, min(quality, 10))
    trace.append(("Evaluate", f"Retrieval quality score = {quality}/10"))

    correction_applied = quality < 6
    if correction_applied:
        distilled = llm(
            f"The retrieved passages were judged low quality. From your own knowledge, "
            f"give 3 concise, factual bullet points relevant to: {query}"
        )
        context = distilled + "\n" + context
        trace.append(("Correct", "Quality below threshold → distilled knowledge merged in"))
    else:
        trace.append(("Correct", "Quality above threshold → context used as-is"))

    answer = _generate(query, [context])
    return {
        "answer": answer,
        "retrieved": docs,
        "trace": trace,
        "quality_score": quality,
        "correction_applied": correction_applied,
    }


def _rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0.0) + 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


def fusion_rag(query: str, corpus: Corpus) -> dict:
    """Generate diverse sub-queries → retrieve each → fuse with RRF → generate."""
    trace = []
    sub_q_txt = llm(
        f"Generate 3 different search queries that together cover all aspects of the "
        f"question. Return a JSON array of strings only.\n\nQuestion: {query}"
    )
    try:
        sub_queries = json.loads(re.search(r"\[.*\]", sub_q_txt, re.S).group())
        sub_queries = [str(s) for s in sub_queries][:3]
    except Exception:
        sub_queries = [query, f"explain {query}", f"details about {query}"]
    trace.append(("Expand", f"Generated {len(sub_queries)} sub-queries"))

    rankings = [corpus.dense_search(sq, k=5) for sq in sub_queries]
    fused = _rrf(rankings)[:4]
    trace.append(("Fuse", f"Merged {len(sub_queries)} rankings via RRF → top {len(fused)}"))

    answer = _generate(query, fused)
    return {
        "answer": answer,
        "retrieved": fused,
        "trace": trace,
        "sub_queries": sub_queries,
    }


def bm25_rerank_rag(query: str, corpus: Corpus) -> dict:
    """Lexical BM25 recall (top-8) → cross-encoder re-rank → top-3 → generate."""
    trace = []
    candidates = corpus.bm25_search(query, k=8)
    trace.append(("BM25", f"Lexical retrieval → {len(candidates)} candidates"))

    scores = rerank_scores(query, candidates)
    ranked = sorted(zip(scores, candidates), key=lambda x: x[0], reverse=True)
    top = [d for _, d in ranked[:3]]
    reranked = [(round(float(s), 3), d) for s, d in ranked[:3]]
    engine = "cross-encoder" if _RERANK_REAL else "dense-similarity (fallback)"
    trace.append(("Re-rank", f"{engine} re-scored → kept top {len(top)}"))

    answer = _generate(query, top)
    return {
        "answer": answer,
        "retrieved": top,
        "trace": trace,
        "reranked": reranked,
        "rerank_engine": engine,
    }


STRATEGIES = {
    "Self-RAG": self_rag,
    "Corrective RAG": corrective_rag,
    "Fusion RAG": fusion_rag,
    "BM25 + ReRank": bm25_rerank_rag,
}


# ── Static metadata used across tabs ────────────────────────────────────────────
META = {
    "Self-RAG": {
        "icon": "🤔",
        "color": "#cc6600",
        "tagline": "Model reflects on when to retrieve and self-critiques its answer",
        "retrieval": "Dense (conditional)",
        "extra_calls": "3–4 reflection calls",
        "cost": "High",
        "best_for": "Mixed queries where some need retrieval and some don't; reducing hallucination.",
        "strengths": [
            "Skips retrieval when the model already knows the answer",
            "Self-checks grounding (IsSup) and usefulness (IsUse) before returning",
            "Transparent reflection tokens make failures auditable",
        ],
        "weaknesses": [
            "Several extra LLM calls → higher latency and cost",
            "Quality depends on the reflection prompts / a tuned model",
        ],
    },
    "Corrective RAG": {
        "icon": "🔧",
        "color": "#cc0000",
        "tagline": "Grades retrieval quality and corrects when the context is weak",
        "retrieval": "Dense + fallback",
        "extra_calls": "1 grade (+1 if correcting)",
        "cost": "Medium",
        "best_for": "Sparse or noisy knowledge bases where retrieval sometimes fails.",
        "strengths": [
            "Detects low-quality retrieval instead of blindly trusting it",
            "Recovers via a corrective action (distillation / rewrite / web)",
            "Cheap on the happy path — only pays extra when retrieval is poor",
        ],
        "weaknesses": [
            "The corrective fallback can reintroduce hallucination if ungrounded",
            "A single quality grade can be miscalibrated",
        ],
    },
    "Fusion RAG": {
        "icon": "🔀",
        "color": "#006633",
        "tagline": "Multiple query rephrasings fused with Reciprocal Rank Fusion",
        "retrieval": "Dense × N queries",
        "extra_calls": "1 sub-query gen",
        "cost": "Medium",
        "best_for": "Ambiguous or broad questions where one phrasing misses documents.",
        "strengths": [
            "Higher recall — different phrasings surface different passages",
            "RRF robustly rewards docs ranked highly by several queries",
            "No re-ranker model required",
        ],
        "weaknesses": [
            "N retrieval passes → more vector-search work",
            "Can pull in loosely related passages, diluting precision",
        ],
    },
    "BM25 + ReRank": {
        "icon": "🎯",
        "color": "#7b2d8b",
        "tagline": "Fast lexical recall refined by a precise cross-encoder re-ranker",
        "retrieval": "Lexical + re-rank",
        "extra_calls": "0 LLM (uses re-ranker)",
        "cost": "Low (LLM) / Medium (rerank)",
        "best_for": "Keyword-heavy domains: code, IDs, legal, product names, exact terms.",
        "strengths": [
            "BM25 nails exact keyword and rare-term matches vectors miss",
            "Cross-encoder re-rank sharply improves precision of the top passages",
            "No extra LLM calls for retrieval — often the cheapest to generate",
        ],
        "weaknesses": [
            "BM25 alone misses synonyms / paraphrases (no semantics)",
            "Cross-encoder adds its own inference latency",
        ],
    },
}


# ═══════════════════════════════════════════════════════════════════════════════
# Runner with metrics
# ═══════════════════════════════════════════════════════════════════════════════
def run_strategy(name: str, query: str, corpus: Corpus) -> dict:
    _CALL_COUNTER["n"] = 0
    start = time.perf_counter()
    result = STRATEGIES[name](query, corpus)
    elapsed = time.perf_counter() - start
    result["strategy"] = name
    result["latency_s"] = round(elapsed, 2)
    result["llm_calls"] = _CALL_COUNTER["n"]
    result["num_retrieved"] = len(result.get("retrieved", []))
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# UI helpers
# ═══════════════════════════════════════════════════════════════════════════════
def _trace_html(trace: list[tuple], color: str) -> str:
    rows = ""
    for label, detail in trace:
        rows += (
            f'<div style="display:flex;align-items:flex-start;gap:10px;margin-bottom:8px;">'
            f'<div style="background:{color};color:#fff;border-radius:6px;padding:3px 10px;'
            f'font-size:11px;font-weight:700;white-space:nowrap;min-width:80px;text-align:center;">'
            f'{label}</div>'
            f'<div style="color:#cbd5e1;font-size:13px;line-height:1.5;">{detail}</div></div>'
        )
    return (
        f'<div style="border-left:2px solid {color}55;padding-left:10px;margin:4px 0 12px;">'
        f'{rows}</div>'
    )


def _chunks_expander(docs: list[str], color: str):
    if not docs:
        return
    with st.expander(f"Retrieved context ({len(docs)} chunks)", expanded=False):
        for i, doc in enumerate(docs, 1):
            st.markdown(
                f'<div style="background:#0d2744;border-left:3px solid {color};'
                f'padding:8px 12px;margin-bottom:8px;border-radius:4px;font-size:13px;'
                f'color:#e2e8f0;"><b style="color:{color};">Chunk {i}</b><br>{doc}</div>',
                unsafe_allow_html=True,
            )


def _render_strategy_extras(result: dict):
    name = result["strategy"]
    color = META[name]["color"]

    if name == "Self-RAG":
        tokens = result.get("tokens", {})
        badges = ""
        for label, val in tokens.items():
            v = val.upper()
            c = "#16a34a" if "YES" in v else "#dc2626" if "NO" in v else "#64748b"
            badges += (
                f'<span style="background:{c};color:#fff;padding:2px 10px;border-radius:12px;'
                f'font-size:12px;font-weight:600;margin:0 6px 6px 0;display:inline-block;">'
                f'{label}: {v}</span>'
            )
        st.markdown(f'<div>{badges}</div>', unsafe_allow_html=True)

    elif name == "Corrective RAG":
        score = result.get("quality_score", 0)
        c = "#16a34a" if score >= 6 else "#dc2626"
        st.markdown(
            f'<b style="color:#e2e8f0;">Retrieval quality:</b> '
            f'<span style="background:{c};color:#fff;padding:3px 14px;border-radius:12px;'
            f'font-weight:700;">{score}/10</span>',
            unsafe_allow_html=True,
        )
        if result.get("correction_applied"):
            st.warning("Correction triggered — distilled knowledge merged into context.")
        else:
            st.success("Quality threshold met — no correction needed.")

    elif name == "Fusion RAG":
        st.markdown('<b style="color:#e2e8f0;">Sub-queries:</b>', unsafe_allow_html=True)
        for i, sq in enumerate(result.get("sub_queries", []), 1):
            st.markdown(
                f'<div style="color:#cbd5e1;font-size:13px;margin:2px 0;">'
                f'<b style="color:{color};">{i}.</b> {sq}</div>',
                unsafe_allow_html=True,
            )

    elif name == "BM25 + ReRank":
        st.markdown(
            f'<b style="color:#e2e8f0;">Re-rank engine:</b> '
            f'<code style="background:#0d2744;color:#c4b5fd;padding:2px 8px;border-radius:4px;">'
            f'{result.get("rerank_engine", "")}</code>',
            unsafe_allow_html=True,
        )
        for score, doc in result.get("reranked", []):
            st.markdown(
                f'<div style="color:#cbd5e1;font-size:13px;margin:4px 0;">'
                f'<b style="color:{color};">{score}</b> — {doc[:110]}…</div>',
                unsafe_allow_html=True,
            )


def _answer_card(answer: str, color: str):
    st.markdown(
        f'<div style="background:#112d4e;border-left:5px solid {color};border-radius:10px;'
        f'padding:16px 20px;margin:8px 0 14px;font-size:15px;line-height:1.75;color:#e2e8f0;'
        f'box-shadow:0 4px 20px rgba(0,0,0,0.35);">{answer}</div>',
        unsafe_allow_html=True,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# CSS
# ═══════════════════════════════════════════════════════════════════════════════
CSS = """
<style>
.stApp { background:#0a1f38 !important; color:#cbd5e1; }
.main .block-container { padding-top:1rem; max-width:1080px; }
h1,h2,h3 { color:#fff !important; }
.stApp p, .stApp li, .stApp span { color:#cbd5e1; }
hr { border-color:rgba(255,255,255,0.1) !important; }
.stTextArea textarea, .stTextInput input {
    background:#0d2744 !important; color:#e2e8f0 !important;
    border:1.5px solid #1e4a7a !important; border-radius:8px !important;
}
.stTextArea label, .stTextInput label, .stSelectbox label, .stMultiSelect label {
    color:#e2e8f0 !important; font-weight:600; }
.stSelectbox > div > div, .stMultiSelect > div > div {
    background:#0d2744 !important; color:#e2e8f0 !important; border-color:#1e4a7a !important; }
.stButton button, .stFormSubmitButton button {
    background:linear-gradient(135deg,#1d4ed8,#2563eb) !important; color:#fff !important;
    border:none !important; border-radius:8px !important; font-weight:700 !important; }
[data-testid="stExpander"] details {
    background:#0d2744 !important; border-radius:10px !important;
    border:1px solid rgba(255,255,255,0.08) !important; }
[data-testid="stExpander"] summary { color:#e2e8f0 !important; font-weight:600; }
.stTabs [data-baseweb="tab-list"] { gap:6px; }
.stTabs [data-baseweb="tab"] {
    background:#0d2744; border-radius:8px 8px 0 0; padding:8px 18px; color:#cbd5e1; }
.stTabs [aria-selected="true"] { background:#1e3a5c !important; color:#fff !important; }
[data-testid="stMetric"] {
    background:#112d4e; border:1px solid rgba(255,255,255,0.08);
    border-radius:10px; padding:12px 14px; }
[data-testid="stMetricValue"], [data-testid="stMetricLabel"] { color:#e2e8f0 !important; }
table { color:#e2e8f0 !important; }
thead tr th { background:#1e3a5c !important; color:#fff !important; }
tbody tr td { background:#0d2744 !important; }
</style>
"""


# ═══════════════════════════════════════════════════════════════════════════════
# Tabs
# ═══════════════════════════════════════════════════════════════════════════════
def tab_playground(corpus: Corpus, has_key: bool):
    st.markdown("### 🧪 Playground — run one strategy and inspect its trace")

    names = list(STRATEGIES.keys())
    c1, c2 = st.columns([1, 2])
    with c1:
        name = st.selectbox("Strategy", names, key="pg_strategy")
    with c2:
        meta = META[name]
        st.markdown(
            f'<div style="background:{meta["color"]};color:#fff;border-radius:8px;'
            f'padding:10px 14px;margin-top:26px;font-size:13px;">'
            f'{meta["icon"]} <b>{name}</b> — {meta["tagline"]}</div>',
            unsafe_allow_html=True,
        )

    query = st.text_area(
        "Question", value=DEFAULT_QUERY, height=90, key="pg_query"
    )
    run = st.button(f"🔍 Run {name}", use_container_width=True, key="pg_run")

    if run:
        if not has_key:
            st.error("Set OPENAI_API_KEY in your .env file to run a strategy.", icon="🔑")
            return
        if not query.strip():
            st.warning("Enter a question first.")
            return
        with st.spinner(f"Running {name}…"):
            try:
                result = run_strategy(name, query.strip(), corpus)
            except Exception as exc:
                st.error(f"Error: {exc}")
                return

        m1, m2, m3 = st.columns(3)
        m1.metric("Latency", f"{result['latency_s']} s")
        m2.metric("LLM calls", result["llm_calls"])
        m3.metric("Retrieved chunks", result["num_retrieved"])

        color = META[name]["color"]
        st.markdown("#### 💡 Answer")
        _answer_card(result["answer"], color)

        st.markdown("#### 🔬 Pipeline trace")
        st.markdown(_trace_html(result["trace"], color), unsafe_allow_html=True)
        _render_strategy_extras(result)
        _chunks_expander(result["retrieved"], color)


def tab_compare(corpus: Corpus, has_key: bool):
    st.markdown("### ⚖️ Compare strategies on the same query")

    selected = st.multiselect(
        "Strategies to compare",
        list(STRATEGIES.keys()),
        default=list(STRATEGIES.keys()),
        key="cmp_sel",
    )
    query = st.text_area("Question", value=DEFAULT_QUERY, height=90, key="cmp_query")
    run = st.button("⚔️ Run comparison", use_container_width=True, key="cmp_run")

    st.markdown("#### 📋 Characteristics (static reference)")
    ref_rows = "".join(
        f"<tr><td><b>{META[n]['icon']} {n}</b></td><td>{META[n]['retrieval']}</td>"
        f"<td>{META[n]['extra_calls']}</td><td>{META[n]['cost']}</td>"
        f"<td>{META[n]['best_for']}</td></tr>"
        for n in STRATEGIES
    )
    st.markdown(
        '<div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;'
        'font-size:13px;">'
        '<thead><tr><th style="text-align:left;padding:8px;">Strategy</th>'
        '<th style="text-align:left;padding:8px;">Retrieval</th>'
        '<th style="text-align:left;padding:8px;">Extra LLM calls</th>'
        '<th style="text-align:left;padding:8px;">Relative cost</th>'
        '<th style="text-align:left;padding:8px;">Best for</th></tr></thead>'
        f'<tbody>{ref_rows}</tbody></table></div>',
        unsafe_allow_html=True,
    )

    if run:
        if not has_key:
            st.error("Set OPENAI_API_KEY in your .env file to run a comparison.", icon="🔑")
            return
        if not selected:
            st.warning("Pick at least one strategy.")
            return
        if not query.strip():
            st.warning("Enter a question first.")
            return

        results = {}
        prog = st.progress(0.0)
        for i, name in enumerate(selected, 1):
            with st.spinner(f"Running {name}…"):
                try:
                    results[name] = run_strategy(name, query.strip(), corpus)
                except Exception as exc:
                    st.error(f"{name} failed: {exc}")
            prog.progress(i / len(selected))
        prog.empty()

        if not results:
            return

        st.markdown("#### 📊 Live metrics")
        metric_rows = "".join(
            f"<tr><td><b>{META[n]['icon']} {n}</b></td>"
            f"<td style='text-align:center;'>{r['latency_s']} s</td>"
            f"<td style='text-align:center;'>{r['llm_calls']}</td>"
            f"<td style='text-align:center;'>{r['num_retrieved']}</td></tr>"
            for n, r in results.items()
        )
        st.markdown(
            '<div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;'
            'font-size:13px;"><thead><tr>'
            '<th style="text-align:left;padding:8px;">Strategy</th>'
            '<th style="padding:8px;">Latency</th>'
            '<th style="padding:8px;">LLM calls</th>'
            '<th style="padding:8px;">Chunks</th></tr></thead>'
            f'<tbody>{metric_rows}</tbody></table></div>',
            unsafe_allow_html=True,
        )

        st.markdown("#### 💬 Answers side by side")
        cols = st.columns(len(results))
        for col, (name, r) in zip(cols, results.items()):
            color = META[name]["color"]
            with col:
                st.markdown(
                    f'<div style="background:{color};color:#fff;border-radius:8px 8px 0 0;'
                    f'padding:8px 12px;font-weight:700;font-size:13px;">'
                    f'{META[name]["icon"]} {name}</div>',
                    unsafe_allow_html=True,
                )
                _answer_card(r["answer"], color)
                with st.expander("Trace & context"):
                    st.markdown(_trace_html(r["trace"], color), unsafe_allow_html=True)
                    for j, doc in enumerate(r["retrieved"], 1):
                        st.caption(f"Chunk {j}: {doc[:140]}…")


def tab_explanation():
    st.markdown("### 📚 How each RAG type works")
    st.markdown(
        '<div style="background:rgba(147,197,253,0.10);border:1px solid rgba(147,197,253,0.25);'
        'border-radius:8px;padding:10px 14px;font-size:13px;color:#93c5fd;margin-bottom:14px;">'
        'ℹ️ All four are <b>post-retrieval / retrieval-strategy</b> variants of RAG. They differ in '
        '<b>how</b> they retrieve and <b>how much</b> they check the result before answering.'
        '</div>',
        unsafe_allow_html=True,
    )

    detail = {
        "Self-RAG": (
            "**Idea:** the model emits *reflection tokens* to control its own RAG loop.\n\n"
            "1. **[Retrieve]** — decide if retrieval is even needed for this query.\n"
            "2. **[IsRel]** — judge whether the retrieved passages are relevant.\n"
            "3. **Draft** — generate an answer from the (relevant) context.\n"
            "4. **[IsSup]** — check the answer is *supported* by the context (grounding).\n"
            "5. **[IsUse]** — final gate: is the answer actually useful and complete?\n\n"
            "**Pick it when** your traffic is a mix — some questions need documents, some don't — "
            "and you want the system to catch its own unsupported claims."
        ),
        "Corrective RAG": (
            "**Idea:** don't blindly trust retrieval — *grade* it, and *correct* when it's weak.\n\n"
            "1. **Retrieve** candidate passages.\n"
            "2. **Evaluate** their quality with a lightweight grader (here: a 1–10 score).\n"
            "3. **Branch** — above threshold, use context as-is; below it, take a corrective "
            "action (knowledge distillation here; in production, query rewriting or web search).\n"
            "4. **Generate** from the (possibly corrected) context.\n\n"
            "**Pick it when** your knowledge base is patchy and retrieval sometimes returns "
            "irrelevant or empty context — CRAG recovers instead of hallucinating on bad input."
        ),
        "Fusion RAG": (
            "**Idea:** one phrasing of a query misses documents — so ask several ways and fuse.\n\n"
            "1. **Expand** — the LLM writes N diverse sub-queries covering different angles.\n"
            "2. **Retrieve** independently for each sub-query.\n"
            "3. **Fuse** the ranked lists with **Reciprocal Rank Fusion**: "
            "`score(doc) = Σ 1/(k + rank)`, rewarding docs ranked highly by multiple queries.\n"
            "4. **Generate** from the fused top-k.\n\n"
            "**Pick it when** questions are broad, ambiguous, or multi-faceted and recall matters "
            "more than minimizing retrieval passes."
        ),
        "BM25 + ReRank": (
            "**Idea:** cheap high-recall *lexical* retrieval, then an expensive high-precision "
            "*re-ranker* on just the shortlist.\n\n"
            "1. **BM25** — classic TF-IDF-style lexical scoring pulls a wide top-8 candidate set; "
            "great at exact keywords, IDs, and rare terms that embeddings blur.\n"
            "2. **Re-rank** — a cross-encoder scores each (query, passage) pair jointly for precise "
            "relevance, then keep the top-3.\n"
            "3. **Generate** from the re-ranked passages.\n\n"
            "**Pick it when** the domain is keyword-heavy (code, legal, product SKUs, medical codes) "
            "or you need a strong, LLM-cheap retrieval baseline. Combine BM25 with dense search for "
            "*hybrid* retrieval to also catch synonyms."
        ),
    }

    for name in STRATEGIES:
        meta = META[name]
        with st.expander(f"{meta['icon']}  {name} — {meta['tagline']}", expanded=(name == "Self-RAG")):
            st.markdown(detail[name])
            colA, colB = st.columns(2)
            with colA:
                st.markdown("**✅ Strengths**")
                for s in meta["strengths"]:
                    st.markdown(f"- {s}")
            with colB:
                st.markdown("**⚠️ Trade-offs**")
                for w in meta["weaknesses"]:
                    st.markdown(f"- {w}")

    st.markdown("#### 🧭 Which one should I use?")
    st.markdown(
        "- **Keyword / exact-match domain** (code, legal, IDs) → **BM25 + ReRank** "
        "(add dense search for hybrid).\n"
        "- **Broad or ambiguous questions**, recall matters → **Fusion RAG**.\n"
        "- **Unreliable / sparse knowledge base**, retrieval sometimes fails → **Corrective RAG**.\n"
        "- **Mixed traffic + hallucination-sensitive** (some queries need no retrieval) → **Self-RAG**.\n\n"
        "These aren't mutually exclusive — production systems often stack them "
        "(e.g. *hybrid BM25+dense retrieval → re-rank → Self-RAG-style grounding check*)."
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════════════
def main():
    st.set_page_config(
        page_title="RAG Explorer", page_icon="🧭", layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(CSS, unsafe_allow_html=True)

    # Header
    st.markdown(
        '<div style="display:flex;align-items:center;gap:14px;padding:10px 0 4px;">'
        '<span style="font-size:38px;">🧭</span>'
        '<div><div style="font-size:26px;font-weight:800;color:#fff;">RAG Explorer</div>'
        '<div style="font-size:12px;color:#94a3b8;">Understand & compare Self-RAG · '
        'Corrective RAG · Fusion RAG · BM25 + ReRank</div></div></div>',
        unsafe_allow_html=True,
    )

    has_key = bool(os.environ.get("OPENAI_API_KEY"))

    # Sidebar: environment status + corpus control
    with st.sidebar:
        st.markdown("### ⚙️ Environment")
        st.markdown(
            f"- OpenAI key: {'✅ found' if has_key else '❌ missing'}\n"
            f"- Embeddings: {'✅ sentence-transformers' if _EMBED_REAL else '⚠️ fallback (random)'}\n"
            f"- Re-ranker: {'✅ cross-encoder' if _RERANK_REAL else '⚠️ dense-similarity fallback'}\n"
            f"- BM25: {'✅ rank_bm25' if _BM25_REAL else '⚠️ built-in fallback'}"
        )
        if not (_EMBED_REAL and _RERANK_REAL and _BM25_REAL):
            st.caption(
                "For full fidelity: `pip install sentence-transformers rank_bm25`"
            )
        st.markdown("---")
        st.markdown("### 📄 Corpus")
        uploaded_files = st.file_uploader(
            "Upload documents",
            type=None,
            accept_multiple_files=True,
            help="Any file type (PDF, Word, text, markdown, code, …) — replaces the "
            "built-in demo corpus. Multiple files are merged into one corpus.",
        )
        if uploaded_files:
            docs: list[str] = []
            failed: list[str] = []
            for f in uploaded_files:
                text = extract_text(f)
                chunks = chunk_text(text)
                if chunks:
                    docs.extend(chunks)
                else:
                    failed.append(f.name)
            if docs:
                corpus = Corpus().build(docs)
                st.caption(f"{len(docs)} passages from {len(uploaded_files)} file(s)")
            else:
                corpus = _build_default_corpus()
                st.caption(f"{len(DEFAULT_CORPUS)} built-in passages (RAG / IR domain)")
            if failed:
                st.warning(f"Could not extract text from: {', '.join(failed)}")
            missing = (["PyPDF2"] if not _PDF else []) + (["python-docx"] if not _DOCX else [])
            if missing:
                st.caption(f"Install for full PDF/Word support: `pip install {' '.join(missing)}`")
        else:
            corpus = _build_default_corpus()
            st.caption(f"{len(DEFAULT_CORPUS)} built-in passages (RAG / IR domain)")

    if not has_key:
        st.info(
            "No `OPENAI_API_KEY` detected — the **Explanation** tab works fully, but running "
            "strategies needs a key in your `.env` file.",
            icon="🔑",
        )

    tabs = st.tabs(["🧪 Playground", "⚖️ Compare", "📚 Explanation"])
    with tabs[0]:
        tab_playground(corpus, has_key)
    with tabs[1]:
        tab_compare(corpus, has_key)
    with tabs[2]:
        tab_explanation()


if __name__ == "__main__":
    main()
