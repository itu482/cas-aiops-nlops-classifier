from prometheus_client import Counter, Gauge, Histogram, Info

from app.config import BATCH_WINDOW_MS, MAX_BATCH_SIZE, MODEL

comments_classified_total = Counter(
    "comments_classified_total",
    "Total comments classified",
)
batches_processed_total = Counter(
    "batches_processed_total",
    "Total microbatches processed",
)
batch_size = Histogram(
    "batch_size",
    "Size of processed batches",
    buckets=[1, 2, 3, 4, 6, 8, 12, 16],
)
batch_inference_duration_seconds = Histogram(
    "batch_inference_duration_seconds",
    "Model inference time per batch",
)
batch_wait_time_seconds = Histogram(
    "batch_wait_time_seconds",
    "Time each comment waited in the queue before being dequeued",
)
microbatch_queue_size = Gauge(
    "microbatch_queue_size",
    "Current number of comments waiting in the queue",
)
comments_classified_by_label_total = Counter(
    "comments_classified_by_label_total",
    "Predicted-label distribution",
    ["label"],
)

service_info = Info("classifier_service", "Service metadata")
service_info.info({
    "model": MODEL,
    "batch_window_ms": str(BATCH_WINDOW_MS),
    "max_batch_size": str(MAX_BATCH_SIZE),
})


def record_wait_times(wait_times: list[float]) -> None:
    for wt in wait_times:
        batch_wait_time_seconds.observe(wt)


def record_batch(n: int, inference_duration: float, results: list[dict]) -> None:
    batches_processed_total.inc()
    batch_size.observe(n)
    batch_inference_duration_seconds.observe(inference_duration)
    comments_classified_total.inc(n)
    for result in results:
        comments_classified_by_label_total.labels(label=result["label"]).inc()
