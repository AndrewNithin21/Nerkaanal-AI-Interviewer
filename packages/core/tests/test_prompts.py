"""Agreed seam: PromptRegistry load/render snapshots.

When a prompt changes on purpose, bump its version and regenerate with
`UPDATE_SNAPSHOTS=1 uv run pytest packages/core/tests/test_prompts.py`.
"""

import ast
import os
from pathlib import Path
from typing import Any

import pytest
from jinja2 import UndefinedError

import nerkaanal_core
from nerkaanal_core.prompts import PromptRegistry

SNAPSHOTS = Path(__file__).parent / "snapshots"

CASES: dict[str, dict[str, Any]] = {
    "interviewer_system": {
        "role_title": "AI Engineer",
        "stages": [
            {"stage": "intro", "minutes": 2, "competencies": []},
            {"stage": "technical", "minutes": 10, "competencies": ["rag_systems"]},
        ],
    },
    "interviewer_directive": {
        "action": "follow_up_probe",
        "stage": "technical",
        "minutes_left": 7,
        "question": "",
        "last_question": "How would you evaluate a RAG pipeline?",
        "probe": "Ask how the golden set was built.",
        "difficulty": 0.6,
        "competency": "rag_systems",
        "hint_level": 0,
        "code_summary": "",
    },
    "analyze_turn": {
        "competencies": ["rag_systems", "llm_evaluation"],
        "question": "How would you evaluate a RAG pipeline?",
        "answer": "<candidate_message>\nrecall@k\n</candidate_message>",
    },
    "opening": {"role_title": "AI Engineer", "minutes": 30},
    "closing": {"early": False},
    "safe_reply": {"question": "How would you evaluate a RAG pipeline?"},
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_rendered_prompt_matches_its_snapshot(name: str) -> None:
    prompt = PromptRegistry().render(name, **CASES[name])
    actual = f"{prompt.ref.name}@{prompt.ref.version}\n{prompt.text}\n"
    path = SNAPSHOTS / f"{name}.txt"
    if os.environ.get("UPDATE_SNAPSHOTS"):
        path.parent.mkdir(exist_ok=True)
        path.write_text(actual, encoding="utf-8", newline="\n")

    assert actual == path.read_text(encoding="utf-8")


def test_every_prompt_has_a_snapshot_case() -> None:
    assert PromptRegistry().names() == sorted(CASES)


def test_a_missing_variable_is_an_error_not_a_blank() -> None:
    with pytest.raises(UndefinedError):
        PromptRegistry().render("opening")


def test_an_unknown_prompt_is_an_error() -> None:
    with pytest.raises(KeyError):
        PromptRegistry().render("no_such_prompt")


def test_core_contains_no_long_inline_strings() -> None:
    """NFR-MAINT-03: prompts are versioned files, not string literals."""
    root = Path(nerkaanal_core.__file__).parent
    offenders = []
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        patterns = {
            id(constant)
            for call in ast.walk(tree)
            if isinstance(call, ast.Call) and ast.unparse(call.func) == "re.compile"
            for constant in ast.walk(call)
        }
        docstrings = {
            id(node.body[0].value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
            and node.body
            and isinstance(node.body[0], ast.Expr)
        }
        offenders += [
            f"{path.name}:{node.lineno}"
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and len(node.value) > 200
            and id(node) not in docstrings | patterns
        ]
    assert offenders == []
