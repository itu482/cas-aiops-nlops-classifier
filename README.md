# 30Sekunden Comment Classifier

A small NLP-inference service that classifies news-site comments into coarse
categories using a **zero-shot classification** pipeline. Built for the fictional
online newspaper *30Sekunden* (Truemedia) so moderation and analysis can quickly
see what kind of discussion is forming in the comment section.

The service collects incoming requests into **microbatches**, runs them through the
model together, exposes **Prometheus metrics**, and ships with a **Grafana**
dashboard. The whole stack runs via `docker-compose`.

---

## 1. What it does

- Accepts a comment over HTTP (`POST /classify`).
- Classifies it with a Hugging Face **zero-shot** pipeline — no training required.
- Returns the most likely label and its confidence score.
- Batches requests internally before inference to improve throughput.
- Exposes operational metrics for Prometheus + Grafana.
- Handles comments in **both English and German**.

**Default model:** `facebook/bart-large-mnli` (configurable via the `MODEL` env var in `config.py` and `Dockerfile`).

> `facebook/bart-large-mnli` is trained on English NLI. It classifies English
> comments well, but its accuracy on German text is limited — especially with
> English label names. For solid bilingual support, set
> `MODEL=MoritzLaurer/mDeBERTa-v3-base-mnli-xnli` (a multilingual NLI model). The
> pipeline call is identical, just the config change needed.

---

## 2. Comment labels

Five categories suited to a news comment section:

| Label | Covers |
|---|---|
| **Support / Praise** | Agreement, approval, or a positive opinion. |
| **Criticism** | Disagreement, disapproval, or a negative opinion. |
| **Question** | A request for information, clarification, evidence, or explanation. |
| **Information** | Facts, context, corrections, sources, or expertise. |
| **Humor / Sarcasm** | Jokes, memes, irony, mockery, satire. |

```python
candidate_labels = [c.value for c in CommentCategory]
```

**Example classifications**

| Comment | Label |
|---|---|
| "Great decision by the government." | Support / Praise |
| "This policy is a disaster." | Criticism |
| "Where is the evidence?" | Question |
| "The report actually says the opposite." | Information |
| "Sure, because politicians never lie 😂" | Humor / Sarcasm |

Labels are English and apply to both English and German comments.

---

## 3. API

### `POST /classify`

**Request**
```json
{ "comment": "Where is the evidence for this claim?" }
```

**Response**
```json
{
  "comment": "Where is the evidence for this claim?",
  "label": "Question",
  "score": 0.81
}
```

### `GET /metrics`
Prometheus text-format metrics (see [Metrics](#5-metrics)).

### `GET /health`
Liveness check.

---

## 4. Microbatching

**Why:** running the model once on a group of comments is far cheaper per comment
than one model call each, so the service trades a few milliseconds of latency for
much higher throughput. The batching is purely internal — callers still send one
comment to `/classify` and get one result back synchronously; they never see the
batch. Requests are buffered in an in-memory queue and a single background worker
classifies each batch in one model call, which keeps the design simple (no broker,
no extra services) while still improving efficiency under load.

Requests are **not** classified one by one. They are queued briefly and processed
as a batch when **either** condition is met:

1. The batch **time window** elapses (default `200 ms`), or
2. The **max batch size** is reached (default `8` comments).

Configurable via `BATCH_WINDOW_MS` and `MAX_BATCH_SIZE`.

**Expected behaviour**

```
Comment 1 arrives
Comment 2 arrives
Comment 3 arrives
-> window expires -> comments 1–3 classified together

Comment 1 ... Comment 8 arrive
-> max batch size reached -> batch classified immediately
```

---

## 5. Metrics

Exposed at `GET /metrics`:

| Metric | Type | Meaning |
|---|---|---|
| `comments_classified_total` | Counter | Total comments classified |
| `batches_processed_total` | Counter | Total microbatches processed |
| `batch_size` | Histogram | Size of processed batches |
| `batch_inference_duration_seconds` | Histogram | Model inference time per batch |
| `batch_wait_time_seconds` | Histogram | Time a comment waited in the queue |
| `microbatch_queue_size` | Gauge | Current queue depth |
| `comments_classified_by_label_total{label="..."}` | Counter | Predicted-label distribution |

---

## 6. Architecture

The stack runs with `docker compose up` and contains:

| Service | Role | Port |
|---|---|---|
| `classifier-service` | FastAPI app (inference + microbatching + metrics) | 8080 |
| `prometheus` | Scrapes and stores metrics | 9090 |
| `grafana` | Dashboards | 3000 |
| `k6` | Grafana k6 load generator that sends test comments under load | — |

**Prometheus scrape config** (`prometheus/prometheus.yml`):
```yaml
scrape_configs:
  - job_name: "classifier"
    metrics_path: /metrics
    static_configs:
      - targets: ["classifier-service:8080"]
```

---

## 7. Grafana dashboard

Panels and their queries:

| Panel | PromQL |
|---|---|
| Comments per second | `rate(comments_classified_total[1m])` |
| Batches per minute | `rate(batches_processed_total[1m]) * 60` |
| Avg batch size | `rate(batch_size_sum[1m]) / rate(batch_size_count[1m])` |
| p95 inference latency | `histogram_quantile(0.95, rate(batch_inference_duration_seconds_bucket[5m]))` |
| p95 batch wait time | `histogram_quantile(0.95, rate(batch_wait_time_seconds_bucket[5m]))` |
| Queue size | `microbatch_queue_size` |
| Comments by label | `sum by (label) (rate(comments_classified_by_label_total[5m]))` |

---

## 8. Running it

```bash
docker compose up --build
```

> **First build:** `facebook/bart-large-mnli` (~1.6 GB) is downloaded during
> `docker build`. Allow a few minutes. Subsequent builds reuse the Docker layer
> cache and start immediately.

| Service | URL |
|---|---|
| Classifier | http://localhost:8080 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 (admin / admin) |

**Run tests**
```powershell
cd classifier
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
```

**Quick test**
```bash
curl -X POST http://localhost:8080/classify \
  -H "Content-Type: application/json" \
  -d '{"comment": "Where is the evidence for this claim?"}'
```

**Run the load test** (generates the traffic for the Grafana screenshot):
```bash
docker compose --profile load up k6
```

![Grafana dashboard under load](k6/loadtest.png)

