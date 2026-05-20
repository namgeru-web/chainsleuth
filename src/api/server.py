"""
ChainSleuth REST API — FastAPI server for forensics queries.

Endpoints:
- POST /api/v1/investigate — Run investigation
- POST /api/v1/trace — Trace funds
- POST /api/v1/analyze — Analyze token/wallet
- GET  /api/v1/report/{id} — Get report
- GET  /api/v1/health — Health check
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional

app = FastAPI(
    title="ChainSleuth API",
    description="AI-Powered On-Chain Forensics Platform",
    version="0.1.0",
)


class InvestigateRequest(BaseModel):
    query: str
    chains: Optional[list] = None
    max_results: Optional[int] = 10


class TraceRequest(BaseModel):
    source_address: str
    chain: Optional[str] = "auto"
    max_hops: Optional[int] = 10


class AnalyzeRequest(BaseModel):
    target: str  # wallet address or token
    analysis_type: str = "auto"  # auto, rug, cluster, wallet


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


@app.post("/api/v1/investigate")
async def investigate(request: InvestigateRequest):
    """Run a full investigation based on natural language query."""
    from src.core.engine import ChainSleuthEngine
    # engine = ChainSleuthEngine(config)
    # result = await engine.investigate(request.query)
    return {
        "status": "processing",
        "query": request.query,
        "message": "Investigation queued",
    }


@app.post("/api/v1/trace")
async def trace_funds(request: TraceRequest):
    """Trace funds from a source address."""
    return {
        "status": "processing",
        "source": request.source_address,
        "chain": request.chain,
    }


@app.post("/api/v1/analyze")
async def analyze(request: AnalyzeRequest):
    """Analyze a token or wallet."""
    return {
        "status": "processing",
        "target": request.target,
        "type": request.analysis_type,
    }


@app.get("/api/v1/report/{report_id}")
async def get_report(report_id: str):
    """Get a generated forensic report."""
    return {"report_id": report_id, "status": "not_found"}
