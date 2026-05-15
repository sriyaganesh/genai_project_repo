"""
Medical RAG Assistant — Streamlit Application
Supports Naive, Advanced, Self, Corrective, Fusion, and Speculative RAG
Document ingestion: PDF, DOCX, TXT
"""

import os
import re
import io
import json
import numpy as np
from dataclasses import dataclass, field
from typing import Optional
import streamlit as st
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# ── Optional library availability ──────────────────────────────────────────────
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

try:
    from sentence_transformers import SentenceTransformer

    @st.cache_resource(show_spinner=False)
    def _load_embed_model():
        return SentenceTransformer("all-MiniLM-L6-v2")

    def embed(texts: list[str]) -> np.ndarray:
        return _load_embed_model().encode(texts, normalize_embeddings=True)

except ImportError:
    def embed(texts: list[str]) -> np.ndarray:
        rng = np.random.default_rng(hash(tuple(texts[:3])) % (2**31))
        return rng.random((len(texts), 64)).astype("float32")


# ── LLM client ─────────────────────────────────────────────────────────────────
@st.cache_resource(show_spinner=False)
def _get_client():
    return OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))


MEDICAL_SYSTEM = (
    "You are a knowledgeable medical assistant. Provide accurate, evidence-based "
    "medical information. Always clarify that your response is for informational "
    "purposes only and that the user should consult a qualified healthcare professional "
    "for personal medical decisions."
)

_DOC_PRIORITY_PREFIX = (
    "An uploaded document has been provided as context. "
    "FIRST PRIORITY: Answer using ONLY the document context supplied in this prompt. "
    "FALLBACK: If the document context does not contain enough information, "
    "use your general medical knowledge and begin your entire response with exactly: "
    "[GENERAL KNOWLEDGE] \n\n"
)

_FALLBACK_TAG = "[GENERAL KNOWLEDGE]"


def llm(prompt: str, max_tokens: int = 600, strict: bool = False) -> str:
    full_prompt = (_DOC_PRIORITY_PREFIX + prompt) if strict else prompt
    resp = _get_client().chat.completions.create(
        model="gpt-4o-mini",
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": MEDICAL_SYSTEM},
            {"role": "user", "content": full_prompt},
        ],
    )
    return resp.choices[0].message.content.strip()


# ── Vector store ───────────────────────────────────────────────────────────────
@dataclass
class VectorStore:
    docs: list[str] = field(default_factory=list)
    _vecs: Optional[np.ndarray] = field(default=None, repr=False)

    def build(self, docs: list[str]) -> "VectorStore":
        self.docs = docs
        self._vecs = embed(docs)
        return self

    def search(self, query: str, k: int = 4) -> list[str]:
        if not self.docs:
            return []
        q = embed([query])
        scores = (self._vecs @ q.T).flatten()
        idxs = np.argsort(scores)[::-1][:k]
        return [self.docs[i] for i in idxs]


# ── Built-in medical knowledge base ────────────────────────────────────────────
MEDICAL_CORPUS = [
    "Hypertension (high blood pressure) is persistently elevated blood pressure ≥130/80 mmHg. "
    "Treatment includes lifestyle changes, ACE inhibitors, beta-blockers, and diuretics.",
    "Type 2 diabetes mellitus is characterised by insulin resistance and relative insulin deficiency. "
    "Risk factors: obesity, sedentary lifestyle, family history. Managed with metformin, diet, exercise.",
    "Antibiotics treat bacterial infections by killing or inhibiting bacteria. They are ineffective "
    "against viral infections like the common cold, flu, or COVID-19.",
    "COVID-19 is caused by SARS-CoV-2. Symptoms: fever, cough, fatigue, loss of taste/smell. "
    "mRNA vaccines (Pfizer, Moderna) and protein-subunit vaccines significantly reduce severe illness.",
    "Asthma is a chronic inflammatory airway disease causing recurrent wheezing, breathlessness, "
    "and coughing. Managed with short-acting beta-agonists (salbutamol) and inhaled corticosteroids.",
    "LDL cholesterol >130 mg/dL increases cardiovascular risk. Statins (atorvastatin, rosuvastatin) "
    "reduce LDL and are first-line therapy alongside dietary modifications.",
    "BMI (body mass index): normal 18.5–24.9; overweight 25–29.9; obese ≥30. "
    "Obesity is linked to diabetes, hypertension, sleep apnea, and certain cancers.",
    "Paracetamol (acetaminophen) relieves mild-to-moderate pain and fever. Max dose: 4 g/day. "
    "Overdose causes severe hepatotoxicity; N-acetylcysteine is the antidote.",
    "Depression is a mood disorder causing persistent sadness, anhedonia, and fatigue. "
    "First-line treatments: SSRIs (fluoxetine, sertraline) and cognitive behavioural therapy (CBT).",
    "Regular aerobic exercise (150 min/week moderate intensity) reduces risk of cardiovascular "
    "disease, type 2 diabetes, certain cancers, and improves mental health outcomes.",
    "Stroke: ischaemic (87%) or haemorrhagic (13%). FAST signs: Face drooping, Arm weakness, "
    "Speech difficulty, Time to call emergency. tPA within 4.5 hours for ischaemic stroke.",
    "Pneumonia is a lung infection caused by bacteria (S. pneumoniae), viruses (influenza), or fungi. "
    "Symptoms: cough, fever, dyspnoea. Bacterial pneumonia treated with amoxicillin or azithromycin.",
    "Hypothyroidism occurs when the thyroid gland produces insufficient thyroid hormone. "
    "Symptoms: fatigue, weight gain, cold intolerance. Treated with levothyroxine.",
    "Migraine is a recurrent headache disorder often with unilateral throbbing pain, nausea, "
    "photophobia. Acute treatment: triptans (sumatriptan); prevention: topiramate, propranolol.",
    "Osteoporosis is low bone density increasing fracture risk, especially in post-menopausal women. "
    "Diagnosed with DEXA scan. Treated with bisphosphonates, calcium, and vitamin D.",
    "Anemia: low haemoglobin — iron deficiency (most common), B12/folate deficiency, haemolytic. "
    "Symptoms: fatigue, pallor, dyspnoea. Treated based on underlying cause.",
    "Allergic rhinitis is IgE-mediated inflammation of the nasal mucosa triggered by allergens. "
    "Treated with intranasal corticosteroids, antihistamines (loratadine, cetirizine).",
    "COPD (chronic obstructive pulmonary disease) is progressive airflow limitation, mainly from "
    "smoking. Managed with bronchodilators (tiotropium, salmeterol), smoking cessation, pulm rehab.",
    "Heart failure occurs when the heart cannot pump sufficient blood. EF <40% = HFrEF. "
    "Treatments: ACE inhibitors, beta-blockers, diuretics, SGLT2 inhibitors.",
    "Vaccinations train the immune system against pathogens. MMR protects against measles, "
    "mumps, rubella. Childhood schedule: DTaP, Hib, IPV, PCV13, varicella, hepatitis B.",
]


# ── Document text extraction ────────────────────────────────────────────────────
def _extract_pdf(data: bytes) -> str:
    if not _PDF:
        return ""
    reader = PyPDF2.PdfReader(io.BytesIO(data))
    return "\n".join(p.extract_text() or "" for p in reader.pages)


def _extract_docx(data: bytes) -> str:
    if not _DOCX:
        return ""
    doc = DocxDocument(io.BytesIO(data))
    return "\n".join(para.text for para in doc.paragraphs if para.text.strip())


def extract_text(uploaded_file) -> str:
    data = uploaded_file.read()
    name = uploaded_file.name.lower()
    if name.endswith(".pdf"):
        return _extract_pdf(data)
    if name.endswith(".docx"):
        return _extract_docx(data)
    return data.decode("utf-8", errors="ignore")


def chunk_text(text: str, size: int = 250, overlap: int = 40) -> list[str]:
    words = text.split()
    chunks, i = [], 0
    while i < len(words):
        chunks.append(" ".join(words[i : i + size]))
        i += size - overlap
    return [c for c in chunks if len(c.strip()) > 30]


# ── RAG strategy implementations ───────────────────────────────────────────────
def naive_rag(query: str, store: VectorStore, strict: bool = False) -> dict:
    docs = store.search(query, k=3)
    context = "\n".join(f"- {d}" for d in docs)
    answer = llm(
        f"Answer the medical question using only the context below.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}",
        strict=strict,
    )
    return {"retrieved": docs, "answer": answer}


def advanced_rag(query: str, store: VectorStore, strict: bool = False) -> dict:
    rewritten = llm(
        f"Rewrite this medical search query to be more specific and keyword-rich "
        f"for a vector database lookup. Return only the rewritten query.\n\nQuery: {query}"
    )
    docs = store.search(rewritten, k=5)
    scored = []
    for doc in docs:
        score_txt = llm(
            f"Rate the relevance of this passage to the medical question on a scale "
            f"1-10. Reply with a single integer only.\n\nQuestion: {query}\nPassage: {doc}",
            max_tokens=10,
        )
        try:
            score = int(re.search(r"\d+", score_txt).group())
        except Exception:
            score = 5
        scored.append((score, doc))
    top_docs = [d for _, d in sorted(scored, reverse=True)[:3]]
    scores_map = {d: s for s, d in scored}
    context = "\n".join(f"- {d}" for d in top_docs)
    answer = llm(
        f"Answer the medical question using only the context below.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}",
        strict=strict,
    )
    return {
        "rewritten_query": rewritten,
        "scored_docs": [(scores_map.get(d, 5), d) for d in top_docs],
        "retrieved": top_docs,
        "answer": answer,
    }


def self_rag(query: str, store: VectorStore, strict: bool = False) -> dict:
    # In strict (document) mode always retrieve — parametric fallback is forbidden
    if strict:
        retrieve_decision = "YES"
        should_retrieve = True
    else:
        retrieve_decision = llm(
            f"Should external medical documents be retrieved to answer this? "
            f"Reply YES or NO only.\n\nQuestion: {query}",
            max_tokens=5,
        )
        should_retrieve = "yes" in retrieve_decision.lower()

    docs, is_relevant, is_supported = [], "N/A", "N/A"
    if should_retrieve:
        docs = store.search(query, k=3)
        context = "\n".join(f"- {d}" for d in docs)
        is_relevant = llm(
            f"Are these passages medically relevant to the question? Reply YES or NO.\n\n"
            f"Question: {query}\nPassages:\n{context}",
            max_tokens=5,
        )
        draft = llm(
            f"Answer using only the medical context.\n\nContext:\n{context}\n\nQuestion: {query}",
            strict=strict,
        )
        is_supported = llm(
            f"Is the answer fully supported by the context? Reply YES or NO.\n\n"
            f"Context:\n{context}\nAnswer: {draft}",
            max_tokens=5,
        )
    else:
        draft = llm(query)
    is_useful = llm(
        f"Is this medical answer useful and complete? Reply YES or NO.\n\nAnswer: {draft}",
        max_tokens=5,
    )
    return {
        "retrieve_decision": retrieve_decision.strip(),
        "is_relevant": is_relevant.strip(),
        "is_supported": is_supported.strip(),
        "is_useful": is_useful.strip(),
        "retrieved": docs,
        "answer": draft,
    }


def corrective_rag(query: str, store: VectorStore, strict: bool = False) -> dict:
    docs = store.search(query, k=3)
    context = "\n".join(f"- {d}" for d in docs)
    eval_txt = llm(
        f"Rate the overall quality/relevance of these passages for answering the medical "
        f"question (1 = useless, 10 = perfect). Reply with a single integer only.\n\n"
        f"Question: {query}\nPassages:\n{context}",
        max_tokens=5,
    )
    try:
        quality = int(re.search(r"\d+", eval_txt).group())
    except Exception:
        quality = 5
    correction_applied = False
    correction_note = ""
    if quality < 6 and not strict:
        # In non-strict mode supplement with LLM knowledge distillation
        correction_applied = True
        correction_note = (
            "Low retrieval quality detected. Applied corrective action: "
            "LLM knowledge distillation used to supplement context."
        )
        distilled = llm(
            f"Retrieved passages were low quality for this medical question. "
            f"Provide 3 concise evidence-based medical facts relevant to: {query}"
        )
        context = distilled + "\n\n" + context
    elif quality < 6 and strict:
        # In strict mode, do NOT inject external knowledge — use document passages as-is
        correction_note = (
            "Low retrieval quality from document. Answering from available document passages only."
        )
    answer = llm(
        f"Answer the medical question using only the context below.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}",
        strict=strict,
    )
    return {
        "retrieval_quality_score": quality,
        "correction_applied": correction_applied,
        "correction_note": correction_note,
        "retrieved": docs,
        "answer": answer,
    }


def _rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0) + 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


def fusion_rag(query: str, store: VectorStore, strict: bool = False) -> dict:
    sub_q_txt = llm(
        f"Generate 3 different medical search queries covering all aspects of "
        f"the question. Return a JSON array of strings only.\n\nQuestion: {query}"
    )
    try:
        sub_queries = json.loads(re.search(r"\[.*\]", sub_q_txt, re.S).group())
    except Exception:
        sub_queries = [query, f"symptoms of {query}", f"treatment options for {query}"]
    rankings = [store.search(sq, k=5) for sq in sub_queries]
    fused_docs = _rrf(rankings)[:4]
    context = "\n".join(f"- {d}" for d in fused_docs)
    answer = llm(
        f"Answer the medical question using only the context below.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}",
        strict=strict,
    )
    return {"sub_queries": sub_queries, "retrieved": fused_docs, "answer": answer}


def speculative_rag(query: str, store: VectorStore, strict: bool = False) -> dict:
    docs = store.search(query, k=3)
    context = "\n".join(f"- {d}" for d in docs)
    drafts = []
    for i in range(3):
        draft = llm(
            f"Provide a concise medical answer (2-3 sentences) to the question "
            f"using the context. Variation {i + 1}.\n\n"
            f"Context:\n{context}\n\nQuestion: {query}",
            max_tokens=200,
            strict=strict,
        )
        drafts.append(draft)
    numbered = "\n".join(f"[{i + 1}] {d}" for i, d in enumerate(drafts))
    verdict = llm(
        f"As a medical verifier, select the most accurate and complete answer. "
        f"Reply with ONLY the number (1, 2, or 3).\n\n"
        f"Question: {query}\n\nCandidates:\n{numbered}",
        max_tokens=5,
    )
    try:
        best_idx = int(re.search(r"\d", verdict).group()) - 1
        best_idx = max(0, min(best_idx, 2))
    except Exception:
        best_idx = 0
    return {
        "retrieved": docs,
        "drafts": drafts,
        "verifier_choice": best_idx + 1,
        "answer": drafts[best_idx],
    }


def multi_rag_pipeline(query: str, store: VectorStore, strict: bool = False) -> dict:
    """Sequential pipeline: Speculative → Fusion → Self-RAG reflection → Advanced structured answer."""
    # Step 1: Speculative RAG — topic identification + initial drafts
    spec = speculative_rag(query, store, strict=strict)

    # Step 2: Fusion RAG — multi-query retrieval for enriched context
    fusion = fusion_rag(query, store, strict=strict)
    enriched_docs = fusion["retrieved"]
    context = "\n".join(f"- {d}" for d in enriched_docs)

    # Step 3: Self-RAG reflection — validate grounding
    is_supported = llm(
        f"Is this answer well-supported by the medical context? Reply YES or NO only.\n\n"
        f"Context:\n{context}\nAnswer: {spec['answer']}",
        max_tokens=5,
    )

    # Step 4: Advanced RAG — structured clinical synthesis
    rewritten = llm(
        f"Rewrite this medical query to be clinically precise for a final synthesis. "
        f"Return only the rewritten query.\n\nQuery: {query}"
    )
    final_context = f"Initial finding:\n{spec['answer']}\n\nRetrieved context:\n{context}"
    final_answer = llm(
        f"As a medical expert, synthesize a comprehensive, structured clinical response. "
        f"Include: key findings, clinical significance, and practical guidance.\n\n"
        f"Context:\n{final_context}\n\nQuestion: {query}",
        strict=strict,
    )
    return {
        "speculative_answer": spec["answer"],
        "sub_queries": fusion.get("sub_queries", []),
        "rewritten_query": rewritten,
        "self_rag_supported": is_supported.strip(),
        "retrieved": enriched_docs,
        "answer": final_answer,
    }


RAG_FUNCTIONS = {
    "Naive RAG": naive_rag,
    "Advanced RAG": advanced_rag,
    "Self-RAG": self_rag,
    "Corrective RAG": corrective_rag,
    "Fusion RAG": fusion_rag,
    "Speculative RAG": speculative_rag,
    "Multi RAG Pipeline": multi_rag_pipeline,
}

# ── Strategy guide definitions ─────────────────────────────────────────────────
STRATEGY_GUIDE = {
    "Naive RAG": {
        "icon": "⚡",
        "color": "#0066cc",
        "tagline": "Direct retrieve-then-generate pipeline",
        "steps": [
            ("Receive Query", "Accept the user's medical question"),
            ("Embed Query", "Convert query to a dense vector via sentence embeddings"),
            ("Vector Search", "Find top-3 semantically similar chunks from knowledge base"),
            ("Build Context", "Concatenate retrieved passages into a context block"),
            ("LLM Generation", "Send context + query to the LLM for answer generation"),
            ("Return Answer", "Deliver the generated answer to the user"),
        ],
    },
    "Advanced RAG": {
        "icon": "🔬",
        "color": "#7b2d8b",
        "tagline": "Query rewriting + LLM-based re-ranking",
        "steps": [
            ("Receive Query", "Accept the user's medical question"),
            ("Query Rewriting", "LLM rewrites the query for improved retrieval specificity"),
            ("Embed Rewritten Query", "Encode the improved query into vector space"),
            ("Retrieve Top-5 Docs", "Fetch top-5 candidates using the rewritten query"),
            ("LLM Re-ranking", "LLM scores each document's relevance on a 1-10 scale"),
            ("Select Top-3 Docs", "Keep only the 3 highest-scoring documents"),
            ("LLM Generation", "Synthesize a precise answer from the re-ranked context"),
        ],
    },
    "Self-RAG": {
        "icon": "🤔",
        "color": "#cc6600",
        "tagline": "Model self-reflects on retrieval need and output quality",
        "steps": [
            ("Receive Query", "Accept the user's medical question"),
            ("[Retrieve] Token", "LLM decides: is external retrieval needed? (YES/NO)"),
            ("Conditional Retrieve", "If YES: fetch top-3 docs; if NO: answer from parameters"),
            ("[IsRel] Token", "Evaluate: are the retrieved passages relevant? (YES/NO)"),
            ("Draft Answer", "Generate a candidate answer from the retrieved context"),
            ("[IsSup] Token", "Check: is the answer supported by the context? (YES/NO)"),
            ("[IsUse] Token", "Final quality gate: is the answer useful and complete?"),
            ("Return Answer", "Deliver the self-critiqued, validated answer"),
        ],
    },
    "Corrective RAG": {
        "icon": "🔧",
        "color": "#cc0000",
        "tagline": "Auto-corrects when retrieval quality falls below threshold",
        "steps": [
            ("Receive Query", "Accept the user's medical question"),
            ("Initial Retrieval", "Fetch top-3 candidate documents from the store"),
            ("Quality Evaluation", "LLM scores retrieval quality (1-10 scale)"),
            ("Threshold Check", "Score ≥ 6: proceed as-is; Score < 6: trigger correction"),
            ("Corrective Action", "LLM distils 3 evidence-based medical facts to fill gaps"),
            ("Merge Context", "Combine distilled facts with original retrieved passages"),
            ("LLM Generation", "Synthesise a corrected, high-quality medical answer"),
        ],
    },
    "Fusion RAG": {
        "icon": "🔀",
        "color": "#006633",
        "tagline": "Multi-query retrieval fused via Reciprocal Rank Fusion",
        "steps": [
            ("Receive Query", "Accept the user's medical question"),
            ("Generate Sub-queries", "LLM creates 3 diverse medical search query variants"),
            ("Parallel Retrieval", "Execute independent vector search for each sub-query"),
            ("Reciprocal Rank Fusion", "Merge rankings: score = Σ 1/(60 + rank) per document"),
            ("Select Top-4 Fused Docs", "Take the 4 highest-scoring documents by fused score"),
            ("Build Context", "Combine the fused, diverse documents as context"),
            ("LLM Generation", "Produce a comprehensive, multi-faceted medical answer"),
        ],
    },
    "Speculative RAG": {
        "icon": "🎯",
        "color": "#994400",
        "tagline": "Draft multiple answers, then verify and select the best",
        "steps": [
            ("Receive Query", "Accept the user's medical question"),
            ("Retrieve Context", "Fetch top-3 relevant documents from the knowledge base"),
            ("Draft Phase (×3)", "Generate 3 diverse candidate answers with varied prompting"),
            ("Verify Phase", "Verifier LLM evaluates all drafts for accuracy & completeness"),
            ("Select Best Draft", "Verifier selects the most medically accurate candidate"),
            ("Return Answer", "Deliver the verified, highest-quality answer to the user"),
        ],
    },
    "Multi RAG Pipeline": {
        "icon": "🔗",
        "color": "#6d28d9",
        "tagline": "Sequential 4-stage pipeline for clinical-grade answers",
        "steps": [
            ("Speculative RAG", "Identify topic, generate 3 drafts, pick the best"),
            ("Fusion RAG", "Multi-query retrieval with Reciprocal Rank Fusion"),
            ("Self-RAG Reflection", "Validate grounding of the enriched context"),
            ("Advanced RAG Synthesis", "Produce a structured clinical response"),
        ],
    },
}


# ── RAG execution guide (sidebar content) ─────────────────────────────────────
RAG_EXPLANATIONS = {
    "Naive RAG": [
        "Step 1: Receive the medical question",
        "Step 2: Embed query into vector space",
        "Step 3: Retrieve top-k similar document chunks",
        "Step 4: Build context from retrieved passages",
        "Step 5: Generate answer using LLM",
    ],
    "Advanced RAG": [
        "Step 1: Retrieve documents",
        "Step 2: Provide context to LLM",
        "Step 3: Generate structured medical response",
        "Step 4: Rewrite query for improved retrieval",
        "Step 5: Re-rank documents by LLM relevance score",
    ],
    "Self-RAG": [
        "Step 1: Retrieve relevant documents",
        "Step 2: Provide context to LLM",
        "Step 3: LLM generates grounded answer",
        "Step 4: Reflect on retrieval need [Retrieve] token",
        "Step 5: Validate answer quality [IsUse] token",
    ],
    "Corrective RAG": [
        "Step 1: Retrieve documents",
        "Step 2: Generate initial answer",
        "Step 3: Evaluate retrieval quality (1–10)",
        "Step 4: Apply correction if quality < threshold",
        "Step 5: Improve answer using corrected context",
    ],
    "Fusion RAG": [
        "Step 1: Generate multiple search queries",
        "Step 2: Retrieve documents for each query",
        "Step 3: Merge all retrieved results",
        "Step 4: Build enriched context",
        "Step 5: Generate comprehensive answer",
    ],
    "Speculative RAG": [
        "Step 1: Identify topic of the question",
        "Step 2: Predict possible knowledge area",
        "Step 3: Guide retrieval using topic",
        "Step 4: Generate 3 draft candidate answers",
        "Step 5: Verifier LLM selects the best draft",
    ],
    "Multi RAG Pipeline": [
        "Step 1: Speculative RAG → identify topic",
        "Step 2: Fusion RAG → multi query retrieval",
        "Step 3: Self RAG → generate answer",
        "Step 4: Advanced RAG → structured clinical response",
    ],
}


# ── Helper: render execution details ─────────────────────────────────────────
def _token_badge(label: str, value: str) -> str:
    val = value.strip().upper()
    color = "#28a745" if "YES" in val else "#dc3545" if "NO" in val else "#6c757d"
    return (
        f'<span style="background:{color};color:white;padding:2px 10px;'
        f'border-radius:12px;font-size:12px;font-weight:600;margin-right:6px;">'
        f'{label}: {val}</span>'
    )


def _step_row(text: str, color: str) -> str:
    """Render a single step row (badge + description) as HTML."""
    parts = text.split(":", 1)
    badge = parts[0].strip()
    desc = parts[1].strip() if len(parts) > 1 else ""
    return (
        f'<div style="display:flex;align-items:flex-start;gap:10px;margin-bottom:10px;">'
        f'<div style="background:{color};color:#fff;border-radius:6px;padding:3px 10px;'
        f'font-size:11px;font-weight:700;white-space:nowrap;min-width:54px;text-align:center;'
        f'margin-top:2px;">{badge}</div>'
        f'<div style="color:#e2e8f0;font-size:13px;line-height:1.55;">{desc}</div>'
        f'</div>'
    )


def render_rag_guide():
    """Render the full RAG execution guide in the sidebar (all strategies, selected one expanded)."""
    current = st.session_state.get("rag_type", "Naive RAG")

    st.markdown(
        '<div style="background:#0a1f38;border-radius:10px;padding:14px 16px;margin-bottom:14px;">'
        '<div style="font-size:17px;font-weight:700;color:#ffffff;letter-spacing:0.3px;">'
        '📖 RAG Strategy Execution Guide</div>'
        '<div style="font-size:11px;color:#94a3b8;margin-top:4px;">'
        'Select a strategy in the main panel to highlight its steps.</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    for strategy, steps in RAG_EXPLANATIONS.items():
        meta = STRATEGY_GUIDE.get(strategy, {})
        color = meta.get("color", "#0066cc")
        icon = meta.get("icon", "📋")
        is_current = strategy == current

        header_html = f"{icon}  {strategy}"
        with st.expander(header_html, expanded=is_current):
            if is_current:
                tagline = meta.get("tagline", "")
                st.markdown(
                    f'<div style="background:{color};color:#fff;border-radius:8px;'
                    f'padding:8px 12px;margin-bottom:12px;font-size:12px;">'
                    f'<b>Active strategy</b> — {tagline}</div>',
                    unsafe_allow_html=True,
                )
            rows_html = "".join(_step_row(s, color) for s in steps)
            # wrap with a connector line on the left
            st.markdown(
                f'<div style="border-left:2px solid {color}55;padding-left:8px;margin-left:4px;">'
                f'{rows_html}</div>',
                unsafe_allow_html=True,
            )


def render_execution_details(result: dict, rag_type: str):
    color = STRATEGY_GUIDE.get(rag_type, {}).get("color", "#0066cc")

    def code_pill(text: str) -> str:
        return (
            f'<code style="background:#dbeafe;color:#1e3a5c;padding:2px 8px;'
            f'border-radius:4px;font-size:12px;">{text}</code>'
        )

    if rag_type == "Advanced RAG":
        st.markdown(
            f'<p style="color:#1e293b;margin-bottom:8px;"><b>Rewritten Query:</b> '
            f'{code_pill(result.get("rewritten_query", ""))}</p>',
            unsafe_allow_html=True,
        )
        st.markdown('<p style="color:#1e293b;font-weight:600;margin-bottom:6px;">Re-ranked Documents:</p>', unsafe_allow_html=True)
        for score, doc in result.get("scored_docs", []):
            bar = "█" * score + "░" * (10 - score)
            st.markdown(
                f'<div style="color:#1e293b;margin-bottom:6px;">'
                f'<b style="color:{color};">{score}/10</b> '
                f'<code style="background:#f0f4ff;color:#1e3a5c;font-size:11px;">{bar}</code>'
                f' — {doc[:120]}…</div>',
                unsafe_allow_html=True,
            )

    elif rag_type == "Self-RAG":
        tokens_html = (
            _token_badge("[Retrieve]", result.get("retrieve_decision", ""))
            + _token_badge("[IsRel]", result.get("is_relevant", ""))
            + _token_badge("[IsSup]", result.get("is_supported", ""))
            + _token_badge("[IsUse]", result.get("is_useful", ""))
        )
        st.markdown('<p style="color:#1e293b;font-weight:600;">Reflection Tokens:</p>', unsafe_allow_html=True)
        st.markdown(f'<div style="margin-bottom:10px;">{tokens_html}</div>', unsafe_allow_html=True)

    elif rag_type == "Corrective RAG":
        score = result.get("retrieval_quality_score", 0)
        corrected = result.get("correction_applied", False)
        quality_color = "#16a34a" if score >= 6 else "#dc2626"
        st.markdown(
            f'<p style="color:#1e293b;margin-bottom:8px;"><b>Retrieval Quality Score:</b> '
            f'<span style="background:{quality_color};color:#fff;padding:3px 14px;'
            f'border-radius:12px;font-weight:700;font-size:14px;">{score}/10</span></p>',
            unsafe_allow_html=True,
        )
        if corrected:
            st.warning(f"Correction applied: {result.get('correction_note', '')}")
        else:
            st.success("Quality threshold met — no correction needed.")

    elif rag_type == "Fusion RAG":
        st.markdown('<p style="color:#1e293b;font-weight:600;margin-bottom:6px;">Sub-queries generated:</p>', unsafe_allow_html=True)
        for i, sq in enumerate(result.get("sub_queries", []), 1):
            st.markdown(
                f'<div style="color:#1e293b;margin-bottom:6px;">'
                f'<b style="color:{color};">{i}.</b> {code_pill(sq)}</div>',
                unsafe_allow_html=True,
            )

    elif rag_type == "Speculative RAG":
        best = result.get("verifier_choice", 1)
        st.markdown(
            f'<p style="color:#1e293b;"><b>Verifier selected draft</b> '
            f'<span style="background:{color};color:#fff;padding:2px 10px;border-radius:10px;">'
            f'#{best}</span></p>',
            unsafe_allow_html=True,
        )
        for i, draft in enumerate(result.get("drafts", []), 1):
            label = f"Draft {i}  ✅  (Selected)" if i == best else f"Draft {i}"
            with st.expander(label, expanded=(i == best)):
                st.write(draft)

    elif rag_type == "Multi RAG Pipeline":
        col1, col2 = st.columns(2)
        with col1:
            st.markdown('<p style="color:#1e293b;font-weight:600;">Speculative Answer (Stage 1):</p>', unsafe_allow_html=True)
            st.markdown(
                f'<div style="background:#f3f0ff;border-left:3px solid #6d28d9;'
                f'padding:8px 12px;border-radius:4px;color:#1e293b;font-size:13px;">'
                f'{result.get("speculative_answer","")}</div>',
                unsafe_allow_html=True,
            )
        with col2:
            st.markdown('<p style="color:#1e293b;font-weight:600;">Self-RAG Grounding Check:</p>', unsafe_allow_html=True)
            val = result.get("self_rag_supported", "N/A").upper()
            badge_col = "#16a34a" if "YES" in val else "#dc2626"
            st.markdown(
                f'<span style="background:{badge_col};color:#fff;padding:4px 16px;'
                f'border-radius:12px;font-weight:700;">{val}</span>',
                unsafe_allow_html=True,
            )
        st.markdown(
            f'<p style="color:#1e293b;margin-top:10px;"><b>Rewritten Clinical Query:</b> '
            f'{code_pill(result.get("rewritten_query",""))}</p>',
            unsafe_allow_html=True,
        )
        st.markdown('<p style="color:#1e293b;font-weight:600;margin-bottom:6px;">Fusion Sub-queries:</p>', unsafe_allow_html=True)
        for i, sq in enumerate(result.get("sub_queries", []), 1):
            st.markdown(
                f'<div style="color:#1e293b;margin-bottom:5px;"><b style="color:{color};">{i}.</b> {code_pill(sq)}</div>',
                unsafe_allow_html=True,
            )

    # Retrieved chunks — common to all strategies
    docs = result.get("retrieved", [])
    if docs:
        with st.expander(f"Retrieved Context Chunks ({len(docs)})", expanded=False):
            for i, doc in enumerate(docs, 1):
                st.markdown(
                    f'<div style="background:#dbeafe;border-left:3px solid {color};'
                    f'padding:8px 12px;margin-bottom:8px;border-radius:4px;font-size:13px;'
                    f'color:#1e293b;"><b style="color:{color};">Chunk {i}</b><br>{doc}</div>',
                    unsafe_allow_html=True,
                )


# ── Main application ───────────────────────────────────────────────────────────
def main():
    st.set_page_config(
        page_title="Medical RAG Assistant",
        page_icon="🏥",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # ── CSS ──────────────────────────────────────────────────────────────────
    st.markdown(
        """
        <style>
        /* Full-app dark navy — matches sidebar */
        .stApp { background: #0a1f38 !important; color: #cbd5e1; }
        .main .block-container { padding-top: 1rem; max-width: 960px; }

        /* Sidebar */
        [data-testid="stSidebar"] { background: #0a1f38 !important; }
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] div { color: #cbd5e1 !important; }
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3 { color: #ffffff !important; }
        [data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.12) !important; }
        [data-testid="stSidebar"] details summary { color: #e2e8f0 !important; font-weight: 600 !important; }
        [data-testid="stSidebar"] details { background: rgba(255,255,255,0.05) !important; border-radius: 8px !important; }

        /* Main text */
        .stApp p, .stApp li, .stApp span { color: #cbd5e1; }
        h1, h2, h3 { color: #ffffff !important; }

        /* Dividers */
        hr { border-color: rgba(255,255,255,0.1) !important; }

        /* Text area */
        .stTextArea textarea {
            background: #0d2744 !important;
            color: #e2e8f0 !important;
            border: 1.5px solid #1e4a7a !important;
            border-radius: 8px !important;
            font-size: 15px;
        }
        .stTextArea label { color: #e2e8f0 !important; font-weight: 600; }

        /* Selectbox */
        .stSelectbox label { color: #e2e8f0 !important; font-weight: 600; }
        .stSelectbox > div > div {
            background: #0d2744 !important;
            color: #e2e8f0 !important;
            border-color: #1e4a7a !important;
        }

        /* File uploader */
        [data-testid="stFileUploader"] { background: rgba(255,255,255,0.03); border-radius: 8px; }
        [data-testid="stFileUploader"] label,
        [data-testid="stFileUploader"] span { color: #e2e8f0 !important; }
        [data-testid="stFileUploader"] small { color: #94a3b8 !important; }

        /* Submit button */
        .stFormSubmitButton button {
            background: linear-gradient(135deg, #1d4ed8, #2563eb) !important;
            color: #ffffff !important;
            border: none !important;
            border-radius: 8px !important;
            font-size: 15px !important;
            font-weight: 700 !important;
            letter-spacing: 0.3px;
        }

        /* Regular buttons */
        .stButton button {
            background: #1e3a5c !important;
            color: #e2e8f0 !important;
            border: 1px solid rgba(255,255,255,0.15) !important;
            border-radius: 8px !important;
        }

        /* Expanders */
        [data-testid="stExpander"] details {
            background: #0d2744 !important;
            border-radius: 10px !important;
            border: 1px solid rgba(255,255,255,0.08) !important;
        }
        [data-testid="stExpander"] summary {
            color: #e2e8f0 !important;
            font-weight: 600;
        }

        /* Alert / info boxes */
        [data-testid="stAlert"] { border-radius: 8px !important; }

        /* Answer card */
        .answer-card {
            background: #112d4e;
            border-left: 5px solid #3b82f6;
            border-radius: 10px;
            padding: 20px 24px;
            margin: 10px 0 18px 0;
            font-size: 15px;
            line-height: 1.8;
            color: #e2e8f0;
            box-shadow: 0 4px 20px rgba(0,0,0,0.35);
        }

        /* Captions */
        .stCaptionContainer, small { color: #94a3b8 !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # ── Session state ─────────────────────────────────────────────────────────
    if "rag_type" not in st.session_state:
        st.session_state.rag_type = "Naive RAG"
    if "store" not in st.session_state:
        st.session_state.store = VectorStore().build(MEDICAL_CORPUS)
        st.session_state.store_label = "Built-in Medical Knowledge Base (20 topics)"
        st.session_state.uploaded_name = None
    if "history" not in st.session_state:
        st.session_state.history = []

    # ── SIDEBAR — RAG Execution Guide only ───────────────────────────────────
    with st.sidebar:
        render_rag_guide()

    # ── MAIN PANEL ───────────────────────────────────────────────────────────
    rag_meta = STRATEGY_GUIDE.get(st.session_state.rag_type, {})
    rag_color = rag_meta.get("color", "#2563eb")

    # Header
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:16px;padding:16px 0 8px;">'
        f'<span style="font-size:40px;">🏥</span>'
        f'<div style="flex:1;">'
        f'<div style="font-size:26px;font-weight:800;color:#ffffff;letter-spacing:-0.3px;">Medical RAG Assistant</div>'
        f'<div style="font-size:12px;color:#94a3b8;margin-top:2px;">Knowledge source: '
        f'<span style="color:#7dd3fc;">{st.session_state.store_label}</span></div>'
        f'</div>'
        f'<div style="background:{rag_color};color:#fff;border-radius:10px;'
        f'padding:10px 18px;text-align:center;min-width:110px;">'
        f'<div style="font-size:22px;">{rag_meta.get("icon","📋")}</div>'
        f'<div style="font-size:12px;font-weight:700;margin-top:2px;">{st.session_state.rag_type}</div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div style="background:rgba(251,191,36,0.1);border:1px solid rgba(251,191,36,0.3);'
        'border-radius:8px;padding:10px 14px;font-size:13px;color:#fcd34d;margin-bottom:8px;">'
        '⚠️ <b>Disclaimer:</b> This assistant provides general medical information for educational '
        'purposes only. Always consult a qualified healthcare professional for personal medical advice.'
        '</div>',
        unsafe_allow_html=True,
    )

    if not os.environ.get("OPENAI_API_KEY"):
        st.error("OpenAI API key not found. Set OPENAI_API_KEY in your .env file.", icon="🔑")
        st.stop()

    st.markdown('<hr style="border-color:rgba(255,255,255,0.1);margin:12px 0;">', unsafe_allow_html=True)

    # ── Config row: RAG selector + Document upload ────────────────────────────
    cfg_left, cfg_right = st.columns([1, 1], gap="large")

    with cfg_left:
        st.markdown(
            '<div style="background:#112d4e;border:1px solid rgba(255,255,255,0.08);'
            'border-radius:10px;padding:16px 18px;margin-bottom:4px;">'
            '<div style="font-size:14px;font-weight:700;color:#7dd3fc;margin-bottom:10px;'
            'letter-spacing:0.3px;">⚙️ RAG STRATEGY</div>',
            unsafe_allow_html=True,
        )
        rag_type = st.selectbox(
            "rag_strategy",
            list(RAG_FUNCTIONS.keys()),
            key="rag_type",
            label_visibility="collapsed",
        )
        tagline = STRATEGY_GUIDE.get(rag_type, {}).get("tagline", "")
        st.markdown(
            f'<div style="font-size:12px;color:#94a3b8;margin-top:6px;">{tagline}</div></div>',
            unsafe_allow_html=True,
        )

    with cfg_right:
        st.markdown(
            '<div style="background:#112d4e;border:1px solid rgba(255,255,255,0.08);'
            'border-radius:10px;padding:16px 18px;margin-bottom:4px;">'
            '<div style="font-size:14px;font-weight:700;color:#6ee7b7;margin-bottom:10px;'
            'letter-spacing:0.3px;">📄 KNOWLEDGE SOURCE</div>',
            unsafe_allow_html=True,
        )
        uploaded = st.file_uploader(
            "doc_upload",
            type=["pdf", "docx", "txt"],
            label_visibility="collapsed",
            help="PDF, Word, or Text file — replaces the built-in medical corpus.",
        )
        if uploaded and uploaded.name != st.session_state.uploaded_name:
            with st.spinner(f"Processing {uploaded.name}…"):
                text = extract_text(uploaded)
                chunks = chunk_text(text)
            if chunks:
                st.session_state.store = VectorStore().build(chunks)
                st.session_state.store_label = f"📄 {uploaded.name} ({len(chunks)} chunks)"
                st.session_state.uploaded_name = uploaded.name
                st.success(f"Loaded {len(chunks)} chunks from {uploaded.name}")
            else:
                st.error("Could not extract text. Install PyPDF2 / python-docx if missing.")
        if st.session_state.uploaded_name:
            if st.button("↩ Reset to built-in knowledge base", use_container_width=True):
                st.session_state.store = VectorStore().build(MEDICAL_CORPUS)
                st.session_state.store_label = "Built-in Medical Knowledge Base (20 topics)"
                st.session_state.uploaded_name = None
                st.rerun()
        missing = (["PyPDF2"] if not _PDF else []) + (["python-docx"] if not _DOCX else [])
        if missing:
            st.markdown(
                f'<div style="font-size:11px;color:#94a3b8;margin-top:6px;">'
                f'Install for full support: <code>pip install {" ".join(missing)}</code></div>',
                unsafe_allow_html=True,
            )
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<hr style="border-color:rgba(255,255,255,0.1);margin:16px 0;">', unsafe_allow_html=True)

    # ── Query form ────────────────────────────────────────────────────────────
    with st.form("query_form", clear_on_submit=False):
        query = st.text_area(
            "Ask a medical question",
            placeholder=(
                "e.g.  What are the symptoms and first-line treatments for type 2 diabetes?\n"
                "e.g.  How does hypertension affect cardiovascular risk?\n"
                "e.g.  What is the difference between viral and bacterial pneumonia?"
            ),
            height=120,
        )
        submitted = st.form_submit_button(
            f"🔍  Get Answer  —  {rag_type}", use_container_width=True, type="primary"
        )

    # Show active knowledge-source mode
    strict = bool(st.session_state.uploaded_name)
    if strict:
        st.markdown(
            '<div style="background:rgba(110,231,183,0.12);border:1px solid rgba(110,231,183,0.35);'
            'border-radius:8px;padding:8px 14px;font-size:13px;color:#6ee7b7;margin-bottom:8px;">'
            '📄 <b>Document mode:</b> Answers will be sourced exclusively from the uploaded document.'
            '</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div style="background:rgba(147,197,253,0.10);border:1px solid rgba(147,197,253,0.25);'
            'border-radius:8px;padding:8px 14px;font-size:13px;color:#93c5fd;margin-bottom:8px;">'
            '🧠 <b>Built-in knowledge base mode:</b> Answers use the medical corpus + LLM knowledge.'
            '</div>',
            unsafe_allow_html=True,
        )

    if submitted:
        if not query.strip():
            st.warning("Please enter a medical question before submitting.")
        else:
            with st.spinner(f"Running {rag_type} pipeline…"):
                try:
                    result = RAG_FUNCTIONS[rag_type](
                        query.strip(), st.session_state.store, strict=strict
                    )
                    result["rag_type"] = rag_type
                    result["query"] = query.strip()
                    result["strict"] = strict
                    # Detect fallback tag and strip it from the answer
                    answer = result.get("answer", "")
                    if strict and answer.startswith(_FALLBACK_TAG):
                        result["answer"] = answer[len(_FALLBACK_TAG):].strip()
                        result["fallback_used"] = True
                    else:
                        result["fallback_used"] = False
                    st.session_state.history.insert(0, result)
                except Exception as exc:
                    st.error(f"An error occurred: {exc}")

    # ── Answer ────────────────────────────────────────────────────────────────
    if st.session_state.history:
        latest = st.session_state.history[0]
        ans_color = STRATEGY_GUIDE.get(latest["rag_type"], {}).get("color", "#3b82f6")

        if latest.get("fallback_used"):
            source_badge = (
                '<span style="background:#78350f;color:#fcd34d;padding:2px 10px;'
                'border-radius:10px;font-size:11px;font-weight:700;">'
                '📄→🧠 Document had no info — answered from general knowledge</span>'
            )
        elif latest.get("strict"):
            source_badge = (
                '<span style="background:#065f46;color:#6ee7b7;padding:2px 10px;'
                'border-radius:10px;font-size:11px;font-weight:700;">📄 Answered from Document</span>'
            )
        else:
            source_badge = (
                '<span style="background:#1e3a5c;color:#93c5fd;padding:2px 10px;'
                'border-radius:10px;font-size:11px;font-weight:700;">🧠 Built-in Knowledge</span>'
            )
        st.markdown(
            f'<div style="display:flex;align-items:center;gap:10px;margin:16px 0 6px;">'
            f'<span style="font-size:16px;font-weight:700;color:#e2e8f0;">💊 Answer</span>'
            f'{source_badge}</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="answer-card" style="border-left-color:{ans_color};">'
            f'{latest["answer"]}'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Previous questions
        if len(st.session_state.history) > 1:
            st.markdown(
                '<hr style="border-color:rgba(255,255,255,0.1);margin:20px 0 12px;">',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div style="font-size:15px;font-weight:700;color:#e2e8f0;margin-bottom:10px;">'
                '🕑 Previous Questions</div>',
                unsafe_allow_html=True,
            )
            for past in st.session_state.history[1:8]:
                past_color = STRATEGY_GUIDE.get(past["rag_type"], {}).get("color", "#2563eb")
                label = f'{past["rag_type"]} — {past["query"][:70]}{"…" if len(past["query"]) > 70 else ""}'
                with st.expander(label, expanded=False):
                    st.markdown(
                        f'<span style="background:{past_color};color:#fff;padding:2px 10px;'
                        f'border-radius:10px;font-size:11px;font-weight:600;">{past["rag_type"]}</span>',
                        unsafe_allow_html=True,
                    )
                    st.markdown(
                        f'<div style="color:#e2e8f0;font-size:14px;line-height:1.7;margin-top:8px;">'
                        f'{past["answer"]}</div>',
                        unsafe_allow_html=True,
                    )

        if st.button("🗑️ Clear History"):
            st.session_state.history = []
            st.rerun()


if __name__ == "__main__":
    main()
