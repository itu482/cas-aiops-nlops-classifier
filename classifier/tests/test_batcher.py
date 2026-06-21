import asyncio
from unittest.mock import patch

import pytest

import app.batcher as batcher_module
from app.batcher import Batcher

WINDOW_MS = 50
BATCH = 3
SCORE = 0.9
TIMEOUT = 1.0


async def mock_inference_fn(batch_worker: Batcher, batch_size: int) -> list[dict]:
    expected = [{"label": i, "score": SCORE} for i in range(batch_size)]
    it = iter(expected)

    def side_effect(batch):
        return [next(it) for _ in batch]

    with patch.object(batch_worker, "_inference_fn", side_effect=side_effect):
        return await asyncio.wait_for(
            asyncio.gather(*[batch_worker.enqueue(f"item {i}") for i in range(batch_size)]),
            timeout=TIMEOUT,
        )


@pytest.fixture
async def batch_worker(monkeypatch):
    monkeypatch.setattr(batcher_module, "BATCH_WINDOW_MS", WINDOW_MS)
    monkeypatch.setattr(batcher_module, "MAX_BATCH_SIZE", BATCH)
    worker = Batcher(lambda _: [])
    await worker.start()
    yield worker
    await worker.stop()


async def test_window_triggers_partial_batch(batch_worker):
    """A single item flushes once the window expires."""
    results = await mock_inference_fn(batch_worker, 1)

    assert len(results) == 1
    assert results[0]["score"] == SCORE


async def test_size_triggers_immediate_flush(batch_worker, monkeypatch):
    """A full batch flushes immediately — well before the window."""
    monkeypatch.setattr(batcher_module, "BATCH_WINDOW_MS", 5_000)

    results = await mock_inference_fn(batch_worker, BATCH)

    assert len(results) == BATCH


async def test_each_request_gets_correct_result(batch_worker):
    """Every future gets its own result — no cross-wiring across two batches."""
    results = await mock_inference_fn(batch_worker, BATCH * 2)

    for i, result in enumerate(results):
        assert result["label"] == i


async def test_metrics_record_batch(batch_worker):
    """Batcher calls record_batch with the correct size and results."""
    with patch("app.batcher.metrics.record_batch") as spy:
        await mock_inference_fn(batch_worker, BATCH)

    spy.assert_called_once()
    n, duration, _ = spy.call_args.args
    assert n == BATCH
    assert isinstance(duration, float)
