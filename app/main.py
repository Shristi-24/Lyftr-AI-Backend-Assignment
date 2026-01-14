import hmac
import hashlib
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, Header, Request, HTTPException, Response, Query
from pydantic import BaseModel, field_validator

from .config import load_settings
from .models import get_conn, init_db, ping_db
from .storage import insert_message, list_messages, compute_stats
from .logging_utils import RequestLogContext, new_request_id, now_iso
from .metrics import HTTP_REQUESTS, WEBHOOK_RESULTS, REQ_LATENCY_MS, render_metrics

# --- Validation model per spec ---
class InboundMessage(BaseModel):
    message_id: str
    from_: str
    to: str
    ts: str
    text: Optional[str] = None

    # Map JSON key "from" to python attr "from_"
    @classmethod
    def model_validate_json_body(cls, body: dict):
        if "from" in body:
            body = {**body, "from_": body["from"]}
            body.pop("from", None)
        return cls.model_validate(body)

    @field_validator("message_id")
    @classmethod
    def non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("message_id must be non-empty")
        return v

    @field_validator("from_", "to")
    @classmethod
    def e164_like(cls, v: str) -> str:
        if not v.startswith("+"):
            raise ValueError("must start with +")
        digits = v[1:]
        if not digits.isdigit():
            raise ValueError("must contain digits only after +")
        return v

    @field_validator("ts")
    @classmethod
    def iso_utc_z(cls, v: str) -> str:
        # must end with Z and parse as UTC
        if not v.endswith("Z"):
            raise ValueError("ts must end with Z")
        try:
            # example: 2025-01-15T10:00:00Z
            datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            raise ValueError("invalid ISO-8601 UTC format")
        return v

    @field_validator("text")
    @classmethod
    def text_len(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and len(v) > 4096:
            raise ValueError("text too long (max 4096)")
        return v

def compute_signature(secret: str, raw_body: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

settings = load_settings()
conn = get_conn(settings.DATABASE_URL)

app = FastAPI()

@app.on_event("startup")
def on_startup():
    # apply schema
    init_db(conn)

# --- Middleware-ish logging/metrics using dependency-less approach ---
@app.middleware("http")
async def log_and_metrics(request: Request, call_next):
    req_id = new_request_id()
    ctx = RequestLogContext(req_id)
    path = request.url.path
    method = request.method

    with REQ_LATENCY_MS.time():
        try:
            response = await call_next(request)
        except Exception:
            # let FastAPI handle details; still record a log line
            ctx.finish(method, path, 500, extra={"level": "ERROR"})
            HTTP_REQUESTS.labels(path=path, status="500").inc()
            raise

    status = response.status_code
    ctx.finish(method, path, status)
    HTTP_REQUESTS.labels(path=path, status=str(status)).inc()
    return response

# --- Health ---
@app.get("/health/live")
def live():
    return {"status": "live"}

@app.get("/health/ready")
def ready():
    if not settings.WEBHOOK_SECRET or not settings.WEBHOOK_SECRET.strip():
        raise HTTPException(status_code=503, detail="not ready")
    if not ping_db(conn):
        raise HTTPException(status_code=503, detail="not ready")
    return {"status": "ready"}

# --- Webhook ---
@app.post("/webhook")
async def webhook(
    request: Request,
    x_signature: Optional[str] = Header(default=None, alias="X-Signature"),
):
    raw = await request.body()

    # signature checks first (no DB insert on failure)
    if not x_signature:
        WEBHOOK_RESULTS.labels(result="invalid_signature").inc()
        raise HTTPException(status_code=401, detail="invalid signature")

    expected = compute_signature(settings.WEBHOOK_SECRET, raw)
    if not hmac.compare_digest(expected, x_signature):
        WEBHOOK_RESULTS.labels(result="invalid_signature").inc()
        raise HTTPException(status_code=401, detail="invalid signature")

    # parse JSON + validate via Pydantic (422 on errors)
    body = await request.json()
    msg = InboundMessage.model_validate_json_body(body)

    # insert with idempotency
    created_at = now_iso()
    result = insert_message(
        conn=conn,
        message_id=msg.message_id,
        from_msisdn=msg.from_,
        to_msisdn=msg.to,
        ts=msg.ts,
        text=msg.text,
        created_at=created_at,
    )

    dup = (result == "duplicate")
    WEBHOOK_RESULTS.labels(result=result).inc()

    # add webhook-specific log event line (separate, as required fields)
    # (We already log every request; this adds webhook result fields.)
    from .logging_utils import log_json
    log_json({
        "ts": now_iso(),
        "level": "INFO",
        "request_id": new_request_id(),
        "method": "POST",
        "path": "/webhook",
        "status": 200,
        "latency_ms": 0,
        "message_id": msg.message_id,
        "dup": dup,
        "result": result,
    })

    return {"status": "ok"}

# --- Messages list ---
@app.get("/messages")
def get_messages(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    from_: Optional[str] = Query(default=None, alias="from"),
    since: Optional[str] = None,
    q: Optional[str] = None,
):
    return list_messages(conn, limit, offset, from_, since, q)

# --- Stats ---
@app.get("/stats")
def stats():
    return compute_stats(conn)

# --- Metrics (optional but included) ---
@app.get("/metrics")
def metrics():
    data, content_type = render_metrics()
    return Response(content=data, media_type=content_type)
