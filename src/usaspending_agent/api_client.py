"""HTTP client for USAspending API v2 with retries, pagination, and caching."""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Iterator

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from usaspending_agent.cache import SqliteCache, cache_key
from usaspending_agent.config import base_url, max_concurrency, page_delay_sec
from usaspending_agent.filters import SpendingByAwardRequest

logger = logging.getLogger(__name__)


class UsaSpendingApiError(RuntimeError):
    pass


def _is_retry_status(code: int) -> bool:
    return code in (429, 500, 502, 503, 504)


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return _is_retry_status(exc.response.status_code)
    return False


class UsaSpendingClient:
    def __init__(
        self,
        *,
        cache: SqliteCache | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(
            base_url=base_url(),
            timeout=httpx.Timeout(120.0, connect=30.0),
            headers={"Accept": "application/json", "Content-Type": "application/json"},
        )
        self._cache = cache

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> UsaSpendingClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    @retry(
        reraise=True,
        stop=stop_after_attempt(6),
        wait=wait_exponential(multiplier=1, min=1, max=45),
        retry=retry_if_exception(_retryable),
    )
    def _post(self, path: str, body: dict[str, Any], *, use_cache: bool) -> dict[str, Any]:
        key = cache_key("POST", path, body)
        if use_cache and self._cache:
            hit = self._cache.get(key)
            if hit is not None:
                return hit

        resp = self._client.post(path, json=body)
        if _is_retry_status(resp.status_code):
            resp.raise_for_status()
        if resp.status_code >= 400:
            raise UsaSpendingApiError(f"{path} failed: {resp.status_code} {resp.text[:500]}")

        data = resp.json()
        if use_cache and self._cache:
            self._cache.set(key, data)
        return data

    @retry(
        reraise=True,
        stop=stop_after_attempt(6),
        wait=wait_exponential(multiplier=1, min=1, max=45),
        retry=retry_if_exception(_retryable),
    )
    def _get(self, path: str, *, use_cache: bool) -> dict[str, Any]:
        key = cache_key("GET", path, None)
        if use_cache and self._cache:
            hit = self._cache.get(key)
            if hit is not None:
                return hit

        resp = self._client.get(path)
        if _is_retry_status(resp.status_code):
            resp.raise_for_status()
        if resp.status_code >= 400:
            raise UsaSpendingApiError(f"{path} failed: {resp.status_code} {resp.text[:500]}")

        data = resp.json()
        if use_cache and self._cache:
            self._cache.set(key, data)
        return data

    def spending_by_award_count(
        self,
        filters_body: dict[str, Any],
        *,
        subawards: bool = False,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        body = {"filters": filters_body, "subawards": subawards}
        return self._post("/api/v2/search/spending_by_award_count/", body, use_cache=use_cache)

    def spending_by_award_page(
        self,
        req: SpendingByAwardRequest,
        *,
        page: int,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        payload = req.to_api_dict()
        payload["page"] = page
        return self._post("/api/v2/search/spending_by_award/", payload, use_cache=use_cache)

    def iter_spending_by_award(
        self,
        req: SpendingByAwardRequest,
        *,
        max_records: int | None,
        use_cache: bool = True,
    ) -> Iterator[dict[str, Any]]:
        """Yield raw result rows across pages until exhausted or max_records reached."""
        page = 1
        yielded = 0
        delay = page_delay_sec()

        while True:
            blob = self.spending_by_award_page(req, page=page, use_cache=use_cache)
            results = blob.get("results") or []
            if not results:
                break

            for row in results:
                yield row
                yielded += 1
                if max_records is not None and yielded >= max_records:
                    return

            meta = blob.get("page_metadata") or {}
            if not meta.get("hasNext"):
                break
            page += 1
            if delay > 0:
                time.sleep(delay)

    def get_award_detail(self, generated_internal_id: str, *, use_cache: bool = True) -> dict[str, Any]:
        path = f"/api/v2/awards/{generated_internal_id}/"
        return self._get(path, use_cache=use_cache)

    def fetch_award_details(
        self,
        ids: list[str],
        *,
        use_cache: bool = True,
    ) -> dict[str, dict[str, Any]]:
        """Concurrent GET /awards/{id}/ with bounded parallelism."""

        out: dict[str, dict[str, Any]] = {}
        workers = max(1, max_concurrency())

        def one(i: str) -> tuple[str, dict[str, Any]]:
            return i, self.get_award_detail(i, use_cache=use_cache)

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(one, aid): aid for aid in ids if aid}
            for fut in as_completed(futures):
                aid, data = fut.result()
                out[aid] = data
        return out
