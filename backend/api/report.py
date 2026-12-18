"""
backend/api/report.py

POST /report -- turns a prediction into a farmer-readable report.

Takes the prediction as a request body rather than an image, so a client that
already called /predict (and has the heatmap it wants to show) can request the
report separately, and so a report can be regenerated in another language
without re-running the model.

Like the other routes, this has no try/except: every failure mode is a typed
AgriVisionError subclass that the app-level handlers in backend/app.py map to
an ErrorResponse with the right status.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.api.deps import get_inference_service, get_report_service
from backend.core.config import Settings, get_settings
from backend.core.logging import get_logger
from backend.core.rate_limit import rate_limit
from backend.schemas.prediction import ErrorResponse
from backend.schemas.report import ReportRequest, ReportResponse
from backend.services.inference import InferenceService
from backend.services.report_service import ReportService
from backend.utils.exceptions import InvalidReportRequestError

logger = get_logger(__name__)

router = APIRouter(tags=["report"])


@router.post(
    "/report",
    dependencies=[Depends(rate_limit("report"))],
    response_model=ReportResponse,
    responses={
        422: {"model": ErrorResponse, "description": "Malformed request, e.g. an unsupported language or a class the model does not know."},
        429: {"model": ErrorResponse, "description": "Too many requests, or the LLM rate limit or hourly budget was hit."},
        502: {"model": ErrorResponse, "description": "LLM provider failed or returned unusable output."},
        503: {"model": ErrorResponse, "description": "Report generation is disabled on this deployment."},
        504: {"model": ErrorResponse, "description": "LLM provider timed out."},
    },
    summary="Generate a farmer-friendly report for a prediction",
    description=(
        "Turns a classifier prediction into a plain-language report: what the disease is, "
        "how urgent it is, organic and chemical treatment options, prevention, and an honest "
        "confidence caveat.\n\n"
        "When the prediction's confidence falls below the configured threshold, the response "
        "is deliberately non-definitive: `is_low_confidence` is set, `possible_alternatives` "
        "lists the other candidates, and the report asks for a better photo instead of naming "
        "a disease. The classifier is far less accurate on real field photos than on lab "
        "images, so a confident-sounding report on a weak prediction would be actively "
        "misleading."
    ),
)
async def generate_report(
    payload: ReportRequest,
    report_service: ReportService = Depends(get_report_service),
    inference_service: InferenceService = Depends(get_inference_service),
    settings: Settings = Depends(get_settings),
) -> ReportResponse:
    _check_matches_model(payload, inference_service.class_names, settings.top_k)
    result = await report_service.generate(payload)

    logger.info(
        "report: class=%s confidence=%.4f cached=%s provider=%s time_ms=%.1f",
        payload.predicted_class, payload.confidence, result.cached,
        result.provider, result.generation_time_ms,
    )

    return ReportResponse(
        report=result.report,
        cached=result.cached,
        provider=result.provider,
        prompt_version=result.prompt_version,
        generation_time_ms=result.generation_time_ms,
    )


def _check_matches_model(payload: ReportRequest, class_names: list[str], top_k: int) -> None:
    """
    Accept only predictions this model could have made.

    The request body goes into the LLM prompt and the cache key, so free text
    here would let any caller write their own prompt and dodge the cache with
    endless new keys. Real requests come from /predict, so they always use the
    model's own class names and at most `top_k` candidates.
    """
    if len(payload.top_k) > top_k:
        raise InvalidReportRequestError(f"top_k may list at most {top_k} classes.")
    named = {payload.predicted_class, *(item.class_name for item in payload.top_k)}
    unknown = sorted(named - set(class_names))
    if unknown:
        raise InvalidReportRequestError(f"Unknown class name(s): {', '.join(unknown)}.")
