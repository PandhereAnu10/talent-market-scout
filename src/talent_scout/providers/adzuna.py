import hashlib
import logging
import re
import time
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from typing import Any

import requests

from talent_scout.config import settings
from talent_scout.schemas import JobPosting, JobSearchResult

logger = logging.getLogger(__name__)


class AdzunaAPIError(Exception):
    """Raised when an Adzuna API request fails."""


class AdzunaClient:
    BASE_URL = "https://api.adzuna.com/v1/api/jobs"

    COUNTRY_CURRENCIES = {
        "in": "INR",
        "us": "USD",
    }

    def __init__(
        self,
        app_id: str | None = None,
        app_key: str | None = None,
        timeout: int = 20,
        session: requests.Session | None = None,
        max_retries: int | None = None,
        retry_delay: float | None = None,
    ):
        self.app_id = app_id or settings.ADZUNA_APP_ID
        self.app_key = app_key or settings.ADZUNA_APP_KEY

        if not self.app_id or not self.app_key:
            raise ValueError("Adzuna API credentials are missing.")

        self.timeout = timeout
        self.session = session or requests.Session()
        self.max_retries = settings.ADZUNA_MAX_RETRIES if max_retries is None else max(0, max_retries)
        self.retry_delay = settings.ADZUNA_RETRY_DELAY_SECONDS if retry_delay is None else max(0.0, retry_delay)

    def _retry_wait(self, response, attempt: int) -> float:
        retry_after = getattr(response, "headers", {}).get("Retry-After") if response is not None else None
        if retry_after:
            try:
                return min(10.0, max(0.0, float(retry_after)))
            except ValueError:
                try:
                    retry_time = parsedate_to_datetime(retry_after)
                    if retry_time.tzinfo is None:
                        retry_time = retry_time.replace(tzinfo=timezone.utc)
                    return min(10.0, max(0.0, (retry_time - datetime.now(timezone.utc)).total_seconds()))
                except (TypeError, ValueError, OverflowError):
                    pass
        return min(8.0, self.retry_delay * (2 ** attempt))

    def _get_payload(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        retryable_statuses = {429, 500, 502, 503, 504}
        last_error = None
        for attempt in range(self.max_retries + 1):
            response = None
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
                status_code = getattr(response, "status_code", None)
                if status_code in retryable_statuses:
                    if attempt < self.max_retries:
                        time.sleep(self._retry_wait(response, attempt))
                        continue
                    raise AdzunaAPIError(
                        f"Adzuna request failed after {attempt + 1} attempts. HTTP status: {status_code}"
                    )
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, dict):
                    raise AdzunaAPIError("Unexpected Adzuna response structure.")
                return payload
            except AdzunaAPIError:
                raise
            except requests.HTTPError as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if status in retryable_statuses and attempt < self.max_retries:
                    last_error = exc
                    time.sleep(self._retry_wait(response, attempt))
                    continue
                raise AdzunaAPIError(
                    f"Adzuna request failed. HTTP status: {status or 'unknown'}"
                ) from exc
            except ValueError as exc:
                raise AdzunaAPIError("Adzuna returned invalid JSON.") from exc
            except requests.RequestException as exc:
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(self._retry_wait(response, attempt))
                    continue
                raise AdzunaAPIError(
                    f"Adzuna request failed after {attempt + 1} attempts. Network error: {exc}"
                ) from exc
        raise AdzunaAPIError(f"Adzuna request failed: {last_error}")

    @staticmethod
    def _clean_text(value: Any) -> str | None:
        if value is None:
            return None

        cleaned = re.sub(r"\s+", " ", str(value)).strip()
        return cleaned or None

    @staticmethod
    def _to_float(value: Any) -> float | None:
        if value is None:
            return None

        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _to_bool(value: Any) -> bool:
        if isinstance(value, str):
            return value.strip().lower() in {
                "true",
                "1",
                "yes",
            }

        return bool(value)

    @staticmethod
    def _get_nested_name(
        data: dict[str, Any],
        key: str,
    ) -> str | None:
        value = data.get(key)

        if isinstance(value, str):
            return AdzunaClient._clean_text(value)

        if isinstance(value, dict):
            return AdzunaClient._clean_text(
                value.get("display_name")
                or value.get("label")
                or value.get("name")
            )

        return None

    @staticmethod
    def _deduplication_key(job: JobPosting) -> str:
        if job.job_id:
            return job.job_id

        content = "|".join([
            job.title.casefold(),
            (job.company or "").casefold(),
            (job.location or "").casefold(),
            (job.description or "").casefold(),
        ])

        return hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

    def _normalize_job(
        self,
        raw: dict[str, Any],
        country: str,
    ) -> JobPosting:
        raw_id = raw.get("id")
        
        salary_min = self._to_float(raw.get("salary_min"))
        salary_max = self._to_float(raw.get("salary_max"))

        if salary_min == 0:
            salary_min = None

        if salary_max == 0:
            salary_max = None

        job = JobPosting(
            job_id=str(raw_id) if raw_id is not None else "",
            title=self._clean_text(raw.get("title")) or "Untitled",
            company=self._get_nested_name(raw, "company"),
            location=self._get_nested_name(raw, "location"),
            country=country.upper(),
            description=self._clean_text(raw.get("description")),
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=self.COUNTRY_CURRENCIES[country],
            salary_is_predicted=self._to_bool(
                raw.get("salary_is_predicted", False)
            ),
            created_at=raw.get("created"),
            category=self._get_nested_name(raw, "category"),
            redirect_url=raw.get("redirect_url"),
        )

        if not job.job_id:
            job.job_id = self._deduplication_key(job)

        return job

    def search_jobs(
        self,
        country: str,
        what: str,
        where: str,
        results_per_page: int = 50,
        max_pages: int = 1,
    ) -> JobSearchResult:
        country = country.strip().lower()

        if country not in self.COUNTRY_CURRENCIES:
            raise ValueError(
                "Unsupported country. Use 'in' or 'us'."
            )

        if not what or not what.strip():
            raise ValueError("Job role cannot be empty.")

        if not where or not where.strip():
            raise ValueError("Location cannot be empty.")

        if not 1 <= results_per_page <= 50:
            raise ValueError(
                "results_per_page must be between 1 and 50."
            )

        if not 1 <= max_pages <= 10:
            raise ValueError(
                "max_pages must be between 1 and 10."
            )

        all_jobs = []
        total_available = 0
        pages_fetched = 0

        for page in range(1, max_pages + 1):
            url = f"{self.BASE_URL}/{country}/search/{page}"

            params = {
                "app_id": self.app_id,
                "app_key": self.app_key,
                "what": what.strip(),
                "where": where.strip(),
                "results_per_page": results_per_page,
                "content-type": "application/json",
            }

            payload = self._get_payload(url, params)

            if not isinstance(payload, dict):
                raise AdzunaAPIError("Unexpected Adzuna response structure.")

            raw_jobs = payload.get("results", [])

            if not isinstance(raw_jobs, list):
                raise AdzunaAPIError(
                    "Invalid results field in Adzuna response."
                )

            try:
                total_available = int(
                    payload.get("count", total_available) or 0
                )
            except (TypeError, ValueError) as exc:
                raise AdzunaAPIError(
                    "Invalid count field in Adzuna response."
                ) from exc

            pages_fetched += 1

            for raw_job in raw_jobs:
                if isinstance(raw_job, dict):
                    all_jobs.append(
                        self._normalize_job(raw_job, country)
                    )

            if (
                not raw_jobs
                or len(raw_jobs) < results_per_page
                or page * results_per_page >= total_available
            ):
                break

        unique_jobs = []
        seen = set()

        for job in all_jobs:
            key = self._deduplication_key(job)

            if key not in seen:
                seen.add(key)
                unique_jobs.append(job)

        logger.info(
            "Adzuna search completed: %s fetched, %s unique.",
            len(all_jobs),
            len(unique_jobs),
        )

        return JobSearchResult(
            country=country.upper(),
            query=what,
            location=where,
            total_available=total_available,
            fetched_count=len(all_jobs),
            unique_count=len(unique_jobs),
            pages_fetched=pages_fetched,
            jobs=unique_jobs,
        )