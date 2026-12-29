from pathlib import Path
from functools import lru_cache
from typing import Literal
import os
from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from .store import init_db
from .agent import make_graph
ROOT=Path(__file__).resolve().parents[1]
app=FastAPI(title="DataOps Incident Agent",version="1.0")
@lru_cache
def graph():
    return make_graph(init_db(os.getenv("DB_PATH",str(ROOT/".runtime/ops.db"))))
class Query(BaseModel):
    question:str=Field(min_length=3,max_length=500)
    mode:Literal["guided","local-llm"]="guided"
@app.get("/")
def home():return FileResponse(ROOT/"app/index.html")
@app.get("/health")
def health():return {"status":"ok"}
@app.post("/investigate")
def investigate(q:Query):
    try:
        return graph().invoke(q.model_dump(),config={"recursion_limit":10})
    except Exception as exc:
        raise HTTPException(503,"Tool workflow or local model unavailable.") from exc
