# LangChain demos

Python demos exploring core LangChain features: document loaders, text splitters, embeddings, and vector stores.

## Files

| File | Description |
|---|---|
| `explore_loaders.py` | Document loaders — Text, CSV, JSON, PDF, Web, Wikipedia, ArXiv, Directory |
| `text_splitter_embedding.py` | Text splitters (Character, Recursive) and embeddings (HuggingFace, OpenAI) with cosine similarity |
| `vector_stores_demo.py` | Vector stores using FAISS and ChromaDB with similarity search, scoring, metadata filtering, and retriever interface |
| `requirements.txt` | Python dependencies |

## Setup

```bash
pip install langchain langchain-community langchain-core langchain-openai langchain-text-splitters
pip install sentence-transformers faiss-cpu chromadb
pip install python-dotenv pypdf arxiv wikipedia beautifulsoup4 requests jq
```

Create a `.env` file in this folder for OpenAI usage:

```
OPENAI_API_KEY=your-api-key-here
```

## Running the demos

```bash
# Document loaders
python explore_loaders.py

# Text splitters + embeddings
python text_splitter_embedding.py

# Vector stores (FAISS + ChromaDB)
python vector_stores_demo.py
```

## Key concepts

- **Document Loaders** — ingest data from files, web, PDFs, and APIs into LangChain `Document` objects
- **Text Splitters** — break large documents into chunks that fit within an LLM context window
- **Embeddings** — convert text into numerical vectors capturing semantic meaning
- **Vector Stores** — store and query embeddings for semantic (similarity) search
  - **FAISS** — in-memory, fast, supports save/load to disk
  - **ChromaDB** — persistent, supports metadata filtering

## Generated folders

| Folder | Description |
|---|---|
| `faiss_index/` | Saved FAISS index (created by `vector_stores_demo.py`) |
| `chroma_db/` | Persisted ChromaDB collection (created by `vector_stores_demo.py`) |
