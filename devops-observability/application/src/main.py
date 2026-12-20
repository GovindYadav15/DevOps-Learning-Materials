import time
import logging
import json
import os
from fastapi import FastAPI, Request, Response, status
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

# Configure Structured Logging
class JsonFormatter(logging.Formatter):
    def format(self, record):
        log_record = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "service": "fastapi-core",
            "message": record.getMessage(),
            "logger": record.name
        }
        if hasattr(record, "props"):
            log_record.update(record.props)
        return json.dumps(log_record)

logger = logging.getLogger("app")
handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logger.addHandler(handler)
logger.setLevel(logging.INFO)

app = FastAPI()

# Prometheus Telemetry Instrumentation
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests handled by the API",
    ["method", "endpoint", "status"]
)

REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency histograms in seconds",
    ["method", "endpoint"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
)

ACTIVE_REQUESTS = Gauge(
    "http_active_requests",
    "Number of active concurrent requests in progress"
)

# Simulated Memory Leak State
MEMORY_LEAK_HOG = []

@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    ACTIVE_REQUESTS.inc()
    start_time = time.time()
    method = request.method
    path = request.url.path

    try:
        response = await call_next(request)
        status_code = str(response.status_code)
        return response
    except Exception as exc:
        status_code = "500"
        logger.error(f"Unhandled exception: {str(exc)}", extra={"props": {"endpoint": path}})
        raise exc
    finally:
        duration = time.time() - start_time
        ACTIVE_REQUESTS.dec()
        # Prevent high-cardinality label explosion: avoid raw query params in path
        REQUEST_COUNT.labels(method=method, endpoint=path, status=status_code).inc()
        REQUEST_DURATION.labels(method=method, endpoint=path).observe(duration)
        logger.info(
            f"Handled {method} {path} with status {status_code} in {duration:.4f}s",
            extra={"props": {"method": method, "endpoint": path, "status": status_code, "latency": duration}}
        )

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/api/v1/compute")
def compute(iterations: int = 100000):
    # Generates CPU Load
    val = 0
    for i in range(iterations):
        val += (i * i) % 7
    return {"status": "success", "result": val}

@app.get("/api/v1/leak")
def leak():
    # Appends 10MB chunk of data to an in-memory array on every request
    data_chunk = "X" * (10 * 1024 * 1024)
    MEMORY_LEAK_HOG.append(data_chunk)
    return {"status": "allocated_10mb", "current_chunks": len(MEMORY_LEAK_HOG)}

@app.get("/api/v1/error")
def trigger_error():
    logger.error("Database connection refused: host=postgres-db:5432, timeout=5000ms", 
                 extra={"props": {"error_code": "DB_CONN_TIMEOUT"}})
    return Response(
        content=json.dumps({"error": "Internal Database Error"}),
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        media_type="application/json"
    )