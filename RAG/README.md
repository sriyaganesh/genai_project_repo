# RAG Types — Learning Repository

A hands-on exploration of Retrieval-Augmented Generation (RAG) patterns. This repo contains four artefacts:

1. **`rag_types_demo.py`** — A standalone Python script that implements and compares six RAG strategies against a shared in-memory corpus.
2. **`medical_rag_assistant.py`** — An interactive Streamlit application that applies all seven RAG strategies (including a multi-stage pipeline) to a medical Q&A use case, with support for uploading your own documents.
3. **`rag_explorer.py`** — An interactive Streamlit application that runs four retrieval strategies (Self-RAG, Corrective RAG, Fusion RAG, BM25 + ReRank) side-by-side on the *same* query and corpus, exposing each strategy's internal pipeline trace for direct comparison. Domain-agnostic — works over the built-in RAG/IR demo corpus or any uploaded document.
4. **`veg_diet_planner.py`** — An interactive Streamlit chatbot that plans a pure-vegetarian, weight-loss diet around the user's wake-up time, using a self-contained BM25 retriever over a curated recipe corpus to ground its suggestions.

---

## Project Structure

```
RAG/
├── rag_types_demo.py          # Standalone RAG implementations (console output)
├── medical_rag_assistant.py   # Streamlit medical Q&A app with document upload
├── rag_explorer.py            # Streamlit app comparing 4 strategies side-by-side
├── veg_diet_planner.py        # Streamlit pure-veg diet planner chatbot (BM25 retrieval)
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

### 3c. Run the RAG Explorer

```bash
streamlit run rag_explorer.py
```

### 3d. Run the Veg Diet Planner

```bash
streamlit run veg_diet_planner.py
```

> Works without an `OPENAI_API_KEY` too — falls back to templated (non-LLM) responses built directly from the retrieved recipes.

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
| `rank-bm25` | Lexical BM25 (Okapi) scoring for `rag_explorer.py`'s BM25 + ReRank strategy |

> `sentence-transformers`, `faiss-cpu`, `rank-bm25`, `PyPDF2`, and `python-docx` are optional. Both Streamlit apps fall back gracefully if any are not installed — `rag_explorer.py` uses a self-contained BM25 implementation and a dense-similarity proxy for the cross-encoder re-ranker when `rank-bm25` / `sentence-transformers` are missing, and reports which mode is active in its sidebar.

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

## RAG Explorer — Streamlit App

### Overview

A side-by-side comparison tool: instead of picking one strategy for production use (as the Medical Assistant does), this app runs the **same query against the same corpus** through four different retrieval strategies and shows exactly how each one differs internally. It's domain-agnostic — the built-in corpus covers RAG/IR concepts, but uploading any document (PDF, Word, text, markdown, code, …) replaces it.

Three tabs:

| Tab | Purpose |
|---|---|
| 🧪 **Playground** | Run one strategy at a time and inspect its full internal trace (reflection tokens, quality scores, sub-queries, re-rank scores, …) plus latency / LLM-call / chunk-count metrics. |
| ⚖️ **Compare** | Run several strategies on one query simultaneously; see a live metrics table and answers rendered side-by-side in columns. |
| 📚 **Explanation** | Static reference docs for each strategy — how it works, strengths, trade-offs, and when to pick it. |

### Strategies

Unlike the Medical Assistant's seven strategies, RAG Explorer focuses on four **retrieval-strategy** variants — all are "post-retrieval" patterns that differ in *how* they retrieve and *how much* they verify before answering:

| Strategy | Retrieval | Extra LLM Calls | Relative Cost | Best For |
|---|---|---|---|---|
| 🤔 **Self-RAG** | Dense (conditional) | 3–4 reflection calls | High | Mixed queries — some need retrieval, some don't; reducing hallucination |
| 🔧 **Corrective RAG** | Dense + fallback | 1 grade (+1 if correcting) | Medium | Sparse/noisy knowledge bases where retrieval sometimes fails |
| 🔀 **Fusion RAG** | Dense × N sub-queries | 1 sub-query generation | Medium | Ambiguous/broad questions where one phrasing misses documents |
| 🎯 **BM25 + ReRank** | Lexical + re-rank | 0 (uses re-ranker model) | Low (LLM) / Medium (rerank) | Keyword-heavy domains — code, IDs, legal text, product names |

Self-RAG, Corrective RAG, and Fusion RAG follow the same mechanics described under [RAG Types](#rag-types) above (§3–5). **BM25 + ReRank** is new to this app:

#### BM25 + ReRank

**What it is:** Cheap, high-recall *lexical* retrieval (BM25/Okapi) followed by an expensive, high-precision *cross-encoder* re-ranker applied only to the shortlist — no LLM calls are needed for retrieval itself.

**Pipeline:**
```
Query → BM25 (top-8 lexical candidates) → Cross-Encoder Re-rank → Top-3 → LLM → Answer
```

**Execution Steps:**
1. Tokenize the query and score every corpus chunk with BM25 (term-frequency / inverse-document-frequency); take the top 8 candidates.
2. A cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`) jointly encodes `(query, passage)` pairs for a precise relevance score — falls back to dense cosine similarity if `sentence-transformers` isn't installed.
3. Keep the top 3 re-ranked passages as context.
4. Generate the final answer from that context.

**Strengths:** Nails exact keyword/rare-term/ID matches that embeddings blur; cross-encoder re-rank sharply improves precision; cheapest strategy to run (no retrieval-time LLM calls).
**Weaknesses:** BM25 alone misses synonyms and paraphrases (no semantic understanding); the cross-encoder adds its own inference latency.

**Best for:** Keyword-heavy domains (code, legal, product SKUs, medical codes), or as a strong, LLM-cheap retrieval baseline. Pair with dense search for *hybrid* retrieval to also catch synonyms.

### Document Upload & Chunking

Uploading one or more files in the sidebar (any file type — PDF and `.docx` get dedicated extractors via `PyPDF2` / `python-docx`, everything else is decoded as best-effort text) replaces the built-in demo corpus. Extracted text is split into overlapping 200-word chunks (40-word overlap) via `chunk_text()`, then indexed for both dense (embedding) and lexical (BM25) search. Multiple uploaded files are merged into a single corpus.

### Environment Status

The sidebar reports which optional components are active versus running on a fallback:

- **OpenAI key** — required to run any strategy (the Explanation tab works without one).
- **Embeddings** — real `sentence-transformers` model vs. a deterministic pseudo-embedding fallback.
- **Re-ranker** — real cross-encoder vs. dense-similarity proxy.
- **BM25** — real `rank_bm25` library vs. a self-contained Okapi BM25 implementation.

This lets the app run end-to-end even with a minimal `pip install`, while making it clear which results are using approximations.

---

## Veg Diet Planner — Streamlit App

### Overview

A pure-vegetarian diet-planning chatbot tuned for **late risers who want to lose weight**. Unlike the other two apps, it isn't a strategy comparison tool — it's a self-contained, retrieval-grounded assistant built around one focused use case, and it runs fully offline (no OpenAI key required) by falling back to templated, retrieval-only responses.

### Features

- **Wake-time-aware meal schedule** — `get_meal_slots()` builds a compressed eating window (intermittent-fasting style) from the user's wake-up time: a late riser gets a Brunch + Light Dinner schedule instead of a 5-meal early-riser plan.
- **Pure-veg recipe retrieval** — `BM25Lite`, a from-scratch Okapi BM25 implementation (no external dependency), indexes a curated ~40-recipe corpus (breakfast/lunch/snack/dinner/drink, tagged by cuisine, macros, and dietary tags) and ranks matches for free-text queries.
- **"Cook from what I have at home"** — `pantry_overlap()` scores recipes by the fraction of ingredients already in the user's declared pantry and lists what's missing.
- **Weekly plan + grocery list** — `build_weekly_plan()` generates a 7-day plan avoiding repeats where possible; `build_grocery_list()` consolidates and categorizes the week's ingredients (excluding what's already on hand) into a downloadable `.txt`.
- **Feedback-based personalization** — 👍/👎 on any recipe card persists to `veg_diet_feedback.json`; liked tags are boosted and disliked recipes/ingredients are excluded in future suggestions (`record_feedback`, `liked_tags_from_feedback`, `excluded`).
- **Calorie targets with a safety cap** — `compute_targets()` derives BMR (Mifflin-St Jeor) and TDEE from age/sex/height/weight/activity level, then caps the daily deficit at ~1000 kcal (≈0.9 kg/week) regardless of how aggressive a weight-loss goal the user requests, explaining the math and warning when a request was capped.
- **Chat interface** — a `st.chat_input`-driven UI with lightweight keyword-based intent detection (`detect_intent`) routes each message to a daily-plan, pantry, recipe-search, weekly-summary, or feedback handler.

### App Layout

Three sections via a segmented control (not `st.tabs`, so `st.chat_input` can stay pinned to the bottom of the page):

| Section | Purpose |
|---|---|
| 💬 **Chat** | Conversational interface — ask for today's plan, a recipe, or "what can I make with X". |
| 🍳 **Recipe Finder** | Search/filter the recipe corpus by keyword, meal type, and max prep time; optionally prioritize pantry matches. |
| 📅 **Weekly Plan & Grocery List** | Generate a 7-day plan and a consolidated, categorized grocery list with a `.txt` download. |

The sidebar collects wake-up time, age/gender/height/weight, activity level, target weekly weight loss, pantry items, dislikes, and allergies — these feed both the calorie-target math and every retrieval/filtering step.

### With vs. Without an OpenAI Key

| Mode | Behaviour |
|---|---|
| **Key present** | Free-text recipe questions are answered by the LLM, constrained to only the BM25-retrieved recipes (never suggesting egg, meat, or fish). |
| **Key absent** | Falls back to templated responses built directly from the retrieved recipe data — the app remains fully functional, just less conversational. |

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
