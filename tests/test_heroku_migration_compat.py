# SPDX-License-Identifier: MIT

import logging
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, Mock

import pytest

from core.lib.time.cache import TTLCache
from modules import config

ROOT = Path(__file__).resolve().parents[1]
_ASSERT = TestCase()


def _source(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_loader_exposes_documented_heroku_aliases():
    source = _source("modules/loader.py")

    _ASSERT.assertIn('alias=["im", "loadmod", "lm"]', source)
    _ASSERT.assertIn('alias="dlmod"', source)
    _ASSERT.assertIn('alias=["unloadmod", "ulm"]', source)


def test_settings_exposes_heroku_alias_import_export_names():
    source = _source("modules/settings.py")

    _ASSERT.assertIn('alias=["ila", "loadaliases", "la"]', source)
    _ASSERT.assertIn('alias=["aliasload", "al"]', source)


@pytest.mark.asyncio
async def test_config_exposes_heroku_wrappers():
    handlers = {}

    def register_command(name, **kwargs):
        def register(handler):
            handlers[name] = handler
            return handler

        return register

    message = SimpleNamespace(click=AsyncMock())
    kernel = SimpleNamespace(
        logger=logging.getLogger(__name__),
        config={},
        custom_prefix="!",
        register=SimpleNamespace(command=register_command),
        register_inline_handler=Mock(),
        register_callback_handler=Mock(),
        get_module_config=AsyncMock(return_value={"mode": "before"}),
        save_module_config=AsyncMock(),
        loaded_modules={},
        system_modules={},
        cache=TTLCache(),
        inline=SimpleNamespace(form=AsyncMock(return_value=(True, message))),
        handle_error=AsyncMock(),
    )
    config.register(kernel)
    event = SimpleNamespace(
        raw_text="!config module_name mode",
        chat_id=1,
        message=SimpleNamespace(reply_to=None),
        edit=AsyncMock(),
        delete=AsyncMock(),
    )
    await handlers["config"](event)
    call = kernel.inline.form.await_args
    callback = call.kwargs["buttons"][0][0].type.data.decode()
    assert callback.startswith("module_cfg_view_")
    assert kernel.cache.get(callback) == ("module_name", "mode", 0)
    message.click.assert_awaited_once()

    event.raw_text = "!fconfig module_name mode multi word\nsecond line"
    await handlers["fconfig"](event)
    kernel.save_module_config.assert_awaited_once_with(
        "module_name", {"mode": "multi word\nsecond line"}
    )
    kernel.handle_error.assert_not_awaited()


def test_tester_supports_heroku_ping_placeholders():
    source = _source("modules/tester.py")

    for key in (
        '"ping"',
        '"me"',
        '"version"',
        '"build"',
        '"platform"',
        '"user"',
        '"os"',
        '"kernel"',
        '"cpu"',
        '"upd"',
    ):
        _ASSERT.assertIn(key, source)
    _ASSERT.assertIn("Heroku/hikka placeholders supported.", source)


def test_mcub_info_supports_heroku_info_placeholders():
    source = _source("modules/MCUB_info.py")

    for key in (
        '"ping"',
        '"uptime"',
        '"me"',
        '"version"',
        '"build"',
        '"platform"',
        '"user"',
        '"os"',
        '"kernel"',
        '"cpu"',
        '"upd"',
    ):
        _ASSERT.assertIn(key, source)
    _ASSERT.assertIn("Heroku/hikka placeholders supported.", source)
