import os
import pickle
from typing import List, Dict

import numpy as np
from dotenv import load_dotenv
from google import genai
import faiss
from sklearn.feature_extraction.text import TfidfVectorizer


# ================= GEMINI SETUP =================

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")


if not api_key:
    raise ValueError("GEMINI_API_KEY not found in .env")

client = genai.Client(api_key=api_key)

# Stable model
CHAT_MODEL = "models/gemini-flash-latest"


# ================= SAFE GEMINI WRAPPER =================

def safe_generate(prompt: str) -> str:
    try:
        response = client.models.generate_content(
            model=CHAT_MODEL,
            contents=prompt
        )

        if hasattr(response, "text"):
            return response.text

        return str(response)

    except Exception as e:
        print("REAL GEMINI ERROR:", str(e))

        # show REAL error instead of fake hardcoded message
        return f"Gemini Error: {str(e)}"

# ================= TF-IDF EMBEDDING =================

vectorizer = TfidfVectorizer()


def embed_texts(texts):
    vectors = vectorizer.fit_transform(texts)
    return vectors.toarray().astype("float32")


# ================= LOAD INDEX =================

def load_index(index_dir="index"):
    index = faiss.read_index(
        os.path.join(index_dir, "faiss.index")
    )

    with open(
        os.path.join(index_dir, "docs.pkl"),
        "rb"
    ) as f:
        docs = pickle.load(f)

    return index, docs


# ================= RETRIEVAL =================

def retrieve_similar(query, faiss_index, docs, k=5):
    try:
        # Use same text corpus
        corpus = [doc["text"] for doc in docs]

        # Fit vectorizer on corpus
        vectorizer.fit(corpus)

        # Transform query
        q_vec = vectorizer.transform([query])

        q_vec = q_vec.toarray().astype("float32")

        # Search FAISS
        distances, indices = faiss_index.search(q_vec, k)

        print("Distances:", distances)
        print("Indices:", indices)

        results = []

        for rank, idx in enumerate(indices[0]):

            # Ignore invalid FAISS index
            if idx == -1:
                continue

            doc = docs[int(idx)].copy()

            doc["score"] = float(distances[0][rank])

            results.append(doc)

        return results

    except Exception as e:
        print("Retrieval Error:", str(e))
        return []
# ================= RAG PROMPT =================

def build_rag_prompt(
    context_docs: List[Dict],
    question: str
) -> str:

    context = "\n\n---\n\n".join(
        [
            f"Document {i+1}:\n{doc['text']}"
            for i, doc in enumerate(context_docs)
        ]
    )

    return f"""
You are a helpful assistant for the College Placement Cell.

Use ONLY the context below.

If answer is not found, say:
"Data not found in records."

CONTEXT:
{context}

QUESTION:
{question}

ANSWER:
"""


# ================= RAG =================


def answer_with_rag(question: str, faiss_index, docs, k: int = 20):

    question_lower = question.lower()

    try:

        # ---------------- YEAR ----------------
        year = None
        for y in ["2023", "2024", "2025"]:
            if y in question_lower:
                year = y

        # ---------------- DEPARTMENT ----------------
        department = None

        branches = [
            "cse", "eee", "ece",
            "it", "aeie", "me",
            "ce", "csbs"
        ]

        for branch in branches:
            if branch in question_lower:
                department = branch.upper()

        # ============================
        # TOTAL COMPANIES IN YEAR
        # ============================

        if (
            "how many companies" in question_lower
            or "total company" in question_lower
            or "total companies" in question_lower
        ):

            matched_companies = set()

            for d in docs:

                yr = str(d.get("year", ""))

                if year and yr != year:
                    continue

                company = str(d.get("company", "")).strip()

                if company:
                    matched_companies.add(company)

            company_list = sorted(list(matched_companies))

            return {
                "answer":
                f"There are {len(company_list)} companies in {year}:\n\n"
                + "\n".join(
                    [f"{i+1}. {c}" for i, c in enumerate(company_list)]
                ),

                "sources": []
            }

        # ============================
        # COUNT STUDENTS
        # ============================

        if (
            "number of students" in question_lower
            or "count" in question_lower
        ):

            matched_students = []

            for d in docs:

                dept = str(
                    d.get("department", "")
                ).upper()

                yr = str(
                    d.get("year", "")
                )

                if year and yr != year:
                    continue

                if department and dept != department:
                    continue

                matched_students.append(d)

            return {
                "answer":
                f"There are {len(matched_students)} students "
                f"from {department} who got placement in {year}.",

                "sources": matched_students[:10]
            }

        # ============================
        # HIGHEST HIRING COMPANY
        # ============================

        if (
            "highest placement" in question_lower
            or "highest hiring" in question_lower
            or "most students" in question_lower
        ):

            company_count = {}

            for d in docs:

                yr = str(d.get("year", ""))

                if year and yr != year:
                    continue

                company = d.get("company", "")

                if not company:
                    continue

                company_count[company] = (
                    company_count.get(company, 0)
                    + 1
                )

            highest = max(
                company_count,
                key=company_count.get
            )

            count = company_count[highest]

            return {
                "answer":
                f"{highest} hired the highest "
                f"number of students in {year} "
                f"({count} students).",

                "sources": []
            }

        # ============================
        # NORMAL RAG
        # ============================

        retrieved_docs = retrieve_similar(
            question,
            faiss_index,
            docs,
            k=k
        )

        prompt = build_rag_prompt(
            retrieved_docs,
            question
        )

        answer_text = safe_generate(prompt)

        return {
            "answer": answer_text,
            "sources": retrieved_docs
        }

    except Exception as e:

        print("REAL RAG ERROR:", str(e))

        return {
            "answer": f"RAG Error: {str(e)}",
            "sources": []
        }
# ================= FEW SHOT =================

def answer_with_few_shot(question: str):

    few_shot_prompt = f"""
You are a general AI assistant.

You DO NOT have access to placement database.

If asked for exact college placement records,
reply:
"I do not have access to actual records."

Question:
{question}

Answer:
"""

    try:
        answer_text = safe_generate(
            few_shot_prompt
        )

        return {
            "answer": answer_text,
            "sources": []
        }

    except Exception as e:
        print("Few Shot Error:", str(e))

        return {
            "answer":
            "⚠️ Internal server error during Few-Shot processing.",
            "sources": []
        }


# ================= ZERO SHOT =================

def answer_with_zero_shot(question: str):

    zero_shot_prompt = f"""
You are a helpful AI assistant.

Answer using general knowledge.

If unsure, say:
"I am not sure."

Question:
{question}

Answer:
"""

    try:
        answer_text = safe_generate(
            zero_shot_prompt
        )

        return {
            "answer": answer_text,
            "sources": []
        }

    except Exception as e:
        print("Zero Shot Error:", str(e))

        return {
            "answer":
            "⚠️ Internal server error during Zero-Shot processing.",
            "sources": []
        }