"""FastAPI backend bridge for the Job Offer Evaluation Tool (BTS-21)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from comparison import ApiValidationError, compare_payload, parse_compare_body


app = FastAPI(
    title="Job Offer Evaluation API",
    description="REST API bridge exposing the weighted job offer scoring engine.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ApiValidationError)
async def api_validation_error_handler(
    _request: Request, exc: ApiValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content=exc.payload(),
    )


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": "VALIDATION_ERROR",
            "message": "Invalid request payload.",
            "details": {"errors": exc.errors()},
        },
    )


@app.get("/health")
async def health_check() -> Dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/api/compare")
async def compare_offers(request: Request) -> Dict[str, Any]:
    """Score and rank up to 10 job offers using default or custom weights."""
    return compare_payload(parse_compare_body(await request.body()))
