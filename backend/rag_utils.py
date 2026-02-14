import os
import pickle
from typing import List, Dict

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from google import genai
import faiss
from sentence_transformers import SentenceTransformer


# ---------- Gemini client setup (FOR ANSWERING ONLY) ----------

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GEMINI_API_KEY not found. Put it in backend/.env")

client = genai.Client(api_key=api_key)

CHAT_MODEL = "gemini-2.5-flash"


# ---------- Local Embedding Model Setup (NO GEMINI EMBEDDINGS) ----------

print("Loading local embedding model...")
embedder = SentenceTransformer("all-MiniLM-L6-v2")
print("Local embedding model loaded.")


# ========= INDEX BUILDING UTILITIES =========

def row_to_doc(row: pd.Series) -> str:
    """
    Convert EVERY column from the CSV row into text.
    Automatically works with any CSV structure.
    """
    lines = []
    for col, val in row.items():
        lines.append(f"{col}: {val}")
    return "\n".join(lines)


def embed_texts(texts: List[str]) -> np.ndarray:
    """
    Uses local SentenceTransformer model instead of Gemini API.
    """
    vectors = embedder.encode(texts, convert_to_numpy=True)
    return vectors.astype("float32")


def build_faiss_index(vectors: np.ndarray) -> faiss.IndexFlatL2:
    dim = vectors.shape[1]
    index = faiss.IndexFlatL2(dim)
    index.add(vectors)
    return index


def save_index(index: faiss.IndexFlatL2, docs: List[Dict], index_dir: str = "index"):
    os.makedirs(index_dir, exist_ok=True)
    faiss.write_index(index, os.path.join(index_dir, "faiss.index"))
    with open(os.path.join(index_dir, "docs.pkl"), "wb") as f:
        pickle.dump(docs, f)


def load_index(index_dir: str = "index"):
    faiss_index_path = os.path.join(index_dir, "faiss.index")
    docs_path = os.path.join(index_dir, "docs.pkl")

    if not os.path.exists(faiss_index_path) or not os.path.exists(docs_path):
        raise FileNotFoundError("Index files not found. Run build_index.py first.")

    index = faiss.read_index(faiss_index_path)
    with open(docs_path, "rb") as f:
        docs = pickle.load(f)

    return index, docs


def retrieve_similar(
    query: str,
    faiss_index: faiss.IndexFlatL2,
    docs: List[Dict],
    k: int = 5
) -> List[Dict]:
    q_vec = embed_texts([query])
    distances, indices = faiss_index.search(q_vec, k)
    idxs = indices[0]

    retrieved = []
    for rank, idx in enumerate(idxs):
        doc = docs[int(idx)].copy()
        doc["score"] = float(distances[0][rank])
        retrieved.append(doc)
    return retrieved


# ========= PROMPTING / ANSWERING =========

def build_prompt(context_docs: List[Dict], question: str) -> str:
    context_str_parts = []
    for i, doc in enumerate(context_docs):
        context_str_parts.append(
            f"Document {i+1} (table: {doc.get('table', 'unknown')}):\n{doc['text']}"
        )

    context_str = "\n\n---\n\n".join(context_str_parts)

    system_instruction = (
        "You are a helpful assistant for the Training & Placement Cell of the college. "
        "You answer students' queries strictly using the information in the CONTEXT.\n"
        "- If the answer is not present in the context, say clearly: "
        "\"I don't know based on the available placement records.\"\n"
        "- Use numeric data (students placed, offers, CTC, etc.) "
        "to answer questions about counts and packages."
    )

    prompt = f"""
{system_instruction}

CONTEXT:
{context_str}

QUESTION:
{question}

ANSWER (for the student):
"""
    return prompt.strip()


def answer_with_rag(
    question: str,
    faiss_index: faiss.IndexFlatL2,
    docs: List[Dict],
    k: int = 5
) -> Dict:
    retrieved_docs = retrieve_similar(question, faiss_index, docs, k=k)
    prompt = build_prompt(retrieved_docs, question)

    resp = client.models.generate_content(
        model=CHAT_MODEL,
        contents=prompt
    )

    answer_text = resp.text

    sources = [
        {
            "table": d.get("table"),
            "year": d.get("year"),
            "department": d.get("department"),
            "company": d.get("company"),
            "score": d.get("score"),
        }
        for d in retrieved_docs
    ]

    return {"answer": answer_text, "sources": sources}
