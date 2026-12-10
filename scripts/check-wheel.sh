#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
CHECK_DIR="$(mktemp -d)"
trap 'rm -rf "$CHECK_DIR"' EXIT

cd "$ROOT_DIR"
python -m build --outdir "$CHECK_DIR/dist"
python -m venv "$CHECK_DIR/venv"
"$CHECK_DIR/venv/bin/python" -m pip install "$CHECK_DIR"/dist/*.whl
"$CHECK_DIR/venv/bin/python" -m pip check

cd "$CHECK_DIR"
"$CHECK_DIR/venv/bin/mcub" --help >/dev/null
"$CHECK_DIR/venv/bin/python" - <<'PY'
import asyncio
from importlib.resources import files

from aiohttp.test_utils import TestClient, TestServer

from core.langpacks import get_available_locales
from core.lib.loader.dispatcher import CommandDispatcher
from core.web.app import create_app

assert {"en", "ru", "uk"}.issubset(get_available_locales())
assert files("core.langpacks").joinpath("icons/material.yaml").is_file()
assert files("core").joinpath("system_modules.json").is_file()
assert files("modules").joinpath("userbot-backup.py").is_file()
assert CommandDispatcher is not None


async def main():
    async with TestClient(TestServer(create_app())) as client:
        for path in ("/", "/static/js/setup.js", "/static/img/0.png"):
            async with client.get(path) as response:
                assert response.status == 200, (path, response.status)


asyncio.run(main())
PY
