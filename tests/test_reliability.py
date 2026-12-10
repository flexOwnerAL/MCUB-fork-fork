"""Regression tests for deployment, configuration and cache semantics."""

import json
import logging
import os
import stat
from types import SimpleNamespace

import pytest
from aiohttp.test_utils import TestClient, TestServer

from core.lib.base.config import ConfigManager
from core.lib.base.database import DatabaseManager
from core.lib.time import cache
from core.web.app import create_app
from utils.atomic_json import write_private_json


def test_failed_config_write_leaves_previous_file_intact(tmp_path):
    path = tmp_path / "config.json"
    write_private_json(path, {"label": "before"})

    with pytest.raises(TypeError):
        write_private_json(path, {"label": object()})

    assert json.loads(path.read_text(encoding="utf-8")) == {"label": "before"}
    assert list(tmp_path.iterdir()) == [path]
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_config_backup_updates_after_in_place_changes(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cfg = {"api_id": 42, "api_hash": "example", "phone": "+1000", "aliases": {}}
    kernel = SimpleNamespace(
        CONFIG_FILE=tmp_path / "config.json",
        config=cfg,
        logger=logging.getLogger(__name__),
    )
    manager = ConfigManager(kernel)
    manager.save()
    kernel.config["aliases"]["a"] = "alias"
    manager.save()

    assert manager._load_backup(kernel.config)["aliases"] == {"a": "alias"}


def test_json_array_config_fails_cleanly(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text("[]", encoding="utf-8")
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    kernel = SimpleNamespace(CONFIG_FILE=path, config={})
    assert ConfigManager(kernel).load_or_create() is False
    assert kernel.config == {}


def test_ttl_cache_update_does_not_evict_unrelated_entries(monkeypatch):
    now = 100.0
    monkeypatch.setattr(cache.time, "monotonic", lambda: now)
    ttl_cache = cache.TTLCache(max_size=2, ttl=20)
    ttl_cache.set("least_recent", "first")
    ttl_cache.set("recent", "second")
    now += 10
    ttl_cache.set("recent", "updated")
    assert ttl_cache.get("least_recent") == "first"
    now += 10
    assert ttl_cache.get("least_recent") is None
    assert ttl_cache.get("recent") == "updated"
    ttl_cache.set("recent", "discarded", ttl=0)
    assert ttl_cache.size() == 0


def test_zero_capacity_cache_is_disabled():
    ttl_cache = cache.TTLCache(max_size=0)
    ttl_cache.set("key", "value")
    assert ttl_cache.size() == 0
    assert ttl_cache.get("key") is None


@pytest.mark.asyncio
async def test_db_cache_keeps_composite_keys_distinct(tmp_path):
    manager = DatabaseManager(
        SimpleNamespace(
            DB_FILE=tmp_path / "db.sqlite", logger=logging.getLogger(__name__)
        )
    )
    assert await manager.init_db()
    try:
        await manager.db_set_many([("a:b", "c", "left"), ("a", "b:c", "right")])
        assert await manager.db_get("a:b", "c") == "left"
        assert await manager.db_get("a", "b:c") == "right"
        await manager.db_delete("a:b", "c")
        assert await manager.db_get("a:b", "c") is None
        assert await manager.db_get("a", "b:c") == "right"
    finally:
        await manager.conn.close()


@pytest.mark.asyncio
async def test_db_limits_utf8_values_in_bytes(tmp_path, monkeypatch):
    manager = DatabaseManager(
        SimpleNamespace(
            DB_FILE=tmp_path / "db.sqlite", logger=logging.getLogger(__name__)
        )
    )
    assert await manager.init_db()
    try:
        await manager.db_set("module", "key", "ёёё")
        monkeypatch.setattr(manager, "_MAX_VALUE_BYTES", 4)
        assert await manager.db_get("module", "key") is None
    finally:
        await manager.conn.close()


@pytest.mark.asyncio
async def test_setup_loads_from_another_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    async with TestClient(TestServer(create_app())) as client:
        for path in ("/", "/static/img/0.png", "/static/js/setup.js"):
            async with client.get(path) as response:
                assert response.status == 200
        async with client.get("/setup/reset") as response:
            assert response.status == 405
        async with client.post(
            "/setup/reset", headers={"X-MCUB-Setup": "reset"}
        ) as response:
            assert response.status == 200
            assert await response.json() == {"success": True}
