import asyncio
import logging
import uuid
from typing import Any

import httpx
from fastapi import HTTPException, status
from google import genai
from google.genai import errors, types
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.policy import EMBEDDING_DIM
from app.services.audit_service import log_token_usage

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = {404, 429, 500, 502, 503, 504}

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service is not configured (missing GEMINI_API_KEY).",
        )
    if _client is None:
        _client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(
                timeout=settings.GEMINI_TIMEOUT_SECONDS * 1000
            ),
        )
    return _client


def _extract_tokens(response: Any) -> tuple[int, int, int]:
    meta = getattr(response, "usage_metadata", None)
    if not meta:
        return 0, 0, 0
    inp = int(getattr(meta, "prompt_token_count", 0) or 0)
    out = int(getattr(meta, "candidates_token_count", 0) or 0)
    total = int(getattr(meta, "total_token_count", 0) or (inp + out))
    return inp, out, total


def _record_usage(
    db: Session,
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID | None,
    model_name: str,
    operation: str,
    input_tokens: int,
    output_tokens: int,
    total_tokens: int,
) -> None:
    log_token_usage(
        db,
        user_id=user_id,
        session_id=session_id,
        model_name=model_name,
        operation=operation,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )
    db.commit()


def _raise_upstream_error(last_code: int | None, context: str = "AI service") -> None:
    if last_code == 429:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"{context} is currently rate-limited. Please try again in a moment.",
        )
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=f"{context} is temporarily unavailable. Please try again shortly.",
    )


async def embed_texts(
    db: Session,
    *,
    texts: list[str],
    user_id: uuid.UUID,
    task_type: str = "RETRIEVAL_DOCUMENT",
    session_id: uuid.UUID | None = None,
) -> tuple[list[list[float]], int]:
    if not texts:
        return [], 0

    client = _get_client()
    try:
        response = await asyncio.to_thread(
            client.models.embed_content,
            model=settings.GEMINI_EMBEDDING_MODEL,
            contents=texts,
            config=types.EmbedContentConfig(
                output_dimensionality=EMBEDDING_DIM,
                task_type=task_type,
            ),
        )
    except errors.APIError as exc:
        logger.warning("Gemini embedding APIError (%s): %s", exc.code, exc)
        _raise_upstream_error(exc.code, "AI embedding service")
    except (TimeoutError, httpx.TimeoutException) as exc:
        logger.warning("Gemini embedding timeout: %s", exc)
        _raise_upstream_error(504, "AI embedding service")

    vectors = [list(e.values) for e in response.embeddings]
    inp, _, total = _extract_tokens(response)
    if total == 0:
        total = max(1, sum(len(t) for t in texts) // 4)
        inp = total

    _record_usage(
        db,
        user_id=user_id,
        session_id=session_id,
        model_name=settings.GEMINI_EMBEDDING_MODEL,
        operation="embed",
        input_tokens=inp,
        output_tokens=0,
        total_tokens=total,
    )
    return vectors, total


async def generate_with_fallback(
    db: Session,
    *,
    models: list[str],
    contents: Any,
    config: types.GenerateContentConfig | None,
    user_id: uuid.UUID,
    operation: str,
    session_id: uuid.UUID | None = None,
) -> tuple[Any, str, int]:
    client = _get_client()
    last_code: int | None = None

    for model_name in models:
        try:
            response = await asyncio.to_thread(
                client.models.generate_content,
                model=model_name,
                contents=contents,
                config=config,
            )
            inp, out, total = _extract_tokens(response)
            _record_usage(
                db,
                user_id=user_id,
                session_id=session_id,
                model_name=model_name,
                operation=operation,
                input_tokens=inp,
                output_tokens=out,
                total_tokens=total,
            )
            return response, model_name, total
        except errors.APIError as exc:
            last_code = exc.code
            logger.warning(
                "Gemini model %s failed (%s): %s", model_name, exc.code, exc
            )
            if exc.code not in RETRYABLE_STATUS_CODES:
                break
        except (TimeoutError, httpx.TimeoutException) as exc:
            last_code = 504
            logger.warning(
                "Gemini model %s timed out, trying fallback: %s", model_name, exc
            )

    _raise_upstream_error(last_code, "AI service")
