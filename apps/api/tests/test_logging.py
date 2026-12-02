"""Agreed seam: PII redaction. Logs never contain emails or phone numbers (AC-NFR-RAI-05)."""

import json
import logging

import pytest
import structlog

from nerkaanal_api.main import configure_logging


def lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, object]]:
    captured = capsys.readouterr()
    return [json.loads(line) for line in (captured.out + captured.err).splitlines()]


def test_pii_is_redacted_in_structured_fields(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")

    structlog.get_logger().info(
        "answer", text="mail a@b.com", nested={"list": ["+91 98765 43210"]}, count=3
    )

    [line] = lines(capsys)
    assert line["text"] == "mail [email]"
    assert line["nested"] == {"list": ["[phone]"]}
    assert line["count"] == 3


def test_library_logs_and_exceptions_are_redacted_json(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    secret = "call 9876543210"  # noqa: S105 (test data)

    try:
        raise ValueError(secret)
    except ValueError:
        logging.getLogger("nerkaanal_core.engine").exception("failed for a@b.com")

    [line] = lines(capsys)
    assert line["event"] == "failed for [email]"
    assert "9876543210" not in json.dumps(line)
    assert "[phone]" in json.dumps(line)


def test_server_logs_are_redacted_too(capsys: pytest.CaptureFixture[str]) -> None:
    """Uvicorn installs its own handlers, and logs the traceback of every unhandled error."""
    server = logging.getLogger("uvicorn.error")
    server.parent = logging.getLogger("uvicorn")
    server.parent.handlers = [logging.StreamHandler()]
    server.parent.propagate = False

    configure_logging("INFO")
    server.error("crashed for a@b.com")

    [line] = lines(capsys)
    assert line["event"] == "crashed for [email]"
