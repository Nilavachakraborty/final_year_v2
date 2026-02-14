from typing import Dict, List, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from rag_utils import load_index, answer_with_rag

# Load FAISS index and docs once, at startup
faiss_index, docs = load_index(index_dir="index")

# 🔴 THIS is the object uvicorn looks for: app
app = FastAPI(
    title="College Placement Chatbot",
    description="RAG-based chatbot for college placements using Gemini",
    version="1.0.0",
)

# CORS for local frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # for dev only
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve the frontend static files
app.mount("/static", StaticFiles(directory="../frontend"), name="static")


@app.get("/")
def read_root():
    # Serve the main HTML file
    return FileResponse("../frontend/index.html")


class ChatRequest(BaseModel):
    question: str


class SourceItem(BaseModel):
    year: Optional[str] = None
    department: Optional[str] = None
    company: Optional[str] = None
    score: Optional[float] = None


class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceItem]


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """
    Main chat endpoint: receives a question, returns RAG-based answer.
    """
    result = answer_with_rag(
        question=request.question,
        faiss_index=faiss_index,
        docs=docs,
        k=5,
    )

    sources = [
        SourceItem(
            year=s.get("year"),
            department=s.get("department"),
            company=s.get("company"),
            score=s.get("score"),
        )
        for s in result["sources"]
    ]

    return ChatResponse(answer=result["answer"], sources=sources)
