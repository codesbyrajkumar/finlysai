import os

import httpx

BASE_URL = os.getenv("FINLYSAI_API_URL", "http://127.0.0.1:8000")


class DashboardAPIError(RuntimeError):
    pass


def api_request(
    method: str,
    path: str,
    payload: dict | None = None,
    params: dict | None = None,
    reviewer_token: str | None = None,
):
    headers = {}

    if reviewer_token:
        headers["X-Reviewer-Token"] = reviewer_token

    try:
        response = httpx.request(
            method,
            f"{BASE_URL}{path}",
            json=payload,
            params=params,
            headers=headers,
            timeout=httpx.Timeout(180.0, connect=5.0),
        )

        response.raise_for_status()

        return response.json()

    except httpx.HTTPStatusError as exc:
        raise DashboardAPIError(
            f"Request failed: HTTP {exc.response.status_code}"
        ) from exc

    except httpx.RequestError as exc:
        raise DashboardAPIError("Cannot connect to the FinlysAI backend") from exc


def api_get(path: str, params: dict | None = None):
    return api_request("GET", path, params=params)


def api_post(
    path: str,
    payload: dict,
    reviewer_token: str | None = None,
):
    return api_request(
        "POST",
        path,
        payload=payload,
        reviewer_token=reviewer_token,
    )
