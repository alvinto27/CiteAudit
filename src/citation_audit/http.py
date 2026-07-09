"""Thin, polite HTTP helper shared by all API clients.

Centralises the User-Agent, timeout, and inter-request delay so every client
behaves well against free public APIs.
"""
from __future__ import annotations

import time
from typing import Any, Dict, Optional

import requests

from .config import USER_AGENT, DEFAULT_CONFIG

_LAST_CALL: Dict[str, float] = {}


def _throttle(host: str, delay: float) -> None:
    last = _LAST_CALL.get(host, 0.0)
    wait = delay - (time.monotonic() - last)
    if wait > 0:
        time.sleep(wait)
    _LAST_CALL[host] = time.monotonic()


def get(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    accept: str = "application/json",
    delay: Optional[float] = None,
    timeout: Optional[float] = None,
) -> requests.Response:
    """GET with shared UA, throttle, and timeout. Raises on HTTP error."""
    th = DEFAULT_CONFIG.thresholds
    host = requests.utils.urlparse(url).netloc
    _throttle(host, delay if delay is not None else th.request_delay_s)
    resp = requests.get(
        url,
        params=params,
        headers={"User-Agent": USER_AGENT, "Accept": accept},
        timeout=timeout if timeout is not None else th.request_timeout_s,
    )
    resp.raise_for_status()
    return resp


def get_json(url: str, params: Optional[Dict[str, Any]] = None, **kw: Any) -> Any:
    return get(url, params=params, accept="application/json", **kw).json()
