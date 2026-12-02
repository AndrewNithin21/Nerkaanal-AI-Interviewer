"""Agreed seam: the interview HTTP/SSE API, on real Postgres and Redis, with FakeLLM."""

import json
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from builders import T0
from fastapi.testclient import TestClient

from nerkaanal_api.main import create_app
from nerkaanal_api.settings import Settings
from nerkaanal_core.fakes import FakeClock, FakeLLM

CONFIG = {
    "role_family": "ai_engineer",
    "seniority": "mid",
    "type": "mixed",
    "duration_min": 15,
    "persona": "mentor",
    "language": "en",
    "voice_enabled": False,
}


class Client:
    def __init__(self, http: TestClient, llm: FakeLLM, clock: FakeClock) -> None:
        self.http, self.llm, self.clock = http, llm, clock

    def create(self) -> str:
        response = self.http.post("/v1/interviews", json={"mode": "practice", "config": CONFIG})
        assert response.status_code == 201, response.text
        interview_id: str = response.json()["id"]
        return interview_id

    def consent(self, interview_id: str, **body: object) -> Any:
        return self.http.post(
            f"/v1/interviews/{interview_id}/consent",
            json={"recording": False, "evaluation": True} | body,
        )

    def started(self) -> str:
        interview_id = self.create()
        assert self.consent(interview_id).status_code == 200
        assert self.post(interview_id, "start").status_code == 200
        return interview_id

    def post(self, interview_id: str, path: str, **kwargs: Any) -> Any:
        return self.http.post(f"/v1/interviews/{interview_id}/{path}", **kwargs)

    def say(self, interview_id: str, text: str) -> list[tuple[str, dict[str, Any]]]:
        response = self.post(interview_id, "messages", json={"text": text})
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].startswith("text/event-stream")
        events = []
        for block in response.text.replace("\r\n", "\n").strip().split("\n\n"):
            fields = dict(line.split(": ", 1) for line in block.split("\n") if ": " in line)
            if "event" in fields:
                events.append((fields["event"], json.loads(fields["data"])))
        return events

    def transcript(self, interview_id: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = self.http.get(
            f"/v1/interviews/{interview_id}/transcript"
        ).json()["items"]
        return items

    def get(self, interview_id: str) -> dict[str, Any]:
        body: dict[str, Any] = self.http.get(f"/v1/interviews/{interview_id}").json()
        return body


@pytest.fixture
def client(settings: Settings) -> Iterator[Client]:
    llm, clock = FakeLLM(), FakeClock(T0)
    app = create_app(settings, llm_provider=llm, clock=clock)
    with TestClient(app, raise_server_exceptions=False) as http:
        yield Client(http, llm, clock)


def assert_problem(response: Any, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == code


def test_creating_an_interview_returns_its_config_and_plan(client: Client) -> None:
    interview_id = client.create()

    body = client.get(interview_id)

    assert body["status"] == "ready"
    assert body["config"] == CONFIG
    assert body["plan"]["total_minutes"] == pytest.approx(15)
    assert sum(s["minutes"] for s in body["plan"]["stages"]) == pytest.approx(15)
    assert [s["stage"] for s in body["plan"]["stages"]] == [
        "intro",
        "technical",
        "behavioral",
        "candidate_questions",
        "wrap_up",
    ]


def test_upcoming_questions_are_never_sent_to_the_candidate(client: Client) -> None:
    interview_id = client.create()

    raw = json.dumps(client.get(interview_id))

    assert "seed_questions" not in raw
    assert "state_snapshot" not in raw
    assert "chunking strategy" not in raw


@pytest.mark.parametrize(
    "change",
    [
        {"duration_min": 7},
        {"role_family": "chef"},
        {"seniority": "wizard"},
        {"voice_enabled": True},
    ],
)
def test_unsupported_configs_are_rejected(client: Client, change: dict[str, Any]) -> None:
    response = client.http.post(
        "/v1/interviews", json={"mode": "practice", "config": CONFIG | change}
    )
    assert_problem(response, 400, "VALIDATION_ERROR")


def test_start_requires_consent(client: Client) -> None:
    """AC-FR-SETUP-07.1."""
    interview_id = client.create()

    assert_problem(client.post(interview_id, "start"), 412, "CONSENT_REQUIRED")


def test_evaluation_consent_cannot_be_declined(client: Client) -> None:
    assert_problem(client.consent(client.create(), evaluation=False), 400, "VALIDATION_ERROR")


def test_start_goes_live_and_greets(client: Client) -> None:
    interview_id = client.create()
    client.consent(interview_id)

    body = client.post(interview_id, "start").json()

    assert body["interview"]["status"] == "live"
    assert body["interview"]["started_at"] is not None
    assert body["interview"]["current_stage"] == "intro"
    assert body["livekit"] is None
    [greeting] = client.transcript(interview_id)
    assert greeting["speaker"] == "interviewer"
    assert_problem(client.post(interview_id, "start"), 409, "INVALID_STATE")


def test_the_server_says_how_much_time_is_left(client: Client) -> None:
    """The candidate's clock may be wrong, so the client must not work it out itself."""
    assert client.get(client.create())["time_left_s"] is None
    interview_id = client.started()
    client.clock.advance(5)

    assert client.get(interview_id)["time_left_s"] == pytest.approx(600)
    client.post(interview_id, "end")
    assert client.get(interview_id)["time_left_s"] is None


def test_a_message_streams_the_documented_events(client: Client) -> None:
    interview_id = client.started()
    client.clock.advance(1)

    events = client.say(interview_id, "I build data platforms.")

    names = [name for name, _ in events]
    assert names[0] == "turn.accepted"
    assert set(names[1:-2]) == {"token"}
    assert names[-2:] == ["turn.completed", "done"]
    assert events[0][1]["seq"] == 2
    assert events[-2][1] | {"turn_id": ""} == {
        "turn_id": "",
        "seq": 3,
        "action": "acknowledge_and_transition",
        "stage": "technical",
        "interrupted": False,
    }
    reply = "".join(data["delta"] for name, data in events if name == "token")
    transcript = client.transcript(interview_id)
    assert [t["seq"] for t in transcript] == [1, 2, 3]
    assert transcript[2]["text"] == reply
    assert transcript[1]["start_offset_ms"] == 60_000
    assert "analysis" not in transcript[1]


@pytest.mark.parametrize("text", ["", "   \n ", "x" * 4001])
def test_empty_and_oversized_messages_are_rejected(client: Client, text: str) -> None:
    response = client.post(client.started(), "messages", json={"text": text})
    assert_problem(response, 400, "VALIDATION_ERROR")


def test_messages_need_a_live_interview(client: Client) -> None:
    response = client.post(client.create(), "messages", json={"text": "hi"})
    assert_problem(response, 409, "INVALID_STATE")


def test_total_llm_failure_is_an_error_event_and_can_be_retried(client: Client) -> None:
    interview_id = client.started()
    client.llm.failing = {"mock/interviewer"}

    events = client.say(interview_id, "My answer")

    assert [name for name, _ in events] == ["turn.accepted", "error"]
    assert (events[1][1]["status"], events[1][1]["code"]) == (502, "UPSTREAM_ERROR")
    client.llm.failing.clear()
    assert client.say(interview_id, "My answer")[-1][0] == "done"
    assert [t["text"] for t in client.transcript(interview_id)].count("My answer") == 1


def test_ending_closes_the_interview_and_is_repeatable(client: Client) -> None:
    interview_id = client.started()

    first = client.post(interview_id, "end")
    second = client.post(interview_id, "end")

    assert first.status_code == second.status_code == 200
    assert (first.json()["status"], first.json()["end_reason"]) == ("completed", "user_ended")
    assert first.json() == second.json()
    assert client.transcript(interview_id)[-1]["speaker"] == "interviewer"
    response = client.post(interview_id, "messages", json={"text": "hi"})
    assert_problem(response, 409, "INVALID_STATE")


def test_ending_an_interview_that_never_started_is_invalid(client: Client) -> None:
    assert_problem(client.post(client.create(), "end"), 409, "INVALID_STATE")


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", ""),
        ("GET", "/transcript"),
        ("POST", "/consent"),
        ("POST", "/start"),
        ("POST", "/messages"),
        ("POST", "/end"),
    ],
)
def test_unknown_interviews_are_404(client: Client, method: str, path: str) -> None:
    bodies = {
        "/consent": {"recording": False, "evaluation": True},
        "/messages": {"text": "hi"},
    }
    response = client.http.request(method, f"/v1/interviews/{uuid4()}{path}", json=bodies.get(path))
    assert_problem(response, 404, "NOT_FOUND")


def test_a_full_text_interview_runs_to_completion(client: Client) -> None:
    """AC-FR-VOICE-06.1 (text transport): every stage, no microphone, graceful close."""
    interview_id = client.started()
    stages = ["intro"]
    for _ in range(30):
        client.clock.advance(1)
        events = client.say(interview_id, "I measured it first, then iterated on the results.")
        [completed] = [data for name, data in events if name == "turn.completed"]
        if completed["stage"] != stages[-1]:
            stages.append(completed["stage"])
        if completed["action"] == "close":
            break

    assert stages == ["intro", "technical", "behavioral", "candidate_questions", "wrap_up"]
    body = client.get(interview_id)
    assert body["status"] == "completed"
    assert body["ended_at"] is not None
    assert client.clock.now().minute <= 16


def test_a_restarted_api_resumes_the_interview(client: Client, settings: Settings) -> None:
    """NFR-REL-02."""
    interview_id = client.started()
    client.say(interview_id, "I build data platforms.")
    app = create_app(settings, llm_provider=FakeLLM(), clock=client.clock)

    with TestClient(app) as http:
        restarted = Client(http, client.llm, client.clock)
        events = restarted.say(interview_id, "As I was saying.")

    assert events[0][1]["seq"] == 4


def test_interview_routes_do_not_exist_outside_local_and_test(settings: Settings) -> None:
    """Until auth ships (T2.1), an unauthenticated API must not be deployable."""
    production = settings.model_copy(update={"app_env": "production"})

    with TestClient(create_app(production)) as http:
        response = http.post("/v1/interviews", json={"mode": "practice", "config": CONFIG})

    assert_problem(response, 404, "NOT_FOUND")


def test_the_api_is_503_when_postgres_is_down(settings: Settings) -> None:
    broken = settings.model_copy(
        update={"database_url": "postgresql+asyncpg://nobody:x@localhost:1/none"}
    )
    with TestClient(create_app(broken), raise_server_exceptions=False) as http:
        response = http.get(f"/v1/interviews/{uuid4()}")

    assert_problem(response, 503, "SERVICE_UNAVAILABLE")


def test_the_api_is_503_when_every_postgres_address_refuses(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refuse(*_args: Any, **_kwargs: Any) -> None:
        # asyncio raises a bare OSError when a host's IPv6 and IPv4 attempts both fail.
        raise OSError("Multiple exceptions: [Errno 111] ('::1', 5432), ('127.0.0.1', 5432)")

    monkeypatch.setattr("asyncpg.connect", refuse)
    with TestClient(create_app(settings), raise_server_exceptions=False) as http:
        response = http.get(f"/v1/interviews/{uuid4()}")

    assert_problem(response, 503, "SERVICE_UNAVAILABLE")


def test_openapi_file_is_up_to_date(settings: Settings) -> None:
    """The web client is generated from this file. Refresh it with `make gen-client`."""
    from nerkaanal_api.openapi import OPENAPI_PATH, openapi_json

    assert OPENAPI_PATH.read_text(encoding="utf-8") == openapi_json()
