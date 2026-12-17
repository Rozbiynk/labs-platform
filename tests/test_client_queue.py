"""Тесты офлайн-очереди labcheck.client: дедупликация, sync, атомарность."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cli"))

from labcheck import client  # noqa: E402


@pytest.fixture
def queue_file(tmp_path, monkeypatch):
    """Очередь и backoff уводим в песочницу."""
    monkeypatch.setattr(client, "PENDING", tmp_path / "pending.json")
    monkeypatch.setattr(client.time, "sleep", lambda *_: None)
    return client.PENDING


def fake_submit(monkeypatch, behavior):
    """behavior: dict lab_id -> None (успех) | ApiError."""
    def _submit(cfg, payload):
        e = behavior.get(payload["lab_id"])
        if e:
            raise e
    monkeypatch.setattr(client, "submit", _submit)


def test_failing_item_does_not_block_others(queue_file, monkeypatch):
    net = client.ApiError("сервер недоступен: connection refused")
    fake_submit(monkeypatch, {"l2": net})
    client.queue({"lab_id": "l1", "score": 1})
    client.queue({"lab_id": "l2", "score": 2})
    client.queue({"lab_id": "l3", "score": 3})

    sent, errors = client.sync(None)

    assert sent == 2
    assert [p["lab_id"] for p in client.pending()] == ["l2"]
    assert any("l2" in e for e in errors)


def test_4xx_item_is_dropped_with_warning(queue_file, monkeypatch):
    fake_submit(monkeypatch, {"l1": client.ApiError("HTTP 422: bad payload")})
    client.queue({"lab_id": "l1"})
    client.queue({"lab_id": "l2"})

    sent, errors = client.sync(None)

    assert sent == 1
    assert client.pending() == []
    assert any("l1" in e and "422" in e for e in errors)


def test_network_fail_limit_aborts_pass(queue_file, monkeypatch):
    net = client.ApiError("сервер недоступен: no route")
    fake_submit(monkeypatch, {f"l{i}": net for i in range(client.NET_FAIL_LIMIT + 2)})
    for i in range(client.NET_FAIL_LIMIT + 2):
        client.queue({"lab_id": f"l{i}"})

    sent, errors = client.sync(None)

    assert sent == 0
    # Прервались после лимита: хвост очереди даже не пытались отправлять.
    assert len(client.pending()) == client.NET_FAIL_LIMIT + 2
    assert any("сеть недоступна" in e for e in errors)


def test_queue_dedups_by_lab_id(queue_file):
    client.queue({"lab_id": "l1", "score": 1})
    client.queue({"lab_id": "l2", "score": 2})
    n = client.queue({"lab_id": "l1", "score": 5})

    assert n == 2
    items = client.pending()
    assert [p["lab_id"] for p in items] == ["l2", "l1"]
    assert items[1]["score"] == 5  # свежая попытка заменила прежнюю


def test_pending_write_is_atomic(queue_file):
    client.queue({"lab_id": "l1", "score": 1})
    # Запись через tmp+rename: .tmp не должен остаться, файл — валидный JSON.
    assert queue_file.exists()
    assert not queue_file.with_suffix(".tmp").exists()
    assert json.loads(queue_file.read_text(encoding="utf-8"))[0]["lab_id"] == "l1"
    assert client.pending() == [{"lab_id": "l1", "score": 1}]


def test_sync_keeps_valid_json_after_partial_failure(queue_file, monkeypatch):
    net = client.ApiError("сервер недоступен: timeout")
    fake_submit(monkeypatch, {"l1": net})
    client.queue({"lab_id": "l1"})
    client.queue({"lab_id": "l2"})

    client.sync(None)

    assert json.loads(queue_file.read_text(encoding="utf-8")) == [{"lab_id": "l1"}]
    assert not queue_file.with_suffix(".tmp").exists()
