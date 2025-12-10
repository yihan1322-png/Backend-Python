import os
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from faiss_service import FaissService  

JSONL_PATH = os.getenv("POLICY_JSONL_PATH", "imperial_policies.jsonl")

app = FastAPI(
    title="Policy FAISS Search Service",
    description="Semantic search + rerank + NLI filtering over policy documents.",
    version="1.0.0",
)

faiss_service: FaissService | None = None


class QueryRequest(BaseModel):
    query: str
    k: int = 5
    topn: int = 50
    entail_th: float = 0.55


class QueryResponse(BaseModel):
    results: list[dict]


@app.on_event("startup")
def load_faiss_service() -> None:
    global faiss_service

    jsonl_file = Path(JSONL_PATH)
    if not jsonl_file.is_file():
        raise RuntimeError(
            f"JSONL file not found at '{jsonl_file.resolve()}'. "
            "Set POLICY_JSONL_PATH env var or put policies.jsonl in repo root."
        )

    faiss_service = FaissService(
        jsonl_path=jsonl_file,
        text_key="text",
        k=5,
    )
    print(f"[INFO] FaissService loaded with data from {jsonl_file.resolve()}")


@app.get("/health")
def health_check():
    if faiss_service is None:
        raise HTTPException(status_code=503, detail="Service not initialised yet.")
    return {"status": "ok"}


@app.post("/search", response_model=QueryResponse)
def search(req: QueryRequest):
    if faiss_service is None:
        raise HTTPException(status_code=503, detail="Service not initialised yet.")

    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query must not be empty.")

    try:
        results = faiss_service.search_semantic(
            query=req.query,
            k=req.k,
            topn=req.topn,
            entail_th=req.entail_th,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"results": results}
