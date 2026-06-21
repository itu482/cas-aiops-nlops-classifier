import asyncio
from collections.abc import Callable

from app import metrics
from app.config import BATCH_WINDOW_MS, MAX_BATCH_SIZE


class Batcher:
    def __init__(self, inference_fn: Callable) -> None:
        self._inference_fn = inference_fn
        self._queue: asyncio.Queue | None = None
        self._worker_task: asyncio.Task | None = None

    async def start(self) -> None:
        self._queue = asyncio.Queue()
        self._worker_task = asyncio.create_task(self._batch_worker())

    async def stop(self) -> None:
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

    async def enqueue(self, item: str) -> dict:
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        await self._queue.put((item, fut, loop.time()))
        metrics.microbatch_queue_size.set(self._queue.qsize())
        return await fut

    async def _batch_worker(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            item, fut, enqueue_time = await self._queue.get()
            items = [item]
            futures = [fut]
            wait_times = [loop.time() - enqueue_time]

            deadline = loop.time() + BATCH_WINDOW_MS / 1000
            while len(items) < MAX_BATCH_SIZE:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    break
                try:
                    item, fut, enqueue_time = await asyncio.wait_for(self._queue.get(), timeout=remaining)
                    items.append(item)
                    futures.append(fut)
                    wait_times.append(loop.time() - enqueue_time)
                except asyncio.TimeoutError:
                    break

            metrics.microbatch_queue_size.set(self._queue.qsize())
            metrics.record_wait_times(wait_times)

            t0 = loop.time()
            try:
                results = await loop.run_in_executor(None, self._inference_fn, items)
                metrics.record_batch(len(items), loop.time() - t0, results)
                for fut, result in zip(futures, results):
                    fut.set_result(result)
            except Exception as exc:
                for fut in futures:
                    if not fut.done():
                        fut.set_exception(exc)
