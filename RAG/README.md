# RAG Types — Learning Repository

A hands-on exploration of Retrieval-Augmented Generation (RAG) patterns. This repo contains two artefacts:

1. **`rag_types_demo.py`** — A standalone Python script that implements and compares six RAG strategies against a shared in-memory corpus.
2. **`medical_rag_assistant.py`** — An interactive Streamlit application that applies all seven RAG strategies (including a multi-stage pipeline) to a medical Q&A use case, with support for uploading your own documents.

---

## Project Structure

```
RAG/
├── rag_types_demo.py          # Standalone RAG implementations (console output)
├── medical_rag_assistant.py   # Streamlit medical Q&A app with document upload
├── requirements.txt           # Python dependencies
└── README.md                  # This file
```

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

Create a `.env` file in this directory:

```
OPENAI_API_KEY=sk-...
```

The scripts use `python-dotenv` to load this automatically.

### 3a. Run the console demo

```bash
python rag_types_demo.py
```

Run a specific subset:

```python
from rag_types_demo import run_demo

run_demo(
    query="How does FAISS work?",
    variants=["Self-RAG", "Fusion RAG"]
)
```

### 3b. Run the Streamlit Medical Assistant

```bash
streamlit run medical_rag_assistant.py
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
| `streamlit` | Interactive web UI |
| `PyPDF2` | Extract text from PDF files |
| `python-docx` | Extract text from Word (.docx) files |

> `sentence-transformers`, `faiss-cpu`, `PyPDF2`, and `python-docx` are optional. The app falls back gracefully if any are not installed.

---

## Medical RAG Assistant — Streamlit App

### Overview

An interactive medical Q&A application that lets you:

- Ask medical questions and get answers powered by any of the seven RAG strategies.
- **Upload your own documents** (PDF, Word, or Text) — the app indexes them and answers exclusively from the document content.
- Automatically **falls back to general medical knowledge** if the document doesn't contain enough information to answer.
- See a live **RAG Strategy Execution Guide** in the sidebar showing step-by-step how the selected strategy works.

### App Layout

```
┌─────────────────────┬────────────────────────────────────────────┐
│   SIDEBAR           │   MAIN PANEL                               │
│                     │                                            │
│  📖 RAG Strategy    │  🏥 Medical RAG Assistant                  │
│     Execution Guide │                                            │
│                     │  ┌─────────────────┬──────────────────┐   │
│  All 7 strategies   │  │ ⚙️ RAG Strategy  │ 📄 Knowledge     │   │
│  shown as           │  │    (selectbox)   │    Source        │   │
│  collapsible steps. │  │                 │    (file upload) │   │
│  Active strategy    │  └─────────────────┴──────────────────┘   │
│  auto-expands.      │                                            │
│                     │  [ Ask a medical question...          ]    │
│                     │  [ 🔍 Get Answer — Naive RAG          ]    │
│                     │                                            │
│                     │  💊 Answer  📄 Answered from Document      │
│                     │  ┌──────────────────────────────────────┐  │
│                     │  │  Answer text here...                 │  │
│                     │  └──────────────────────────────────────┘  │
│                     │                                            │
│                     │  🕑 Previous Questions                     │
└─────────────────────┴────────────────────────────────────────────┘
```

### Document Mode vs Built-in Mode

| Mode | Behaviour |
|---|---|
| **No document uploaded** | Uses the built-in 20-topic medical corpus + LLM general knowledge |
| **Document uploaded** | Answers from document context first |
| **Document uploaded, no relevant info** | Automatically falls back to general medical knowledge |

Each answer displays a source badge:

- `📄 Answered from Document` — answer came from the uploaded file
- `📄→🧠 Document had no info` — document lacked context, LLM used general knowledge
- `🧠 Built-in Knowledge` — no document uploaded, using medical corpus + LLM

---

## What is RAG?

**Retrieval-Augmented Generation (RAG)** is an architecture that improves LLM responses by fetching relevant external documents at inference time and injecting them into the prompt as context. This grounds the model's answer in actual data rather than relying purely on its training knowledge.

The core pipeline:

```
User Query → Retrieve relevant docs → Inject into prompt → LLM generates answer
```

The seven patterns below all build on this foundation, each solving a different weakness of the naive approach.

---

## RAG Types

### 1. Naive RAG (Baseline)

**What it is:** The simplest RAG implementation — retrieve top-k documents and pass them verbatim to the LLM.

**Pipeline:**
```
Query → Vector Search → Top-k Docs → LLM Prompt → Answer
```

**Execution Steps:**
1. Embed the query using a sentence transformer model.
2. Perform cosine similarity search against the document store.
3. Concatenate the top-k results as context.
4. Send context + query to the LLM and return the response.

**Strengths:** Simple, low latency, good baseline.
**Weaknesses:** No quality control on retrieved docs, hallucination risk if retrieval is off.

**Best for:** Prototyping and benchmarking.

---

### 2. Advanced RAG

**What it is:** Enhances Naive RAG with a **pre-retrieval** query rewriting step and a **post-retrieval** LLM-based re-ranking step.

**Pipeline:**
```
Query → LLM Rewrite → Vector Search (top-5) → LLM Re-rank → Top-3 Docs → LLM → Answer
```

**Execution Steps:**
1. LLM reformulates the query into a keyword-rich, specific form.
2. Retrieve a larger candidate set (top-5) using the rewritten query.
3. Each candidate is scored 1–10 by the LLM for relevance to the original query.
4. Top-3 scoring documents are passed to the LLM for final answer generation.

**Strengths:** Better retrieval precision, filters marginally relevant docs.
**Weaknesses:** Higher latency and cost — multiple LLM calls.

**Best for:** Production Q&A where answer quality is critical.

---

### 3. Self-RAG

**What it is:** A self-reflective framework where the model decides whether to retrieve at all, then critiques both the retrieved documents and its own answer using reflection tokens.

**Pipeline:**
```
Query → [Retrieve?] → (if YES) Vector Search → [IsRel?] → Generate → [IsSup?] → [IsUse?] → Answer
```

**Reflection Tokens:**

| Token | Question | Purpose |
|---|---|---|
| `[Retrieve]` | Should external docs be retrieved? | Avoids unnecessary retrieval |
| `[IsRel]` | Are the retrieved passages relevant? | Filters irrelevant results |
| `[IsSup]` | Is the answer supported by context? | Detects hallucinated claims |
| `[IsUse]` | Is the answer useful and complete? | Final quality gate |

**Strengths:** Multi-stage self-critique reduces hallucination. Skips retrieval when unnecessary.
**Weaknesses:** Up to 5 LLM calls per query — most expensive pattern.

**Best for:** High-stakes domains where answer faithfulness is critical.

**Paper:** [Self-RAG (Asai et al., 2023)](https://arxiv.org/abs/2310.11511)

---

### 4. Corrective RAG (CRAG)

**What it is:** Adds a retrieval evaluator that scores document quality. If quality is below a threshold, a corrective action supplements the context before generation.

**Pipeline:**
```
Query → Vector Search → Evaluator (score 1–10)
                              ├── score ≥ 6 → Generate from docs
                              └── score < 6 → Distil facts + merge → Generate
```

**Execution Steps:**
1. Retrieve candidate documents.
2. LLM evaluator scores overall relevance (1–10).
3. If score < 6: distil key facts and merge with retrieved context.
4. Generate final answer from the (possibly corrected) context.

**Strengths:** Handles low-quality retrieval gracefully, transparent quality score.
**Weaknesses:** Extra evaluator call on every query; threshold tuning is empirical.

**Best for:** Systems with dynamic or sparse corpora where retrieval reliability varies.

**Paper:** [Corrective RAG (Yan et al., 2024)](https://arxiv.org/abs/2401.15884)

---

### 5. Fusion RAG (RAG-Fusion)

**What it is:** Generates multiple sub-queries from the original question, retrieves results for each independently, then merges all result lists using Reciprocal Rank Fusion (RRF).

**Pipeline:**
```
Query → LLM → [sub-q 1, sub-q 2, sub-q 3]
                   ↓          ↓          ↓
             Vector Search (×3 independent)
                   ↓          ↓          ↓
                   Reciprocal Rank Fusion
                              ↓
                        Top-4 Fused Docs → LLM → Answer
```

**RRF Formula:**
```
RRF_score(doc) = Σ  1 / (k + rank_i)    where k = 60
```

**Execution Steps:**
1. LLM generates 3 diverse sub-queries covering different facets of the question.
2. Independent vector search for each sub-query (top-5 each).
3. RRF merges the three ranked lists — docs appearing highly across lists score highest.
4. Top-4 fused docs form the context for final generation.

**Strengths:** Captures multiple semantic angles, robust to individual retrieval failures.
**Weaknesses:** 3× retrieval cost, redundant docs if sub-queries are similar.

**Best for:** Complex multi-faceted questions and broad research queries.

**Paper:** [RAG-Fusion (Raudaschl, 2023)](https://arxiv.org/abs/2402.03367)

---

### 6. Speculative RAG

**What it is:** Separates generation into a fast draft phase producing multiple candidates, and a verify phase where an LLM judge selects the best one.

**Pipeline:**
```
Query → Vector Search → Context
                            ↓
              Draft (×3 variations) → [draft_1, draft_2, draft_3]
                                                  ↓
                                          Verifier LLM
                                                  ↓
                                           Best Draft → Answer
```

**Execution Steps:**
1. Retrieve top-3 relevant documents.
2. Generate 3 diverse candidate answers with variation prompting.
3. Verifier LLM evaluates all drafts and selects the most accurate.
4. Winning draft returned as the final answer.

**Strengths:** Diversity of drafts increases chance of a correct answer; natural quality gate.
**Weaknesses:** N+1 LLM calls; if all drafts are wrong, verifier still picks one.

**Best for:** Scenarios where accuracy matters and parallelisation is available.

**Paper:** [Speculative RAG (Rao et al., 2024)](https://arxiv.org/abs/2407.08223)

---

### 7. Multi RAG Pipeline

**What it is:** A sequential 4-stage pipeline that chains multiple RAG strategies — each stage refines the previous output before the final clinical response is generated.

**Pipeline:**
```
Query
  │
  ▼
Stage 1: Speculative RAG ──── Identify topic, generate best initial draft
  │
  ▼
Stage 2: Fusion RAG ──────── Multi-query retrieval, enrich context via RRF
  │
  ▼
Stage 3: Self-RAG Reflection ─ Validate grounding of enriched context
  │
  ▼
Stage 4: Advanced RAG ──────── Rewrite query, synthesise structured clinical response
  │
  ▼
Final Answer
```

**Execution Steps:**
1. **Speculative RAG** — identifies the topic and generates 3 candidate answers; verifier picks the best as an initial finding.
2. **Fusion RAG** — generates 3 sub-queries, retrieves independently, and fuses results via RRF for enriched context.
3. **Self-RAG reflection** — validates whether the initial finding is supported by the enriched context.
4. **Advanced RAG** — rewrites the query for clinical precision and synthesises a comprehensive structured response.

**Strengths:** Combines the best of all strategies for the highest quality output.
**Weaknesses:** Highest latency and cost — multiple full strategy runs in sequence.

**Best for:** Clinical and high-stakes scenarios where answer quality justifies the cost.

---

## Comparison Summary

| Strategy | Extra LLM Calls | Key Mechanism | Best Strength | Main Trade-off |
|---|---|---|---|---|
| **Naive RAG** | 0 | Direct retrieve + generate | Simplicity, speed | No quality control |
| **Advanced RAG** | N+1 (re-rank) | Query rewrite + re-rank | Better retrieval precision | Higher latency + cost |
| **Self-RAG** | Up to 4 | Reflection tokens | Faithful, self-audited answers | Most expensive single strategy |
| **Corrective RAG** | 1 (evaluator) | Quality scoring + correction | Resilient to bad retrieval | Threshold tuning |
| **Fusion RAG** | 1 (sub-queries) | Multi-query + RRF | High recall, multi-faceted | 3× retrieval cost |
| **Speculative RAG** | N (drafts) | Draft → Verify | Answer diversity + quality gate | N+1 calls |
| **Multi RAG Pipeline** | ~10–15 | 4-stage chained pipeline | Highest overall quality | Highest latency + cost |

---

## How the Vector Store Works

Documents are encoded into dense vectors using `sentence-transformers/all-MiniLM-L6-v2`. At query time, cosine similarity (via normalised dot product) selects the top-k most relevant chunks. In production, replace this with a dedicated vector database such as **Pinecone**, **Weaviate**, **Qdrant**, or **FAISS**.

---

## Extending the App

| Goal | How |
|---|---|
| Change the LLM | Update `model="gpt-4o-mini"` in `llm()` to any OpenAI model |
| Add web search to Corrective RAG | Replace the distillation fallback in `corrective_rag()` with Tavily or SerpAPI |
| Parallelise Speculative RAG drafts | Use `concurrent.futures.ThreadPoolExecutor` for the 3 draft calls |
| Add a new RAG strategy | Implement `my_rag(query, store, strict=False) -> dict` and register it in `RAG_FUNCTIONS` |
