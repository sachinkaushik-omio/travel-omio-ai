from __future__ import annotations

from typing import Any, Dict, Optional

import httpx
from tenacity import RetryError, retry, retry_if_exception_type, stop_after_attempt, wait_exponential


class APIClientError(Exception):
    """Represents an error while calling an upstream travel API."""

    def __init__(self, message: str, status: Optional[int] = None, payload: Any = None):
        super().__init__(message)
        self.status = status
        self.payload = payload


def _retry_decorator():
    return retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        retry=retry_if_exception_type(httpx.HTTPError),
        reraise=True,
    )


async def _send_request(
    method: str,
    url: str,
    *,
    client: httpx.AsyncClient,
    headers: Optional[Dict[str, str]] = None,
    json: Any = None,
    params: Optional[Dict[str, Any]] = None,
) -> httpx.Response:
    try:
        response = await client.request(method, url, headers=headers, json=json, params=params)
        response.raise_for_status()
        return response
    except httpx.HTTPStatusError as exc:
        content = None
        try:
            content = exc.response.json()
        except Exception:
            content = exc.response.text
        raise APIClientError(
            f"Upstream API error {exc.response.status_code}", status=exc.response.status_code, payload=content
        ) from exc
    except httpx.HTTPError as exc:
        raise APIClientError("Network error while calling upstream API") from exc


retrying_request = _retry_decorator()(_send_request)

