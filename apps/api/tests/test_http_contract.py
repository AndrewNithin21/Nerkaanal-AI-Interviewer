"""HTTP-level contract tests for the Phase 0 API skeleton.

Agreed seams (Phase 0): /healthz, /readyz, RFC 9457 problem+json errors,
and the X-Request-ID header. Dependencies (Postgres, Redis) are injected
as readiness checks through the public `create_app` factory.
"""

from collections.abc import Awaitable, Callable

from fastapi.testclient import TestClient

from nerkaanal_api.main import create_app

Check = Callable[[], Awaitable[None]]


async def _ok() -> None:
    return None


async def _down() -> None:
    raise ConnectionError("connection refused")


def _client(checks: dict[str, Check] | None = None) -> TestClient:
    app = create_app(readiness_checks=checks if checks is not None else {"postgres": _ok})
    return TestClient(app, raise_server_exceptions=False)


def test_healthz_is_ok_without_touching_dependencies() -> None:
    client = _client({"postgres": _down})

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_is_ok_when_all_dependencies_respond() -> None:
    client = _client({"postgres": _ok, "redis": _ok})

    response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"postgres": "ok", "redis": "ok"}}


def test_readyz_is_503_problem_when_a_dependency_is_down() -> None:
    client = _client({"postgres": _ok, "redis": _down})

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == "SERVICE_UNAVAILABLE"
    assert body["checks"] == {"postgres": "ok", "redis": "error"}
    # the raw exception text must not leak to clients
    assert "connection refused" not in response.text


def test_unknown_route_returns_problem_json_with_request_id() -> None:
    client = _client()

    response = client.get("/no-such-route")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 404
    assert body["code"] == "NOT_FOUND"
    assert body["title"] == "Not Found"
    assert body["type"] == "https://nerkaanal.dev/errors/not-found"
    assert body["request_id"] == response.headers["x-request-id"]


def test_unhandled_exception_returns_generic_500_problem() -> None:
    app = create_app(readiness_checks={})

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internal detail")

    response = TestClient(app, raise_server_exceptions=False).get("/boom")

    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_ERROR"
    assert "secret internal detail" not in response.text


def test_every_response_has_a_generated_request_id() -> None:
    client = _client()

    first = client.get("/healthz").headers["x-request-id"]
    second = client.get("/healthz").headers["x-request-id"]

    assert first
    assert first != second


def test_incoming_request_id_is_echoed_back() -> None:
    client = _client()

    response = client.get("/healthz", headers={"X-Request-ID": "abc-123"})

    assert response.headers["x-request-id"] == "abc-123"


def test_unsafe_incoming_request_id_is_replaced() -> None:
    client = _client()

    response = client.get("/healthz", headers={"X-Request-ID": "bad id\r\ninjected"})

    assert response.headers["x-request-id"] != "bad id\r\ninjected"
    assert "\n" not in response.headers["x-request-id"]
