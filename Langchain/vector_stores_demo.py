from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS, Chroma

embedding_model = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

documents = [
    Document(page_content="LangChain is a framework for building LLM-powered applications.", metadata={"source": "doc1", "topic": "langchain"}),
    Document(page_content="FAISS is a library developed by Facebook for efficient similarity search on dense vectors.", metadata={"source": "doc2", "topic": "faiss"}),
    Document(page_content="ChromaDB is an open-source vector database designed for AI applications.", metadata={"source": "doc3", "topic": "chromadb"}),
    Document(page_content="Vector stores allow semantic search by storing and querying embeddings.", metadata={"source": "doc4", "topic": "vectorstore"}),
    Document(page_content="OpenAI embeddings convert text into high-dimensional numerical vectors.", metadata={"source": "doc5", "topic": "embeddings"}),
    Document(page_content="Retrieval-Augmented Generation (RAG) combines vector search with LLM generation.", metadata={"source": "doc6", "topic": "rag"}),
    Document(page_content="FAISS supports both flat (exact) and approximate nearest neighbour search.", metadata={"source": "doc7", "topic": "faiss"}),
    Document(page_content="ChromaDB supports metadata filtering alongside vector similarity search.", metadata={"source": "doc8", "topic": "chromadb"}),
]

splitter = RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=20)
split_docs = splitter.split_documents(documents)

query = "How does vector similarity search work?"

# ─────────────────────────────────────────────
# FAISS
# ─────────────────────────────────────────────

print("=" * 60)
print("FAISS Vector Store")
print("=" * 60)

faiss_store = FAISS.from_documents(split_docs, embedding_model)

print("\n[Similarity Search]")
faiss_results = faiss_store.similarity_search(query, k=3)
for i, doc in enumerate(faiss_results):
    print(f"\nResult {i + 1}: {doc.page_content}")
    print(f"Metadata: {doc.metadata}")

print("\n[Similarity Search with Score]")
faiss_scored = faiss_store.similarity_search_with_score(query, k=3)
for doc, score in faiss_scored:
    print(f"Score: {score:.4f} | {doc.page_content}")

# Save and reload FAISS index
faiss_store.save_local("faiss_index")
loaded_faiss = FAISS.load_local("faiss_index", embedding_model, allow_dangerous_deserialization=True)
print("\n[Reloaded FAISS] Similarity search after reload:")
reload_results = loaded_faiss.similarity_search(query, k=2)
for doc in reload_results:
    print(f"- {doc.page_content}")

# ─────────────────────────────────────────────
# ChromaDB
# ─────────────────────────────────────────────

print("\n" + "=" * 60)
print("ChromaDB Vector Store")
print("=" * 60)

chroma_store = Chroma.from_documents(
    split_docs,
    embedding_model,
    collection_name="demo_collection",
    persist_directory="chroma_db"
)

print("\n[Similarity Search]")
chroma_results = chroma_store.similarity_search(query, k=3)
for i, doc in enumerate(chroma_results):
    print(f"\nResult {i + 1}: {doc.page_content}")
    print(f"Metadata: {doc.metadata}")

print("\n[Similarity Search with Score]")
chroma_scored = chroma_store.similarity_search_with_score(query, k=3)
for doc, score in chroma_scored:
    print(f"Score: {score:.4f} | {doc.page_content}")

print("\n[Metadata Filtering — topic: faiss]")
filtered_results = chroma_store.similarity_search(
    query,
    k=3,
    filter={"topic": "faiss"}
)
for doc in filtered_results:
    print(f"- {doc.page_content}")

# ─────────────────────────────────────────────
# Retriever interface (works for both)
# ─────────────────────────────────────────────

print("\n" + "=" * 60)
print("Retriever Interface")
print("=" * 60)

faiss_retriever = faiss_store.as_retriever(search_kwargs={"k": 2})
chroma_retriever = chroma_store.as_retriever(search_kwargs={"k": 2})

print("\n[FAISS Retriever]")
for doc in faiss_retriever.invoke(query):
    print(f"- {doc.page_content}")

print("\n[ChromaDB Retriever]")
for doc in chroma_retriever.invoke(query):
    print(f"- {doc.page_content}")
