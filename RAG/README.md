# RAG Types Demo

A hands-on Python demo that implements and compares six Retrieval-Augmented Generation (RAG) patterns using OpenAI's GPT models and sentence embeddings for vector search.

---

## Project Structure

```
RAG/
├── rag_types_demo.py   # All six RAG implementations
├── requirements.txt    # Python dependencies
└── README.md           # This file
```

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

Create a `.env` file in the project root (one level above `RAG/`):

```
OPENAI_API_KEY=sk-...
```

The script uses `python-dotenv` to load this automatically.

### 3. Run the demo

```bash
python RAG/rag_types_demo.py
```

### Run a specific subset

```python
from rag_types_demo import run_demo

run_demo(
    query="How does FAISS work?",
    variants=["Self-RAG", "Fusion RAG"]
)
```

---

## Dependencies

| Package | Purpose |
|---|---|
| `openai` | LLM calls via GPT-4o-mini |
| `python-dotenv` | Load `.env` file |
| `sentence-transformers` | Embed documents and queries (`all-MiniLM-L6-v2`) |
| `faiss-cpu` | Fast vector similarity search |
| `numpy` | Vector math |

> **Note:** `sentence-transformers` and `faiss-cpu` are optional. If not installed, the demo falls back to deterministic random embeddings so it still runs end-to-end.

---

## What is RAG?

**Retrieval-Augmented Generation (RAG)** is an architecture that improves LLM responses by fetching relevant external documents at inference time and injecting them into the prompt as context. This grounds the model's answer in actual data rather than relying purely on its training knowledge.

The core pipeline:

```
User Query → Retrieve relevant docs → Inject into prompt → LLM generates answer
```

The six patterns below all build on this foundation, each solving a different weakness of the naive approach.

---

## RAG Types

### 1. Naive RAG (Baseline)

**What it is:** The simplest RAG implementation — retrieve top-k documents and pass them verbatim to the LLM.

**Pipeline:**
```
Query → Vector Search → Top-k Docs → LLM Prompt → Answer
```

**How it works:**
1. Embed the query using a sentence transformer model.
2. Perform cosine similarity search against the document store.
3. Concatenate the top-k results as context.
4. Send context + query to the LLM and return the response.

**Strengths:**
- Simple to implement and understand.
- Low latency — single retrieval call, single LLM call.
- Good baseline for benchmarking.

**Weaknesses:**
- No guarantee that retrieved docs are actually relevant.
- Query phrasing directly limits retrieval quality.
- No mechanism to detect or fix bad retrievals.
- Hallucination risk if retrieved docs are off-topic.

**Best for:** Prototyping, low-stakes Q&A, well-structured corpora where retrieval is reliable.

---

### 2. Advanced RAG

**What it is:** Enhances Naive RAG with a **pre-retrieval** query rewriting step and a **post-retrieval** LLM-based re-ranking step.

**Pipeline:**
```
Query → LLM Rewrite → Vector Search (top-5) → LLM Re-rank → Top-3 Docs → LLM → Answer
```

**How it works:**
1. **Query Rewriting (pre-retrieval):** The LLM reformulates the user's query into a more keyword-rich, specific form optimised for vector search.
2. **Retrieval:** The rewritten query is used to retrieve a larger candidate set (top-5).
3. **Re-ranking (post-retrieval):** Each candidate document is scored 1–10 by the LLM for relevance to the original query. The top-3 are kept.
4. **Generation:** The re-ranked context is passed to the LLM for the final answer.

**Strengths:**
- Better retrieval quality through smarter queries.
- Re-ranking filters out marginally relevant documents.
- Works on the same index as Naive RAG — no extra infrastructure.

**Weaknesses:**
- Higher latency — multiple LLM calls for rewriting and re-ranking.
- Higher cost per query.
- Re-ranking with the same LLM used for generation can introduce bias.

**Best for:** Production Q&A where answer quality is critical and some latency increase is acceptable.

---

### 3. Self-RAG

**What it is:** A self-reflective framework where the model **decides whether to retrieve at all**, and then critiques both the retrieved documents and its own generated answer using special reflection tokens.

**Pipeline:**
```
Query → [Retrieve?] → (if YES) Vector Search → [IsRel?] → Generate → [IsSup?] → [IsUse?] → Answer
```

**Reflection Tokens:**

| Token | Question asked | Purpose |
|---|---|---|
| `[Retrieve]` | Should external docs be retrieved for this query? | Avoids unnecessary retrieval for simple factual questions |
| `[IsRel]` | Are the retrieved passages relevant to the question? | Filters irrelevant retrieval results |
| `[IsSup]` | Is the generated answer supported by the context? | Detects unsupported or hallucinated claims |
| `[IsUse]` | Is the final answer useful and complete? | Quality gate before returning to the user |

**How it works:**
1. The model first decides if retrieval is even necessary.
2. If retrieval is triggered, documents are fetched and relevance is checked.
3. A draft answer is generated and tested for support by the context.
4. A final usefulness check gates the answer before it is returned.

**Strengths:**
- Avoids retrieval overhead for questions the LLM can answer from training.
- Multi-stage self-critique reduces hallucination risk.
- Mimics a reasoning agent — the model is in control of its own process.

**Weaknesses:**
- Most expensive pattern — up to 5 LLM calls per query.
- Reflection quality depends on the capability of the underlying model.
- `[IsUse]` being NO currently has no fallback in this demo.

**Best for:** High-stakes domains (medical, legal, financial) where answer faithfulness is critical.

**Paper:** [Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection (Asai et al., 2023)](https://arxiv.org/abs/2310.11511)

---

### 4. Corrective RAG (CRAG)

**What it is:** Adds a **retrieval evaluator** that scores the quality of retrieved documents. If the quality falls below a threshold, a corrective action is triggered — in practice a web search, simulated here with LLM knowledge distillation.

**Pipeline:**
```
Query → Vector Search → Evaluator (score 1-10) → [score ≥ 6?]
                                                    ├── YES → Generate from docs
                                                    └── NO  → Distil facts + merge → Generate
```

**How it works:**
1. Retrieve candidate documents with vector search.
2. An LLM evaluator scores the overall relevance quality (1–10).
3. If quality score < 6: a corrective action fires — the LLM distils key facts from its training knowledge and merges them with the retrieved context.
4. The final (possibly corrected) context is passed to the LLM for generation.

**Strengths:**
- Gracefully handles low-quality retrieval without failing silently.
- Corrective action can integrate web search for fresh information.
- The evaluator score is transparent and auditable.

**Weaknesses:**
- Adds an extra LLM call (the evaluator) to every query.
- Knowledge distillation fallback introduces training-data knowledge, not live external data.
- Threshold tuning (currently 6/10) is empirical.

**Best for:** Systems querying dynamic or sparse corpora where retrieval reliability varies.

**Paper:** [Corrective Retrieval Augmented Generation (Yan et al., 2024)](https://arxiv.org/abs/2401.15884)

---

### 5. Fusion RAG (RAG-Fusion)

**What it is:** Generates **multiple sub-queries** from the original question, retrieves results for each independently, then merges all result lists using **Reciprocal Rank Fusion (RRF)** before generating an answer.

**Pipeline:**
```
Query → LLM → [sub-query 1, sub-query 2, sub-query 3]
                    ↓               ↓               ↓
              Vector Search   Vector Search   Vector Search
                    ↓               ↓               ↓
                        Reciprocal Rank Fusion
                                ↓
                          Top-4 Fused Docs → LLM → Answer
```

**Reciprocal Rank Fusion (RRF):**

Each document is scored across all ranked lists using:

```
RRF_score(doc) = Σ  1 / (k + rank_i)
```

where `k = 60` (a smoothing constant) and `rank_i` is the document's rank in list `i`. Documents appearing highly in multiple lists get the highest combined scores.

**How it works:**
1. The LLM generates 3 diverse sub-queries that together cover different facets of the original question.
2. A separate vector search is run for each sub-query, returning top-5 results each.
3. RRF merges the three ranked lists into a single consensus ranking.
4. The top-4 fused documents form the context for the final LLM generation.

**Strengths:**
- Captures multiple semantic angles of a complex question.
- RRF is robust to individual retrieval failures — a bad sub-query is outvoted.
- No special training or fine-tuning required.

**Weaknesses:**
- 3 sub-queries means 3× retrieval cost.
- Sub-query generation quality depends on the LLM.
- Can retrieve redundant documents if sub-queries are too similar.

**Best for:** Complex, multi-faceted questions; broad research queries; improving recall over a large corpus.

**Paper:** [RAG-Fusion (Raudaschl, 2023)](https://arxiv.org/abs/2402.03367)

---

### 6. Speculative RAG

**What it is:** Separates generation into two phases — a fast **draft** phase producing multiple candidate answers, and an authoritative **verify** phase where a more capable model selects the best one.

**Pipeline:**
```
Query → Vector Search → Context
                            ↓
              Draft Model × N → [draft_1, draft_2, draft_3]
                                            ↓
                                    Verifier Model
                                            ↓
                                     Best Draft → Answer
```

**How it works:**
1. Retrieve top-k documents as context.
2. **Draft phase:** The LLM generates N candidate answers (default 3) with short, concise prompts. This simulates a lightweight/fast draft model.
3. **Verify phase:** A verifier prompt presents all candidates to the LLM and asks it to select the most accurate and complete one by number.
4. The winning draft is returned as the final answer.

**Strengths:**
- Diversity of drafts increases the chance that at least one answer is correct.
- Verification adds a quality gate without a full chain-of-thought re-generation.
- Naturally parallelisable — all N drafts can be generated concurrently.

**Weaknesses:**
- N+1 LLM calls per query (N drafts + 1 verification).
- If all drafts are wrong, the verifier still picks one.
- The verifier and drafter being the same model limits independence of the check.

**Best for:** Scenarios where answer diversity and accuracy matter; can be enhanced by using a smaller/faster model for drafting and a larger model for verification.

**Paper:** [Speculative RAG: Enhancing Retrieval Augmented Generation through Drafting (Rao et al., 2024)](https://arxiv.org/abs/2407.08223)

---

## Comparison Summary

| Pattern | Extra LLM Calls | Key Mechanism | Best Strength | Main Tradeoff |
|---|---|---|---|---|
| **Naive RAG** | 0 | Direct retrieve + generate | Simplicity, speed | No quality control |
| **Advanced RAG** | N+1 (re-rank) | Query rewrite + re-rank | Better retrieval precision | Higher latency + cost |
| **Self-RAG** | Up to 4 | Reflection tokens | Faithful, self-audited answers | Most expensive |
| **Corrective RAG** | 1 (evaluator) | Retrieval quality scoring | Resilient to bad retrieval | Evaluator threshold tuning |
| **Fusion RAG** | 1 (sub-queries) | Multi-query + RRF | High recall, multi-faceted | 3× retrieval cost |
| **Speculative RAG** | N (drafts) | Draft → Verify | Answer diversity + quality gate | N+1 calls, same-model limit |

---

## How the Vector Store Works

The demo uses a lightweight in-memory vector store backed by NumPy cosine similarity:

1. All corpus documents are encoded into dense vectors using `sentence-transformers/all-MiniLM-L6-v2`.
2. At query time, the query is encoded and compared to all document vectors using dot product similarity (vectors are L2-normalised, so dot product = cosine similarity).
3. The top-k documents by score are returned.

In production, replace this with a dedicated vector database such as **Pinecone**, **Weaviate**, **Qdrant**, or **FAISS** for scalability.

---

## Extending the Demo

**Swap the corpus:** Replace the `CORPUS` list in `rag_types_demo.py` with your own documents.

**Change the model:** Update `MODEL = "gpt-4o-mini"` to any OpenAI model (e.g. `"gpt-4o"`).

**Add a real web search to CRAG:** In `corrective_rag()`, replace the `distilled = llm(...)` fallback with a real search API call (e.g. Tavily, SerpAPI).

**Parallelise Speculative RAG drafts:** Use `concurrent.futures.ThreadPoolExecutor` to generate all N drafts simultaneously.
