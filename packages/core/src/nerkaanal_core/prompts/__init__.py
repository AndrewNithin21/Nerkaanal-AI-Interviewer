"""Versioned prompt templates: one Jinja file per prompt with YAML front matter."""

from pathlib import Path
from typing import Any, NamedTuple

import yaml
from jinja2 import Environment, StrictUndefined, Template

from nerkaanal_core.domain import PromptRef


class RenderedPrompt(NamedTuple):
    text: str
    ref: PromptRef


class PromptRegistry:
    def __init__(self) -> None:
        # Prompts are plain text sent to an LLM, never HTML, so escaping would corrupt them.
        env = Environment(undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)  # noqa: S701
        self._templates: dict[str, tuple[PromptRef, Template]] = {}
        for path in Path(__file__).parent.glob("*.j2"):
            _, front_matter, body = path.read_text(encoding="utf-8").split("---\n", 2)
            ref = PromptRef.model_validate(yaml.safe_load(front_matter))
            self._templates[ref.name] = (ref, env.from_string(body))

    def names(self) -> list[str]:
        return sorted(self._templates)

    def render(self, name: str, **variables: Any) -> RenderedPrompt:
        ref, template = self._templates[name]
        return RenderedPrompt(template.render(**variables).strip(), ref)
