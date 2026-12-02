"""Writes openapi.json, which the web client is generated from (`make gen-client`)."""

import json
from pathlib import Path

from nerkaanal_api.main import create_app
from nerkaanal_api.settings import Settings

OPENAPI_PATH = Path(__file__).parents[2] / "openapi.json"


def openapi_json() -> str:
    app = create_app(Settings(_env_file=None, app_env="local"))
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    OPENAPI_PATH.write_text(openapi_json(), encoding="utf-8", newline="\n")
