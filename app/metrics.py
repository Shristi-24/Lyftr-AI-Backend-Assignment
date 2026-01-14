from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["path", "status"],
)

WEBHOOK_RESULTS = Counter(
    "webhook_requests_total",
    "Webhook outcomes",
    ["result"],
)

REQ_LATENCY_MS = Histogram(
    "request_latency_ms",
    "Request latency in ms",
    buckets=(100, 250, 500, 1000, 2500, 5000, float("inf")),
)

def render_metrics():
    return generate_latest(), CONTENT_TYPE_LATEST
