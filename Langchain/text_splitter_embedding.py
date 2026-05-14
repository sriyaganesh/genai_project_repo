import os
from dotenv import load_dotenv
from langchain_text_splitters import RecursiveCharacterTextSplitter, CharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_openai import OpenAIEmbeddings

load_dotenv()

sample_text = """
LangChain is a framework for developing applications powered by large language models (LLMs).
It provides tools and abstractions to work with AI models, data sources, and agents.

Text splitting is essential when working with large documents that exceed the context window of an LLM.
By splitting text into smaller chunks, we can process each chunk individually and combine results.

Embeddings convert text into numerical vectors that capture semantic meaning.
These vectors allow us to measure similarity between pieces of text, enabling semantic search and retrieval.
LangChain supports many embedding providers including OpenAI, HuggingFace, and more.
"""

# --- Text Splitters ---

print("=" * 60)
print("1. CharacterTextSplitter")
print("=" * 60)
char_splitter = CharacterTextSplitter(
    separator="\n\n",
    chunk_size=200,
    chunk_overlap=20
)
char_chunks = char_splitter.split_text(sample_text)
for i, chunk in enumerate(char_chunks):
    print(f"\nChunk {i + 1}:\n{chunk}")

print("\n" + "=" * 60)
print("2. RecursiveCharacterTextSplitter")
print("=" * 60)
recursive_splitter = RecursiveCharacterTextSplitter(
    chunk_size=200,
    chunk_overlap=30,
    length_function=len
)
recursive_chunks = recursive_splitter.split_text(sample_text)
for i, chunk in enumerate(recursive_chunks):
    print(f"\nChunk {i + 1} (length={len(chunk)}):\n{chunk}")

# --- Embeddings ---

print("\n" + "=" * 60)
print("3. HuggingFace Embeddings")
print("=" * 60)

embedding_model = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

sentences = [
    "LangChain is a framework for LLMs.",
    "Text splitting breaks large documents into chunks.",
    "Embeddings represent text as numerical vectors."
]

vectors = embedding_model.embed_documents(sentences)
print(f"\nEmbedded {len(vectors)} sentences")
print(f"Embedding dimension: {len(vectors[0])}")

for i, (sentence, vector) in enumerate(zip(sentences, vectors)):
    print(f"\nSentence {i + 1}: {sentence}")
    print(f"Vector (first 5 values): {vector[:5]}")

# Query embedding
query = "How does LangChain handle large documents?"
query_vector = embedding_model.embed_query(query)
print(f"\nQuery: {query}")
print(f"Query vector (first 5 values): {query_vector[:5]}")

# Cosine similarity between query and each sentence
import numpy as np

def cosine_similarity(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

print("\n" + "=" * 60)
print("4. Similarity between query and sentences (HuggingFace)")
print("=" * 60)
for sentence, vector in zip(sentences, vectors):
    score = cosine_similarity(query_vector, vector)
    print(f"Score: {score:.4f} | {sentence}")

# --- OpenAI Embeddings ---

print("\n" + "=" * 60)
print("5. OpenAI Embeddings")
print("=" * 60)

openai_embedding_model = OpenAIEmbeddings(
    model="text-embedding-3-small",
    openai_api_key=os.getenv("OPENAI_API_KEY")
)

openai_vectors = openai_embedding_model.embed_documents(sentences)
print(f"\nEmbedded {len(openai_vectors)} sentences")
print(f"Embedding dimension: {len(openai_vectors[0])}")

for i, (sentence, vector) in enumerate(zip(sentences, openai_vectors)):
    print(f"\nSentence {i + 1}: {sentence}")
    print(f"Vector (first 5 values): {vector[:5]}")

openai_query_vector = openai_embedding_model.embed_query(query)
print(f"\nQuery: {query}")
print(f"Query vector (first 5 values): {openai_query_vector[:5]}")

print("\n" + "=" * 60)
print("6. Similarity between query and sentences (OpenAI)")
print("=" * 60)
for sentence, vector in zip(sentences, openai_vectors):
    score = cosine_similarity(openai_query_vector, vector)
    print(f"Score: {score:.4f} | {sentence}")
